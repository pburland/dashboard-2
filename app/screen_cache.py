"""Answers for the read-only screens (Today, Plan, Trends, Season, Reports, the
week to approve), kept until the data under them changes.

The database is a long way from the server (a round trip is ~130 ms), and Today
alone runs ~80 queries, so building it fresh costs seconds. A cached answer is
reused only while all of these still hold:
  * the same day (and the same request arguments);
  * no write request (POST/PUT/PATCH/DELETE, OAuth callback) since it was built;
  * the database's write counters (pg_stat_user_tables) haven't moved, which
    catches syncs and background re-plans that run outside a request;
  * it is under MAX_AGE_S old (a safety net).
Checking costs one tiny query instead of rebuilding the screen.
"""
from __future__ import annotations

import threading
import time

MAX_AGE_S = 15 * 60

_lock = threading.Lock()
_cache: dict[tuple, tuple] = {}
_generation = 0

FINGERPRINT_SQL = """select coalesce(sum(n_tup_ins + n_tup_upd + n_tup_del), 0)::bigint as w
                     from pg_stat_user_tables"""


def bump() -> None:
    """Something was written: forget every saved screen."""
    global _generation
    with _lock:
        _generation += 1
        _cache.clear()


def fingerprint(conn) -> int | None:
    try:
        return int(conn.execute(FINGERPRINT_SQL).fetchone()["w"])
    except Exception:                       # no stats view: never serve from the cache
        return None


def get_or_build(conn, key: tuple, day, build):
    """``build()`` unless an answer for ``key`` on ``day`` is still good."""
    fp = fingerprint(conn)
    with _lock:
        gen = _generation
        hit = _cache.get(key)
    if fp is not None and hit and hit[0] == gen and hit[1] == fp and hit[2] == day \
            and time.monotonic() - hit[3] < MAX_AGE_S:
        return hit[4]
    out = build()
    after = fingerprint(conn)               # building must not have written anything
    if fp is not None and after == fp:
        with _lock:
            if _generation == gen:
                _cache[key] = (gen, fp, day, time.monotonic(), out)
    return out


WARM_DELAY_S = 3        # let the database's write counters settle after a sync


def warm_later() -> None:
    """After a sync, rebuild Today and Plan in the background so the next open is instant."""
    def go():
        time.sleep(WARM_DELAY_S)
        try:
            from datetime import timedelta
            from app import clock, db, strength, today as view
            t = clock.today()
            with db.connect() as conn, strength.reading_sets():
                get_or_build(conn, ("today",), t, lambda: view.build(conn, t))
                get_or_build(conn, ("plan", 28), t,
                             lambda: view.plan(conn, t - timedelta(days=t.weekday()), 28, today=t))
        except Exception:
            pass                            # only a head start; the screens still build on demand
    threading.Thread(target=go, name="screen-warm", daemon=True).start()
