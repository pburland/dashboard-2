"""In-process scheduler (one background thread in the web service).

  03:00 ET  nightly   sync the last 3 days
  05:30 ET  morning   sync the last 2 days, then heat + readiness checks
  startup   backfill  once, 365 days, if no backfill has ever succeeded
  evenings activity  every 30 min while today's ride, run or swim has no
                      activity yet (weekdays 16:30-21:30, weekends 07:00-21:30):
                      Garmin only, then "How was it?" 30 min after it ends
  Sun 19:00 weekly    sync the week, write the weekly report, re-plan the
                      next 3 weeks (catches up the next day if missed)

Runs are recorded in ``sync_runs``; "already ran today" is read from there,
so a restart never repeats a job. A separate Railway cron service would work
too, but this keeps the whole system to one service.
"""
from __future__ import annotations

import logging
import os
import threading
import time as _time
from datetime import datetime, time, timedelta

from app import clock, db
from app.ingest import runner

log = logging.getLogger("training.scheduler")
JOBS = (("nightly", time(3, 0), 3, False), ("morning", time(5, 30), 2, True))
BACKFILL_DAYS = 365
TICK_S = 60


CATCH_UP_HOURS = 3


def due(kind: str, at: time, now: datetime, ran_today: set[str]) -> bool:
    """Due from its scheduled time until CATCH_UP_HOURS later, once a day.
    A restart at 9 PM must not run the 05:30 morning check."""
    start = datetime.combine(now.date(), at, tzinfo=now.tzinfo)
    return start <= now < start + timedelta(hours=CATCH_UP_HOURS) and kind not in ran_today


def _ran_today(conn, today) -> set[str]:
    rows = conn.execute(
        """select distinct kind from sync_runs
           where finished_at is not null and (started_at at time zone %s)::date = %s""",
        (clock.tz().key, today)).fetchall()
    return {r["kind"] for r in rows}


BACKFILL_RETRY_HOURS = 6


def _backfill_needed(conn) -> bool:
    """No successful backfill yet, and none attempted recently (a failing
    provider must not be retried every minute)."""
    return not conn.execute(
        """select 1 from sync_runs where kind = 'backfill'
           and (ok or started_at > now() - make_interval(hours => %s))""",
        (BACKFILL_RETRY_HOURS,)).fetchone()


WEEKLY_AT = time(19, 0)
# Oura scores readiness only after the ring syncs with the phone in the
# morning, and a score synced while he is still asleep covers only part of the
# night. Patrick (Dec 22 2026): measure no earlier than 9:30 AM. From 9:30 the
# app re-fetches Oura every 30 minutes until noon, until it holds a score synced
# after 9:30; that fetch replaces any earlier, partial one.
READINESS_FROM, READINESS_UNTIL = time(9, 30), time(12, 0)
READINESS_EVERY_MIN = 30


def readiness_final(synced_at, day, tz) -> bool:
    """True if a recovery row for ``day`` was synced after 9:30 that morning (or later)."""
    if synced_at is None:
        return False
    local = synced_at.astimezone(tz) if synced_at.tzinfo else synced_at.replace(tzinfo=tz)
    return local >= datetime.combine(day, READINESS_FROM, tzinfo=tz)


def readiness_due(conn, now: datetime) -> bool:
    if not (READINESS_FROM <= now.time() < READINESS_UNTIL):
        return False
    have = conn.execute("select readiness, synced_at from recovery where day = %s", (now.date(),)).fetchone()
    if have and have["readiness"] is not None and readiness_final(have["synced_at"], now.date(), now.tzinfo):
        return False
    recent = conn.execute(
        "select 1 from sync_runs where kind = 'oura' and started_at > now() - make_interval(mins => %s)",
        (READINESS_EVERY_MIN,)).fetchone()
    return not recent


# Garmin is otherwise read at 03:00 and 05:30, so a "How was it?" could only
# guess when he trained. While today's endurance session is open, look in
# every half hour across his training windows (weekdays after work, weekends
# all day) and stop once it's matched.
ACTIVITY_EVERY_MIN = 30
ACTIVITY_WEEKDAY_FROM, ACTIVITY_WEEKEND_FROM, ACTIVITY_UNTIL = time(16, 30), time(7, 0), time(21, 30)


def activity_poll_due(conn, now: datetime) -> bool:
    start = ACTIVITY_WEEKEND_FROM if now.weekday() >= 5 else ACTIVITY_WEEKDAY_FROM
    if not (start <= now.time() < ACTIVITY_UNTIL):
        return False
    open_session = conn.execute(
        """select 1 from planned_workouts where plan_date = %s and status = 'planned'
           and activity_id is null and sport in ('run','bike','swim') limit 1""", (now.date(),)).fetchone()
    if not open_session:
        return False
    recent = conn.execute(
        "select 1 from sync_runs where kind = 'activity' and started_at > %s - make_interval(mins => %s)",
        (now, ACTIVITY_EVERY_MIN)).fetchone()
    return not recent


def _activity_poll() -> dict:
    from app import notify
    out = runner.run("activity", days=1, only=("garmin", "evaluate"))
    with db.connect() as conn:
        out["checkin_nudges"] = notify.after_activities(conn, clock.today())
    return out


def report_week_due(now: datetime, have: set) -> date | None:
    """Monday of the week to report on, if its report is due and missing.
    The latest week ending on a Sunday is due from Sunday 19:00."""
    d = now.date()
    sunday = d - timedelta(days=(d.weekday() + 1) % 7)       # today if Sunday, else last Sunday
    if sunday == d and now.time() < WEEKLY_AT:
        sunday -= timedelta(days=7)
    ws = sunday - timedelta(days=6)
    return None if ws in have else ws


def _weekly(ws) -> None:
    from app import notify, reports
    runner.run("weekly", days=8)
    with db.connect() as conn:
        reports.build(conn, ws)
        notify.report_ready(conn, ws)
        try:
            from app import approval, clock
            notify.approval_ready(conn, approval.week_to_approve(clock.today()))
        except Exception:
            log.exception("approval notification failed")
        try:
            from app import clock
            from app.integrations import garmin_push
            log.warning("garmin push after the weekly plan: %s", garmin_push.sync(conn, clock.today()))
        except Exception:                          # the watch is a convenience; the report is what matters
            log.exception("garmin push after the weekly plan failed")


def tick() -> list[str]:
    now = clock.now()
    weekly, oura_catchup, activity = None, False, False
    with db.connect() as conn:
        if _backfill_needed(conn):
            todo = [("backfill", BACKFILL_DAYS, False)]
        else:
            done = _ran_today(conn, now.date())
            todo = [(k, d, m) for k, at, d, m in JOBS if due(k, at, now, done)]
            have = {r["week_start"] for r in conn.execute(
                "select week_start from weekly_summaries where week_start >= %s",
                (now.date() - timedelta(days=21),)).fetchall()}
            oura_catchup = readiness_due(conn, now)
            activity = activity_poll_due(conn, now)
            tried = conn.execute("select 1 from sync_runs where kind = 'weekly' and started_at > now() - interval '6 hours'").fetchone()
            weekly = None if tried else report_week_due(now, have)
    for kind, days, morning in todo:
        log.warning("running %s sync", kind)
        runner.run(kind, days=days, morning=morning)
    if not todo and oura_catchup:
        runner.run("oura", days=1, only=("oura",))
        todo.append(("oura", 1, False))
    if not todo and activity:
        log.warning("evening activity check: %s", _activity_poll())
        todo.append(("activity", 1, False))
    if weekly:
        log.warning("weekly report for %s", weekly)
        _weekly(weekly)
    return [k for k, _, _ in todo] + (["weekly"] if weekly else [])


def _loop() -> None:
    from app import notify
    while True:
        try:
            tick()
        except Exception:
            log.exception("scheduler tick failed")
        try:
            with db.connect() as conn:
                notify.tick(conn)
        except Exception:
            log.exception("notification tick failed")
        _time.sleep(TICK_S)


def start() -> bool:
    if os.environ.get("SCHEDULER", "on").lower() == "off":
        return False
    threading.Thread(target=_loop, name="scheduler", daemon=True).start()
    return True
