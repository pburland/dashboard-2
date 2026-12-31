"""Phone features (approved Nov 2026): a Home Screen widget and weight from Apple Health.

Both use the PHONE KEY, a value derived from ADMIN_TOKEN (like the calendar and
audit keys) that unlocks exactly two things and nothing else:

  GET  /phone/widget   a small summary for the Scriptable widget: the status
                       light, today's sessions, fuel, next race, reminders due
  POST /phone/weight   a weigh-in from an iOS Shortcut that reads Apple Health

It can't read the plan in detail, chat, health notes or settings, and it can't
change anything except adding a weight. Rotating ADMIN_TOKEN changes it.
"""
from __future__ import annotations

import hashlib
import hmac
from datetime import date, timedelta

MIN_LB, MAX_LB = 80.0, 400.0
# IronRick palette: Teal clear, Paper comeback, Hold coral for caution and holds.
STATUS = {"clear": ("Clear to train", "#2fd3b0"), "caution": ("Take it easy", "#fd9690"),
          "return": ("Comeback", "#eff8f5"), "hold": ("Health hold", "#fd9690")}


def key(admin_token: str) -> str:
    return hmac.new(admin_token.encode(), b"phone-widget-and-weight", hashlib.sha256).hexdigest()[:40]


def widget(t: dict) -> dict:
    """The widget's view of Today (``t`` = app.today.build output)."""
    h = t["health"]
    word, color = STATUS.get(h["status"], ("", "#7f9a92"))
    if h["status"] == "return" and h.get("comeback"):
        word = f"Comeback day {h['comeback']['day']}/{h['comeback']['days']}"
    off = ("skipped", "replaced")
    sessions = [{"title": s["title"], "sport": s["sport"], "min": round(s["duration_min"] or 0),
                 "time": (s.get("best_time") or {}).get("label"), "done": s["status"] == "done"}
                for s in t["sessions"] if not s.get("suppressed") and s["status"] not in off]
    fuel = t.get("fuel") or {}
    race = (t.get("races") or [None])[0]
    return {
        "date": t["today"], "status": word, "color": color, "allowed": h["prescriptions_allowed"],
        "why": next((r for r in h["reasons"] if not r.startswith("return to training")), "") if h["status"] != "clear" else "",
        "sessions": sessions,
        "fuel": {"kcal": fuel.get("kcal"), "protein_g": fuel.get("protein_g")} if fuel else None,
        "race": {"name": race["name"].replace("IRONMAN ", "IM "), "days": race["days_until"]} if race else None,
        "reminders": len(t.get("reminders") or []),
        "heads_up": [f["message"] for f in (t.get("day_flags") or [])][:1],
    }


def save_weight(conn, weight_lb: float, day: date, today: date, bf_pct: float | None = None) -> dict:
    """A weigh-in from Apple Health. Sanity-checked; a DEXA or hand-entered value that day wins."""
    if not (MIN_LB <= weight_lb <= MAX_LB):
        raise ValueError(f"weight {weight_lb} lb is outside {MIN_LB:g}-{MAX_LB:g}")
    if day > today or day < today - timedelta(days=7):
        raise ValueError("date must be within the last 7 days")
    if bf_pct is not None and not (3 <= bf_pct <= 50):
        bf_pct = None
    r = conn.execute(
        """insert into body_metrics (day, weight_lb, bf_pct, source) values (%s, %s, %s, 'apple_health')
           on conflict (day) do update set weight_lb = excluded.weight_lb,
             bf_pct = coalesce(excluded.bf_pct, body_metrics.bf_pct), source = 'apple_health'
           where body_metrics.source not in ('dexa', 'manual', 'garmin')
           returning day, weight_lb""", (day, round(weight_lb, 1), bf_pct)).fetchone()
    conn.commit()
    return {"saved": bool(r), "day": day, "weight_lb": round(weight_lb, 1),
            "note": None if r else "kept the DEXA, hand-entered or Garmin scale value for that day"}
