from datetime import date

from app import screen_cache as sc


class FakeConn:
    def __init__(self):
        self.w = 0

    def execute(self, sql, *a):
        conn = self

        class R:
            def fetchone(self_inner):
                return {"w": conn.w}
        return R()


def test_reuses_until_a_write_or_a_new_day():
    sc.bump()
    conn, calls = FakeConn(), []
    build = lambda: calls.append(1) or len(calls)
    d = date(2026, 12, 30)
    assert sc.get_or_build(conn, ("today",), d, build) == 1
    assert sc.get_or_build(conn, ("today",), d, build) == 1          # served from the cache
    conn.w += 1                                                       # a sync wrote something
    assert sc.get_or_build(conn, ("today",), d, build) == 2
    sc.bump()                                                         # a POST
    assert sc.get_or_build(conn, ("today",), d, build) == 3
    assert sc.get_or_build(conn, ("today",), date(2026, 12, 31), build) == 4


def test_a_build_that_writes_is_not_kept():
    sc.bump()
    conn, calls = FakeConn(), []

    def build():
        calls.append(1)
        conn.w += 1
        return len(calls)
    d = date(2026, 12, 30)
    sc.get_or_build(conn, ("plan", 28), d, build)
    assert sc.get_or_build(conn, ("plan", 28), d, build) == 2
