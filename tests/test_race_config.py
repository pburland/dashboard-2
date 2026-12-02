"""Race config (Chattanooga as A race) and row-level security on every table."""
from datetime import date

from app import db
from tests.test_ingest import needs_db, conn_now  # noqa: F401  (fixture)


@needs_db
def test_every_table_has_row_level_security(conn_now):  # noqa: F811
    off = [r["tablename"] for r in conn_now.execute(
        "select tablename from pg_tables where schemaname = 'public' and not rowsecurity").fetchall()]
    assert off == [], f"tables without RLS: {off}"


@needs_db
def test_chattanooga_is_the_a_race_and_lake_placid_is_archived(conn_now):  # noqa: F811
    from app.planning import generator
    names = {r["name"]: r for r in db.races(conn_now)}
    assert "IRONMAN Lake Placid" not in names                      # superseded: out of planning
    assert names["IRONMAN Chattanooga"]["race_date"] == date(2027, 9, 26)
    # Dec 2 2026: the B race is Happy Valley; Puerto Rico and Texas are archived, never planned to.
    assert "IRONMAN 70.3 Texas" not in names and "IRONMAN 70.3 Puerto Rico" not in names
    arch = {r["name"]: r["status"] for r in conn_now.execute("select name, status from races").fetchall()}
    assert arch["IRONMAN 70.3 Texas"] == arch["IRONMAN 70.3 Puerto Rico"] == "superseded"
    hv = names["IRONMAN 70.3 Pennsylvania Happy Valley"]
    assert hv["race_date"] == date(2027, 5, 23) and hv["priority"] == 2
    assert generator._a_race(conn_now, date(2026, 12, 1))["name"] == "IRONMAN 70.3 Pennsylvania Happy Valley"
    assert generator._a_race(conn_now, date(2027, 5, 24))["name"] == "IRONMAN Chattanooga"
    hp = conn_now.execute("""select p.profile, p.checklist from race_profiles p join races r on r.id = p.race_id
                             where r.name = 'IRONMAN 70.3 Pennsylvania Happy Valley'""").fetchone()
    assert hp["profile"]["bike"]["elevation_m"] == {**hp["profile"]["bike"]["elevation_m"], "low": 864, "high": 1097,
                                                    "verify": True}
    assert hp["profile"]["run"]["finish"]["verify"] is True and hp["profile"]["swim"]["current"].startswith("none")
    assert len(hp["checklist"]) == 12 and [c["status"] for c in hp["checklist"]].count("verified") == 1
    prof = conn_now.execute("""select p.profile, p.checklist from race_profiles p join races r on r.id = p.race_id
                               where r.name = 'IRONMAN Chattanooga'""").fetchone()
    bike = prof["profile"]["bike"]
    assert bike["miles"] == {"expected": 112, "alt": 116, "verify": True, "note": bike["miles"]["note"]}
    assert bike["elevation_m"]["low"] == 1310 and bike["elevation_m"]["verify"] is True
    assert len(prof["checklist"]) == 9 and all(c["status"] == "unverified" for c in prof["checklist"])
    lp = conn_now.execute("""select r.status, p.profile from races r join race_profiles p on p.race_id = r.id
                             where r.name = 'IRONMAN Lake Placid'""").fetchone()
    assert lp["status"] == "superseded" and lp["profile"]["plan_assumptions"]["peak"] == "2027-07-25"
