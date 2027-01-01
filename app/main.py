"""Web service: API now, the phone app later.

Until Supabase Auth is wired in (phone-app step), everything that returns
personal data requires the ADMIN_TOKEN, sent as the ``X-Admin-Token``
header. Felipe's server served its whole project directory, credentials
included; this one serves only explicit routes.
"""
from __future__ import annotations

import hmac
import json
import logging
from datetime import timedelta
from contextlib import asynccontextmanager

import time

from fastapi import Body, Cookie, Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app import clock
from app.config import MissingConfig, load_settings

log = logging.getLogger("training")
MIGRATIONS: dict = {"status": "not run"}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Bring the database schema up to date before serving. Railway's
    pre-deploy hook is not relied on: the server does it itself."""
    from scripts import migrate
    url = load_settings().db_url
    if not url:
        MIGRATIONS.update(status="skipped", reason="SUPABASE_DB_URL not set")
    else:
        try:
            applied = migrate.run(url, seed=True)
            MIGRATIONS.update(status="ok", applied=applied)
            log.warning("migrations applied: %s", applied or "none (up to date)")
        except Exception as e:  # keep serving so /healthz can report it
            MIGRATIONS.update(status="error", error=f"{type(e).__name__}: {e}")
            log.exception("migrations failed")
    if MIGRATIONS.get("status") == "ok":
        from app import travel
        clock.set_resolver(travel.current_tz)
        if any(a.startswith("seed/") for a in MIGRATIONS.get("applied", [])):
            _replan_in_background()
        from app.ingest import scheduler
        MIGRATIONS["scheduler"] = "on" if scheduler.start() else "off"
    yield


def _replan_in_background(trigger: str = "manual") -> None:
    """A new seed can move phases or the health hold: rebuild this week and
    the two after it so the app never shows a plan from the old rules."""
    import threading

    def go():
        from app import db
        from app.planning import generator
        try:
            t = clock.today()
            with db.connect() as conn:
                generator.generate(conn, t - timedelta(days=t.weekday()), weeks=3, today=t, trigger=trigger)
                conn.commit()
            log.warning("re-planned after seed change")
        except Exception:
            log.exception("re-plan after seed change failed")
        from app import screen_cache
        screen_cache.bump()
        screen_cache.warm_later()
    threading.Thread(target=go, daemon=True).start()


app = FastAPI(title="Training system", docs_url=None, redoc_url=None, openapi_url=None,
              lifespan=lifespan)


WEB = Path(__file__).parent / "web"
app.mount("/static", StaticFiles(directory=WEB), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/sw.js", include_in_schema=False)
def service_worker():
    # Served from the root so it controls the whole app; never cached, so
    # updates reach the phone.
    return FileResponse(WEB / "sw.js", media_type="text/javascript",
                        headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"})


@app.get("/manifest.webmanifest", include_in_schema=False)
def manifest():
    return FileResponse(WEB / "manifest.webmanifest", media_type="application/manifest+json")


def _check_token(supplied: str | None) -> None:
    expected = load_settings().admin_token
    if not expected:
        raise HTTPException(503, "ADMIN_TOKEN is not configured")
    if not supplied or not hmac.compare_digest(supplied, expected):
        raise HTTPException(401, "unauthorized")


SESSION_COOKIE = "training_token"
SESSION_DAYS = 400


def require_admin(x_admin_token: str | None = Header(default=None),
                  training_token: str | None = Cookie(default=None)) -> None:
    """Admin token from the header (curl) or the session cookie (the app)."""
    _check_token(x_admin_token or training_token)


@app.middleware("http")
async def timing(request: Request, call_next):
    t0 = time.perf_counter()
    response = await call_next(request)
    if request.method != "GET" or request.url.path.startswith("/oauth/"):
        from app import screen_cache
        screen_cache.bump()                 # a write: saved screens are out of date
    ms = (time.perf_counter() - t0) * 1000
    response.headers["Server-Timing"] = f"app;dur={ms:.0f}"
    if request.url.path.startswith("/api/") and ms > 1500:
        log.warning("slow %s %s: %.0f ms", request.method, request.url.path, ms)
    return response


@app.post("/api/session")
def create_session(response: Response, token: str = Body(..., embed=True)) -> dict:
    """Trade the admin token for a long-lived HttpOnly cookie, so the phone
    doesn't depend on page storage (which iOS can clear or separate)."""
    _check_token(token.strip())
    response.set_cookie(SESSION_COOKIE, token.strip(), max_age=SESSION_DAYS * 86400,
                        httponly=True, secure=True, samesite="strict", path="/")
    return {"ok": True}


@app.get("/healthz")
def healthz(db: int = 0) -> dict:
    """Liveness; with ?db=1 also a real round trip through the connection pool
    (no personal data: timing and pool counters only)."""
    out = {"ok": True, "today": clock.today().isoformat(), "now": clock.now().isoformat(),
           "database": {k: v for k, v in MIGRATIONS.items() if k != "applied"}
                       | {"applied_now": len(MIGRATIONS.get("applied", []))}}
    if db:
        from app import db as _db
        t0 = time.perf_counter()
        try:
            stats = _db._get_pool().get_stats()
            out["pool"] = {k: stats.get(k) for k in ("pool_size", "pool_available", "requests_waiting",
                                                     "requests_errors", "connections_lost", "requests_num")}
            with _db._get_pool().connection(timeout=5) as conn:
                conn.execute("select 1").fetchone()
            out["db_roundtrip_ms"] = round((time.perf_counter() - t0) * 1000)
        except Exception as e:
            out["ok"] = False
            out["db_error"] = f"{type(e).__name__}: {e}"[:200]
    return out


@app.get("/api/state", dependencies=[Depends(require_admin)])
def state() -> dict:
    """Today as the server sees it: phase, health gate, races."""
    from app import db
    from app.health.state import MorningSignals, gate as health_gate
    from app.periodization.phases import NoPhaseDefined, PhaseTableError, phase_for, validate_phases

    today = clock.today()
    try:
        with db.connect() as conn:
            phases = db.load_phases(conn)
            episode = db.open_episode(conn, today)
            races = db.races(conn)
    except MissingConfig as e:
        raise HTTPException(503, str(e))

    try:
        validate_phases(phases)
        p = phase_for(phases, today)
        phase = {"name": p.name, "kind": p.kind, "start": p.start_date, "end": p.end_date}
    except PhaseTableError as e:
        phase = {"error": "phase table invalid", "problems": e.problems}
    except NoPhaseDefined as e:
        phase = {"error": str(e)}

    # Morning signals arrive with Oura ingest; until then the gate runs on
    # the health episode alone.
    g = health_gate(episode, MorningSignals(), today)
    return {
        "today": today,
        "phase": phase,
        "health": {"status": g.status.value, "prescriptions_allowed": g.prescriptions_allowed,
                   "reasons": list(g.reasons)},
        "races": [{**r, "days_until": clock.days_until(r["race_date"], today)} for r in races],
    }


@app.get("/api/today", dependencies=[Depends(require_admin)])
def api_today(checkin: int | None = Query(default=None)) -> dict:
    """Today's sessions, the next 4 days, health gate, go/no-go, recent activity.
    ``checkin``: a session id from a "How was it?" notification."""
    from app import db, screen_cache, strength, today as today_view
    try:
        with db.connect() as conn, strength.reading_sets():
            t = clock.today()
            if checkin is not None:
                return today_view.build(conn, t, checkin_id=checkin)
            return screen_cache.get_or_build(conn, ("today",), t, lambda: today_view.build(conn, t))
    except MissingConfig as e:
        raise HTTPException(503, str(e))


@app.post("/api/checkin", dependencies=[Depends(require_admin)])
def api_checkin(planned_workout_id: int | None = Body(default=None, embed=True),
                activity_id: int | None = Body(default=None, embed=True),
                rpe: int | None = Body(default=None, embed=True, ge=1, le=10),
                felt: str | None = Body(default=None, embed=True, pattern="^(good|fine|bad)$"),
                pain: bool = Body(default=False, embed=True),
                pain_detail: str | None = Body(default=None, embed=True, max_length=200),
                note: str | None = Body(default=None, embed=True, max_length=1000),
                heat_symptoms: bool = Body(default=False, embed=True)) -> dict:
    """Save a post-workout check-in; returns its effect on the next 48 hours."""
    from app import checkins, db
    try:
        with db.connect() as conn:
            r = checkins.submit(conn, planned_workout_id=planned_workout_id, activity_id=activity_id, rpe=rpe,
                                felt=felt, pain=pain, pain_detail=pain_detail, note=note,
                                heat_symptoms=heat_symptoms)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except LookupError as e:
        raise HTTPException(404, str(e))
    return {"ok": True, "effects": r["effects"], "check_in_on": r["check_in"]["check_in_on"]}


@app.post("/api/checkin/skip", dependencies=[Depends(require_admin)])
def api_checkin_skip(planned_workout_id: int = Body(..., embed=True),
                     reason: str | None = Body(default=None, embed=True, pattern="^(busy|tired|sick|weather)$")) -> dict:
    from app import checkins, db
    try:
        with db.connect() as conn:
            return checkins.skip(conn, planned_workout_id, reason, clock.today())
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(409, str(e))


@app.post("/api/health/clear", dependencies=[Depends(require_admin)])
def api_health_clear(physician_clearance: bool = Body(..., embed=True),
                     fever_free_48h: bool = Body(..., embed=True),
                     rhr_near_baseline_3d: bool = Body(..., embed=True)) -> dict:
    """"I've been cleared": record all three exit criteria (Patrick confirms
    each) and start the return phase today; then re-plan."""
    from app import db
    from app.health.state import begin_return, record_criterion
    if not (physician_clearance and fever_free_48h and rhr_near_baseline_3d):
        raise HTTPException(400, "All three must be true to end the hold.")
    today = clock.today()
    with db.connect() as conn:
        ep = db.open_episode(conn)
        if ep is None or ep.return_started_on is not None:
            raise HTTPException(409, "There is no health hold to clear.")
        for k in ("physician_clearance", "fever_free_48h", "rhr_near_baseline_3d"):
            ep = record_criterion(ep, k, today)
        ep = begin_return(ep, today)
        conn.execute(
            """update health_episodes set criteria_met = %s::jsonb, return_started_on = %s, return_ends_on = %s,
               notes = coalesce(notes, '') || %s where id = %s""",
            (json.dumps({k: v.isoformat() for k, v in ep.criteria_met.items()}), ep.return_started_on,
             ep.return_ends_on, f" Cleared in the app on {today}: all three criteria confirmed by Patrick.", ep.id))
        conn.commit()
    _replan_in_background(trigger="rebase")
    return {"ok": True, "return_started_on": ep.return_started_on, "return_ends_on": ep.return_ends_on,
            "message": f"Hold ended. Easy comeback through {ep.return_ends_on:%b %-d}; your plan is being rebuilt."}


@app.get("/api/push/key", dependencies=[Depends(require_admin)])
def api_push_key() -> dict:
    from app import db
    from app.integrations import webpush
    with db.connect() as conn:
        return {"public_key": webpush.keys(conn)[1]}


@app.post("/api/push/subscribe", dependencies=[Depends(require_admin)])
def api_push_subscribe(request: Request, subscription: dict = Body(..., embed=True)) -> dict:
    from app import db
    from app.integrations import webpush
    if not subscription.get("endpoint") or not (subscription.get("keys") or {}).get("p256dh"):
        raise HTTPException(400, "invalid subscription")
    base = load_settings().public_base_url or str(request.base_url).rstrip("/").replace("http://", "https://")
    with db.connect() as conn:
        webpush.keys(conn)
        conn.execute("update integrations set extra = extra || jsonb_build_object('contact', %s::text) "
                     "where provider = 'vapid'", (base,))
        conn.execute("""insert into push_subscriptions (endpoint, keys, user_agent) values (%s, %s::jsonb, %s)
                        on conflict (endpoint) do update set keys = excluded.keys, user_agent = excluded.user_agent""",
                     (subscription["endpoint"], json.dumps(subscription["keys"]), request.headers.get("user-agent")))
        conn.commit()
    return {"ok": True}


@app.post("/api/push/test", dependencies=[Depends(require_admin)])
def api_push_test() -> dict:
    from app import db, notify
    with db.connect() as conn:
        notify.queue(conn, "test", "Test notification", "Notifications are working.", url="/")
        conn.commit()
        sent = notify.dispatch(conn, only_tests=True)
        err = conn.execute("select error from notifications where kind = 'test' and title = 'Test notification' "
                           "order by id desc limit 1").fetchone()
    return {"sent": bool(sent), "error": None if sent else (err or {}).get("error")}


@app.get("/api/notify/prefs", dependencies=[Depends(require_admin)])
def api_notify_prefs() -> dict:
    from app import db, notify
    with db.connect() as conn:
        n = conn.execute("select count(*) as n from push_subscriptions").fetchone()["n"]
        return {"prefs": notify.prefs(conn), "phones": n}


@app.post("/api/notify/prefs", dependencies=[Depends(require_admin)])
def api_notify_prefs_set(prefs: dict = Body(..., embed=True)) -> dict:
    from app import db, notify
    clean = {k: bool(v) for k, v in prefs.items() if k in notify.KINDS}
    with db.connect() as conn:
        conn.execute("update profile set notification_prefs = notification_prefs || %s::jsonb where id = 1",
                     (json.dumps(clean),))
        conn.commit()
        return {"prefs": notify.prefs(conn)}


@app.get("/api/plan/proposals", dependencies=[Depends(require_admin)])
def api_proposals() -> list:
    from app import db
    with db.connect() as conn:
        return conn.execute("select id, source, explanation, reason, flags, created_at from plan_proposals "
                            "where status = 'pending' order by created_at desc limit 10").fetchall()


@app.post("/api/plan/proposals/{proposal_id}/apply", dependencies=[Depends(require_admin)])
def api_apply_proposal(proposal_id: str, accepted_warns: list[str] = Body(default=[], embed=True)) -> dict:
    """The Confirm button: applies a proposal if it still passes every rule."""
    from app import db
    from app.planning import changes
    try:
        with db.connect() as conn:
            return changes.apply(conn, proposal_id, accepted_warns, clock.today())
    except changes.ChangeError as e:
        raise HTTPException(409, str(e))


@app.post("/api/plan/proposals/{proposal_id}/cancel", dependencies=[Depends(require_admin)])
def api_cancel_proposal(proposal_id: str) -> dict:
    from app import db
    from app.planning import changes
    with db.connect() as conn:
        changes.cancel(conn, proposal_id)
    return {"cancelled": True}


@app.post("/api/plan/undo/{batch_id}", dependencies=[Depends(require_admin)])
def api_undo(batch_id: str) -> dict:
    """Undo a plan change (chat edit or auto-rebase) within 7 days."""
    from app import db
    from app.planning import changes
    try:
        with db.connect() as conn:
            return changes.undo(conn, batch_id, clock.today())
    except changes.ChangeError as e:
        raise HTTPException(409, str(e))


@app.get("/api/plan", dependencies=[Depends(require_admin)])
def api_plan(days: int = Query(default=28, ge=1, le=60)) -> dict:
    from app import db, screen_cache, strength, today as view
    with db.connect() as conn, strength.reading_sets():
        t = clock.today()
        return screen_cache.get_or_build(conn, ("plan", days), t,
                                         lambda: view.plan(conn, t - timedelta(days=t.weekday()), days, today=t))


@app.get("/api/trends", dependencies=[Depends(require_admin)])
def api_trends() -> dict:
    from app import db, screen_cache, today as view
    with db.connect() as conn:
        t = clock.today()
        return screen_cache.get_or_build(conn, ("trends",), t, lambda: view.trends(conn, t))


@app.get("/api/season", dependencies=[Depends(require_admin)])
def api_season() -> dict:
    """The season on one page: phases, races, tests, return, checkpoints."""
    from app import db, screen_cache, today as view
    with db.connect() as conn:
        t = clock.today()
        return screen_cache.get_or_build(conn, ("season",), t, lambda: view.season(conn, t))


@app.get("/api/reports", dependencies=[Depends(require_admin)])
def api_reports() -> list:
    from app import db, reports, screen_cache
    with db.connect() as conn:
        return screen_cache.get_or_build(conn, ("reports",), clock.today(), lambda: reports.list_reports(conn))


@app.get("/api/strength/next", dependencies=[Depends(require_admin)])
def api_strength_next(week: str | None = Query(default=None, description="Monday, YYYY-MM-DD; default next week")) -> dict:
    """Recommended lifting weights for a week, from logged Hevy sets and RPE."""
    from datetime import date as _date, timedelta as _td
    from app import clock, db, strength
    if week:
        ws = _date.fromisoformat(week)
    else:
        today = clock.today()
        ws = today - _td(days=today.weekday()) + _td(days=7)
    with db.connect() as conn:
        p = strength.for_week(conn, ws)
        return p.as_dict() | {"markdown": p.markdown()}


@app.get("/api/garmin/push", dependencies=[Depends(require_admin)])
def api_garmin_push_settings() -> dict:
    """Whether planned workouts are sent to the Garmin calendar, and what was sent."""
    from app import db
    from app.integrations import garmin_push
    with db.connect() as conn:
        sent = conn.execute("select plan_date, sport, workout_id from garmin_pushed where plan_date >= current_date "
                            "order by plan_date").fetchall()
        return garmin_push.settings(conn) | {"upcoming": sent}


@app.post("/api/garmin/push", dependencies=[Depends(require_admin)])
def api_garmin_push(enabled: bool | None = Body(default=None, embed=True)) -> dict:
    """Turn sending on or off (optional), then bring the Garmin calendar up to date now."""
    from psycopg.types.json import Jsonb
    from app import clock, db
    from app.integrations import garmin_push
    with db.connect() as conn:
        if enabled is not None:
            cfg = garmin_push.settings(conn) | {"enabled": enabled}
            conn.execute("update profile set user_prefs = user_prefs || %s where id = 1",
                         (Jsonb({"garmin_push": cfg}),))
            conn.commit()
        try:
            return {"settings": garmin_push.settings(conn), "result": garmin_push.sync(conn, clock.today())}
        except Exception as e:
            raise HTTPException(502, f"Garmin: {type(e).__name__}: {e}"[:300])


@app.get("/api/swap/{workout_id}", dependencies=[Depends(require_admin)])
def api_swap_options(workout_id: int) -> dict:
    """Ready-made alternatives for a planned session that pass every check."""
    from app import db
    from app.planning import changes, swap
    with db.connect() as conn:
        try:
            return swap.options(conn, workout_id, clock.today())
        except changes.ChangeError as e:
            raise HTTPException(409, str(e))


@app.post("/api/swap/{workout_id}", dependencies=[Depends(require_admin)])
def api_swap_apply(workout_id: int, key: str = Body(..., embed=True)) -> dict:
    """Apply one swap option (the tap is the confirmation)."""
    from app import db
    from app.planning import changes, swap
    with db.connect() as conn:
        try:
            return swap.apply(conn, workout_id, key, clock.today())
        except changes.ChangeError as e:
            raise HTTPException(409, str(e))


@app.get("/api/approval", dependencies=[Depends(require_admin)])
def api_approval() -> dict:
    """The week waiting for approval (next week from Sunday on), with suggested times."""
    from app import approval, db, screen_cache, strength
    today = clock.today()
    with db.connect() as conn, strength.reading_sets():
        return screen_cache.get_or_build(conn, ("approval",), today,
                                         lambda: approval.preview(conn, approval.week_to_approve(today), today))


@app.post("/api/approval", dependencies=[Depends(require_admin)])
def api_approve(week_start: str = Body(..., embed=True), lift_swaps: bool = Body(True, embed=True)) -> dict:
    """Approve a week: snapshot its times, then send it to Garmin and the Training calendar."""
    from datetime import date as _date
    from app import approval, db
    ws = _date.fromisoformat(week_start)
    if ws.weekday() != 0:
        raise HTTPException(400, "week_start must be a Monday")
    with db.connect() as conn:
        return approval.approve(conn, ws, clock.today(), accept_swaps=lift_swaps)


def require_phone(x_phone_key: str | None = Header(default=None)) -> None:
    """The phone key (widget + Apple Health weight) and nothing else."""
    from app import phone
    token = load_settings().admin_token
    if not token:
        raise HTTPException(503, "ADMIN_TOKEN is not configured")
    if not x_phone_key or not hmac.compare_digest(x_phone_key, phone.key(token)):
        raise HTTPException(401, "phone key required")


@app.get("/api/phone/setup", dependencies=[Depends(require_admin)])
def api_phone_setup(request: Request) -> dict:
    """The phone key and addresses, for the one-time widget and Shortcut setup."""
    from app import phone
    s = load_settings()
    base = s.public_base_url or str(request.base_url).rstrip("/")
    return {"key": phone.key(s.admin_token), "header": "X-Phone-Key", "base": base,
            "widget_script": f"{base}/phone/widget.js", "weight_url": f"{base}/phone/weight"}


@app.get("/phone/widget", dependencies=[Depends(require_phone)])
def phone_widget() -> dict:
    from app import db, phone, today as today_view
    with db.connect() as conn:
        return phone.widget(today_view.build(conn, clock.today()))


@app.post("/phone/weight", dependencies=[Depends(require_phone)])
def phone_weight(weight_lb: float | None = Body(default=None, embed=True),
                 weight_kg: float | None = Body(default=None, embed=True),
                 day: str | None = Body(default=None, embed=True),
                 bf_pct: float | None = Body(default=None, embed=True)) -> dict:
    """A weigh-in from Apple Health (iOS Shortcut): weight_lb or weight_kg; ``day``: YYYY-MM-DD,
    default today; bf_pct optional (a smart scale's body fat)."""
    from datetime import date as _date
    from app import db, phone
    try:
        if weight_lb is None and weight_kg is None:
            raise ValueError("send weight_lb or weight_kg")
        weight_lb = weight_lb if weight_lb is not None else weight_kg * 2.20462
        if bf_pct is not None and bf_pct <= 1:
            bf_pct *= 100                                   # Health hands body fat over as a fraction
        d = _date.fromisoformat(day[:10]) if day else clock.today()
        with db.connect() as conn:
            return phone.save_weight(conn, weight_lb, d, clock.today(), bf_pct)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/phone/widget.js", include_in_schema=False)
def phone_widget_js(request: Request) -> Response:
    """The Scriptable widget script, with this server's address filled in. No secrets:
    the key is pasted into the phone's Keychain on first run."""
    s = load_settings()
    base = s.public_base_url or str(request.base_url).rstrip("/")
    js = (Path(__file__).parent / "web" / "phone-widget.js").read_text().replace("__BASE__", base)
    return Response(js, media_type="text/javascript")


@app.post("/api/hevy/push", dependencies=[Depends(require_admin)])
def api_hevy_push() -> dict:
    """Write the approved week's lifting into the Hevy routines now."""
    from app import db
    from app.integrations import hevy_push
    try:
        with db.connect() as conn:
            return hevy_push.sync(conn, clock.today(), force=True)
    except Exception as e:
        raise HTTPException(502, f"Hevy: {type(e).__name__}: {e}"[:300])


@app.get("/api/race", dependencies=[Depends(require_admin)])
def api_race() -> dict:
    """Chattanooga: pacing model, race nutrition, wetsuit rules, rollers readiness, heat strain."""
    from app import db
    from app.planning import race_plan
    with db.connect() as conn:
        return race_plan.overview(conn, clock.today())


@app.get("/api/race/wetsuit", dependencies=[Depends(require_admin)])
def api_wetsuit(temp_f: float, race: str | None = None) -> dict:
    """Wetsuit helper: water temperature on race morning -> wetsuit, swimskin, or your call."""
    from app import db
    from app.planning import race_plan
    with db.connect() as conn:
        rules = (race_plan._profile(conn, race or race_plan.CHATT).get("profile") or {}).get("swim", {}).get("wetsuit_rules")
    return race_plan.wetsuit(temp_f, rules)


@app.post("/api/race/analyze", dependencies=[Depends(require_admin)])
def api_race_analyze(race: str = Body(..., embed=True)) -> dict:
    """Run the race-file analysis now (it also runs by itself the morning after a race)."""
    from app import db
    from app.planning import race_plan
    if race not in race_plan.SPEC:
        raise HTTPException(400, "unknown race")
    with db.connect() as conn:
        out = race_plan.analyze(conn, race, clock.today())
        if out:
            from app.planning import volume
            volume.set_ironman_base(conn, clock.today())
        return out or {"analysis": None, "note": "no race-day files yet"}


@app.post("/api/race/debrief", dependencies=[Depends(require_admin)])
def api_debrief(answers: list[str] = Body(..., embed=True), race: str | None = Body(default=None, embed=True)) -> dict:
    """Save the 5-question post-race debrief (weekly notes, read by the coach and the report)."""
    from app import db
    from app.planning import race_plan
    try:
        with db.connect() as conn:
            return race_plan.save_debrief(conn, clock.today(), [a[:2000] for a in answers[:5]], race)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/reminders/{rid}/done", dependencies=[Depends(require_admin)])
def api_reminder_done(rid: int) -> dict:
    """Tick off a reminder (gear bought, doctor seen)."""
    from app import db
    with db.connect() as conn:
        r = conn.execute("update reminders set done_on = %s where id = %s returning id, title",
                         (clock.today(), rid)).fetchone()
        conn.commit()
    if not r:
        raise HTTPException(404, "no such reminder")
    return dict(r)


@app.post("/api/tests/{test_id}/{choice}", dependencies=[Depends(require_admin)])
def api_test_decision(test_id: int, choice: str) -> dict:
    """Apply a pending fitness test's zones, or keep the old ones."""
    from app import db, fitness_tests
    if choice not in ("apply", "reject"):
        raise HTTPException(404, "not found")
    with db.connect() as conn:
        row = fitness_tests.decide(conn, test_id, choice == "apply")
    if not row:
        raise HTTPException(409, "that test isn't waiting for a decision")
    return {"ok": True, "status": row["status"]}


@app.post("/api/lift-changes/{proposal_id}/{choice}", dependencies=[Depends(require_admin)])
def api_lift_change(proposal_id: str, choice: str) -> dict:
    """The Confirm / Cancel buttons on a lifting change the Coach chat proposed (the tap is the OK)."""
    from app import clock, db, lift_changes
    if choice not in ("apply", "cancel"):
        raise HTTPException(404, "not found")
    try:
        with db.connect() as conn:
            if choice == "cancel":
                return {"cancelled": lift_changes.cancel(conn, proposal_id)}
            return lift_changes.apply(conn, proposal_id, clock.today())
    except lift_changes.LiftChangeError as e:
        raise HTTPException(404, str(e))


@app.post("/api/lift-adjust/{adj_id}/{choice}", dependencies=[Depends(require_admin)])
def api_lift_adjust(adj_id: int, choice: str) -> dict:
    """Apply or dismiss a lifting change proposed after a hard or painful check-in."""
    from app import db, lift_adjust
    if choice not in ("apply", "dismiss"):
        raise HTTPException(404, "not found")
    with db.connect() as conn:
        row = lift_adjust.decide(conn, adj_id, choice == "apply")
        if row and row["status"] == "applied":
            try:
                from app import clock
                from app.integrations import hevy_push
                hevy_push.sync(conn, clock.today())
            except Exception:
                pass                      # Hevy is a convenience; the app shows the weights
    if not row:
        raise HTTPException(409, "that change isn't waiting for a decision")
    return {"ok": True, "status": row["status"]}


def require_audit(x_audit_key: str | None = Header(default=None),
                  x_admin_token: str | None = Header(default=None),
                  training_token: str | None = Cookie(default=None)) -> None:
    """The audit agent's read-only key, or Patrick himself (header or app cookie)."""
    from app import audit
    token = load_settings().admin_token
    if not token:
        raise HTTPException(503, "ADMIN_TOKEN is not configured")
    if x_audit_key and hmac.compare_digest(x_audit_key, audit.key(token)):
        return
    _check_token(x_admin_token or training_token)


@app.get("/api/audit/key", dependencies=[Depends(require_admin)])
def api_audit_key() -> dict:
    """The audit agent's read-only key, for the one-time setup form."""
    from app import audit
    return {"header": "X-Audit-Key", "key": audit.key(load_settings().admin_token),
            "host": (load_settings().public_base_url or "").replace("https://", "")}


@app.get("/admin/audit/snapshot", dependencies=[Depends(require_audit)])
def admin_audit_snapshot() -> dict:
    from app import audit, db
    with db.connect() as conn:
        return audit.snapshot(conn, clock.today())


@app.get("/admin/audit/reports", dependencies=[Depends(require_audit)])
def admin_audit_reports() -> list:
    from app import audit, db
    with db.connect() as conn:
        return audit.reports(conn)


@app.post("/admin/audit/reports", dependencies=[Depends(require_audit)])
def admin_audit_save(title: str = Body(...), summary: str = Body(...), findings: list = Body(default=[]),
                     followups: list = Body(default=[])) -> dict:
    from app import audit, db
    with db.connect() as conn:
        try:
            return audit.save(conn, title, summary, findings, followups)
        except ValueError as e:
            raise HTTPException(400, str(e))


@app.get("/api/calendar/feed", dependencies=[Depends(require_admin)])
def api_calendar_feed(request: Request) -> dict:
    """The address of the workout calendar feed, for subscribing once."""
    from app import calendar_feed
    s = load_settings()
    base = s.public_base_url or str(request.base_url).rstrip("/")
    return {"url": f"{base}/calendar/{calendar_feed.key(s.admin_token)}/training.ics",
            "days": calendar_feed.DAYS}


@app.get("/calendar/{key}/training.ics", include_in_schema=False)
def calendar_feed_ics(key: str) -> Response:
    """The coming week's workouts as .ics. The key in the address is the only access check,
    because calendar apps can't send a header; it is derived from ADMIN_TOKEN, not the token."""
    from app import calendar_feed, db
    token = load_settings().admin_token
    if not token or not hmac.compare_digest(key, calendar_feed.key(token)):
        raise HTTPException(404, "not found")
    with db.connect() as conn:
        body = calendar_feed.build(conn, clock.today())
    return Response(body, media_type="text/calendar; charset=utf-8",
                    headers={"Cache-Control": "no-store", "Content-Disposition": 'inline; filename="training.ics"'})


@app.post("/admin/report", dependencies=[Depends(require_admin)])
def admin_report(week: str | None = Query(default=None, description="Monday, YYYY-MM-DD; default last week")) -> dict:
    """Write (or rewrite) a weekly report and re-plan the next 3 weeks."""
    from datetime import date as _date
    from app import db, reports
    t = clock.today()
    ws = _date.fromisoformat(week) if week else t - timedelta(days=t.weekday() + 7)
    if ws.weekday() != 0:
        raise HTTPException(400, "week must be a Monday")
    with db.connect() as conn:
        r = reports.build(conn, ws, today=t)
    return {"week_start": r["week_start"], "model": r["model"], "next_week": r["summary"]["next_week"]}


@app.post("/api/chat", dependencies=[Depends(require_admin)])
def api_chat(message: str = Body(..., embed=True, max_length=4000),
             conversation_id: int | None = Body(default=None, embed=True)) -> dict:
    from app import chat, db
    if not message.strip():
        raise HTTPException(400, "empty message")
    try:
        with db.connect() as conn:
            return chat.ask(conn, message.strip(), conversation_id)
    except MissingConfig as e:
        raise HTTPException(503, str(e))


# Chat replies run in the background: the phone starts one, then checks on it every second or
# two. No request has to stay open for a long answer (iOS drops those when the app is in the
# background), and the reply is saved to the conversation even if the app is closed.
_CHAT_JOBS: dict[str, dict] = {}
_CHAT_LOCK = __import__("threading").Lock()
CHAT_JOB_KEEP_S = 3600


@app.post("/api/chat/start", dependencies=[Depends(require_admin)])
def api_chat_start(message: str = Body(..., embed=True, max_length=4000),
                   conversation_id: int | None = Body(default=None, embed=True),
                   model: str | None = Body(default=None, embed=True)) -> dict:
    import threading
    import uuid
    from app import chat, db
    if not message.strip():
        raise HTTPException(400, "empty message")
    with db.connect() as conn:
        if conversation_id is None:
            conversation_id = conn.execute("insert into conversations (title) values (%s) returning id",
                                           (message.strip()[:60],)).fetchone()["id"]
            conn.commit()
    job_id = uuid.uuid4().hex
    job = {"status": "running", "progress": "Starting", "started": time.time(), "conversation_id": conversation_id}
    with _CHAT_LOCK:
        for k in [k for k, v in _CHAT_JOBS.items() if time.time() - v["started"] > CHAT_JOB_KEEP_S]:
            del _CHAT_JOBS[k]
        _CHAT_JOBS[job_id] = job

    def run():
        def progress(text):
            job["progress"] = text
        try:
            with db.connect() as conn:
                r = chat.ask(conn, message.strip(), conversation_id, progress=progress, model=model)
            job.update(status="done", reply=r["reply"], actions=json.loads(json.dumps(r["actions"], default=str)))
        except MissingConfig as e:
            job.update(status="error", error=str(e))
        except Exception as e:
            log.exception("chat job failed")
            job.update(status="error", error=f"Something went wrong ({type(e).__name__}). Please ask again.")
        finally:
            from app import screen_cache
            screen_cache.bump()            # the chat may have changed the plan
    threading.Thread(target=run, name="chat-job", daemon=True).start()
    return {"job_id": job_id, "conversation_id": conversation_id}


@app.get("/api/chat/models", dependencies=[Depends(require_admin)])
def api_chat_models() -> dict:
    from app import llm
    return {"models": [{"id": k, "label": v} for k, v in llm.CHAT_MODELS.items()], "default": llm.chat_model()}


@app.get("/api/chat/job/{job_id}", dependencies=[Depends(require_admin)])
def api_chat_job(job_id: str) -> dict:
    job = _CHAT_JOBS.get(job_id)
    if not job:
        raise HTTPException(404, "That reply is no longer waiting. Open the chat again to see it.")
    return {k: v for k, v in job.items() if k != "started"} | {"seconds": round(time.time() - job["started"])}


@app.get("/api/chat", dependencies=[Depends(require_admin)])
def api_conversations() -> list:
    from app import chat, db
    with db.connect() as conn:
        return chat.conversations(conn)


@app.get("/api/chat/{conversation_id}", dependencies=[Depends(require_admin)])
def api_conversation(conversation_id: int) -> list:
    from app import chat, db
    with db.connect() as conn:
        return chat.messages(conn, conversation_id)


REFRESH_MIN_GAP_S = 120


@app.post("/api/refresh", dependencies=[Depends(require_admin)])
def api_refresh() -> dict:
    """The app's refresh button: pull the last 2 days from Garmin, Oura and
    Hevy now. A refresh within 2 minutes of the last one reuses it."""
    import threading
    from app import db
    from app.ingest import runner
    with db.connect() as conn:
        recent = conn.execute("""select started_at from sync_runs where kind in ('refresh','manual','morning','nightly')
                                 and started_at > now() - make_interval(secs => %s)
                                 order by started_at desc limit 1""", (REFRESH_MIN_GAP_S,)).fetchone()
        after = conn.execute("select now() as t").fetchone()["t"]
    if recent:
        return {"started": False, "after": recent["started_at"].isoformat()}
    threading.Thread(target=runner.run, kwargs={"kind": "refresh", "days": 2}, daemon=True).start()
    return {"started": True, "after": after.isoformat()}


@app.get("/api/refresh/status", dependencies=[Depends(require_admin)])
def api_refresh_status(after: str = Query(...)) -> dict:
    from app import db
    with db.connect() as conn:
        r = conn.execute("""select finished_at, ok, summary from sync_runs where started_at >= %s::timestamptz
                            order by started_at limit 1""", (after,)).fetchone()
    if not r:
        return {"done": False}
    failed = [k for k, v in (r["summary"] or {}).items() if isinstance(v, dict) and v.get("ok") is False]
    return {"done": r["finished_at"] is not None, "ok": r["ok"], "failed": failed}


@app.post("/admin/sync", dependencies=[Depends(require_admin)])
def admin_sync(days: int = Query(default=3, ge=1, le=730), morning: bool = False) -> dict:
    """Start a sync in the background; poll /admin/sync/status for the result."""
    import threading
    from app.ingest import runner
    kind = "backfill" if days >= 60 else "manual"
    threading.Thread(target=runner.run, kwargs={"kind": kind, "days": days, "morning": morning},
                     daemon=True).start()
    return {"started": kind, "days": days}


@app.get("/admin/sync/status", dependencies=[Depends(require_admin)])
def admin_sync_status() -> dict:
    from app import db
    with db.connect() as conn:
        runs = conn.execute("select id, kind, started_at, finished_at, ok, summary from sync_runs "
                            "order by id desc limit 5").fetchall()
        counts = conn.execute(
            """select (select count(*) from activities) as activities, (select count(*) from laps) as laps,
                      (select count(*) from strength_sets) as strength_sets,
                      (select count(*) from recovery) as recovery_days,
                      (select resting_hr_baseline from profile where id = 1) as resting_hr_baseline""").fetchone()
    return {"counts": counts, "runs": runs}


@app.get("/admin/backup", dependencies=[Depends(require_admin)])
def admin_backup():
    """Download every table as CSVs in one zip (provider tokens left out)."""
    from app import db
    from scripts import backup
    with db.connect() as conn:
        blob = backup.export(conn)
    name = f"training-backup-{clock.today().isoformat()}.zip"
    return Response(blob, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})


@app.get("/admin/diagnostics", dependencies=[Depends(require_admin)])
def diagnostics() -> dict:
    from app.diagnostics import run_all
    return run_all()


@app.get("/oauth/oura/start")
def oura_start(key: str | None = Query(default=None)):
    """Open in a browser: /oauth/oura/start?key=<ADMIN_TOKEN>"""
    _check_token(key)
    from app.integrations import oura
    try:
        return RedirectResponse(oura.authorize_url())
    except MissingConfig as e:
        raise HTTPException(503, str(e))


@app.get("/oauth/oura/callback", response_class=HTMLResponse)
def oura_callback(code: str | None = None, state: str | None = None, error: str | None = None):
    from app import db
    from app.integrations import oura
    if error:
        raise HTTPException(400, f"Oura returned an error: {error}")
    if not code or not state or not oura.verify_state(state):
        raise HTTPException(400, "invalid or expired authorization request; start again")
    tok = oura.exchange_code(code)
    with db.connect() as conn:
        db.save_integration(conn, "oura", access_token=tok["access_token"],
                            refresh_token=tok.get("refresh_token"),
                            expires_at=tok["expires_at"],
                            extra={"scope": tok.get("scope")})
    return "<h1>Oura connected.</h1><p>You can close this tab.</p>"
