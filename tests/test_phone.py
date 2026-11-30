"""Phone: Home Screen widget + weight from Apple Health, behind a scoped key (step 5)."""
import os
from datetime import date, timedelta

import pytest

from app import clock, phone
from tests.test_checkins import conn  # noqa: F401  (fixture: all seeds)
from tests.test_ingest import needs_db


@needs_db
def test_weight_rules(conn):  # noqa: F811
    t = date(2026, 12, 5)
    assert phone.save_weight(conn, 151.24, t, t)["weight_lb"] == 151.2
    assert conn.execute("select source from body_metrics where day = %s", (t,)).fetchone()["source"] == "apple_health"
    with pytest.raises(ValueError):
        phone.save_weight(conn, 40, t, t)                                         # not a body weight
    with pytest.raises(ValueError):
        phone.save_weight(conn, 150, t + timedelta(days=1), t)                    # future
    conn.execute("insert into body_metrics (day, weight_lb, source) values ('2026-12-04', 149.8, 'dexa')")
    r = phone.save_weight(conn, 151.0, date(2026, 12, 4), t)
    assert not r["saved"] and conn.execute("select weight_lb from body_metrics where day = '2026-12-04'"
                                           ).fetchone()["weight_lb"] == 149.8      # DEXA wins


@needs_db
def test_phone_key_only_unlocks_the_phone_endpoints(conn, monkeypatch):  # noqa: F811
    from fastapi.testclient import TestClient
    from app import db, main
    monkeypatch.setenv("ADMIN_TOKEN", "secret-admin")
    monkeypatch.setenv("SCHEDULER", "off")
    monkeypatch.setenv("SUPABASE_DB_URL", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setattr("app.integrations.calendar.busy", lambda *a, **k: [])
    conn.commit()
    k = {"X-Phone-Key": phone.key("secret-admin")}
    c = TestClient(main.app)
    w = c.get("/phone/widget", headers=k)
    assert w.status_code == 200 and {"status", "color", "sessions", "race"} <= set(w.json())
    today = clock.today().isoformat()
    r = c.post("/phone/weight", headers=k, json={"weight_kg": 68.5, "day": today + " 07:12"})
    assert r.status_code == 200 and r.json()["weight_lb"] == 151.0
    assert c.post("/phone/weight", headers=k, json={"weight_lb": 999}).status_code == 400
    # Nothing else.
    assert c.get("/api/today", headers=k).status_code == 401
    assert c.get("/admin/audit/snapshot", headers=k).status_code == 401
    assert c.get("/phone/widget", headers={"X-Phone-Key": "wrong"}).status_code == 401
    assert c.get("/phone/widget").status_code == 401
    # Setup needs the admin token; the script carries the address but no key.
    s = c.get("/api/phone/setup", headers={"X-Admin-Token": "secret-admin"}).json()
    assert s["key"] == k["X-Phone-Key"]
    js = c.get("/phone/widget.js").text
    assert "__BASE__" not in js and "/phone/widget" in js and k["X-Phone-Key"] not in js
    if db._pool is not None:
        db._pool.close()
        db._pool = None
