"""Barbell loads you can actually build (Patrick, Dec 15 2026: "keep in mind the denominations of
weight ... 95 on squat would be a 25 plate on either side so switching to 85 would mean removing
those plates and adding on a new combo ... denominations are 5, 10, 25, and 45 lbs plates for 45lb
barbell").

Every barbell load is 45 + 2 x (plates per side), so it ends in 5: 95, 105, 115, ... A top set is
rounded to the nearest such load (down on a tie). Back-off sets are reached by taking plates OFF the
outside of the bar, never by reloading it: the top set is built from the plates (e.g. 10 + 10 + 5
rather than one 25) that leave the back-off load when the outer ones come off. If no strip-down
lands within 10 lb (or 6%) of the back-off the progression asks for, the back-off is rounded on its
own and the card says to reload."""
from __future__ import annotations

import re

BAR = 45
PLATES = (45, 25, 10, 5)
MAX_PER_SIDE = 6


def loadable(lb: float | None, up: bool = False) -> float | None:
    """The nearest load buildable from the plates (a tie goes down, or up with ``up``)."""
    if lb is None:
        return None
    k = (lb - BAR) / 10
    lo = int(k // 1)
    frac = k - lo
    k = lo + 1 if frac > 0.5 or (up and frac == 0.5) else lo
    return float(BAR + 10 * max(0, k))


def _last_weight(r) -> float | None:
    m = re.match(r"\s*([\d.]+)", getattr(r, "last", "") or "")
    return float(m.group(1)) if m else None


def ways(per_side: int, max_n: int = MAX_PER_SIDE) -> list[tuple[int, ...]]:
    """Every way to make ``per_side`` lb from the plates, heaviest (innermost) first."""
    out: list[tuple[int, ...]] = []

    def go(left: int, start: int, acc: tuple[int, ...]):
        if left == 0:
            out.append(acc)
            return
        if len(acc) >= max_n:
            return
        for i in range(start, len(PLATES)):
            p = PLATES[i]
            if p <= left:
                go(left - p, i, acc + (p,))
    go(per_side, 0, ())
    return out


def strip(top: float, target: float) -> tuple[tuple[int, ...], tuple[int, ...], float] | None:
    """The best (top plates, plates taken off, back-off load): back-off near ``target`` by removing outer
    plates only; fewer plates preferred (1.5 lb of accuracy per extra plate)."""
    per_side = int(round((top - BAR) / 2))
    best = None
    for w in ways(per_side):
        for keep in range(len(w)):                         # remove at least one plate
            load = BAR + 2 * sum(w[:keep])
            score = abs(load - target) + 1.5 * (len(w) - 1)
            if best is None or score < best[0]:
                best = (score, w, w[keep:], float(load))
    return best[1:] if best else None


def _side(plates) -> str:
    return " + ".join(str(p) for p in plates) if plates else "nothing"


def fit(r) -> None:
    """Make a strength Rec's barbell loads buildable, in place, and write the plates on it."""
    if "(Barbell)" not in r.exercise or r.load_lb is None:
        return
    want = getattr(r, "target_lb", None) or r.load_lb
    last = _last_weight(r)
    progressing = last is not None and want > last
    top = max(BAR, loadable(want, up=progressing))
    cap = getattr(r, "max_lb", None)
    while cap is not None and top > cap and top > BAR:
        top -= 10                                    # the cut cap holds
    if progressing and top <= last and r.role == "top":
        r.note = (r.note + "; " if r.note else "") + (
            f"plates move in 10 lb steps: {top:g} again, beat last week by one rep or a lower RPE")
    r.load_lb = top
    greedy = next(iter(ways(int(round((top - BAR) / 2)))), ())
    if not (r.backoff and r.backoff[2] is not None):
        r.plates = f"{_side(greedy)} each side of the 45 bar" if greedy else "the empty 45 bar"
        return
    n, reps, want = r.backoff
    s = strip(top, want)
    if s and abs(s[2] - want) <= max(10, 0.06 * want):
        plates, off, load = s
        r.backoff = (n, reps, load)
        r.plates = (f"{_side(plates)} each side of the 45 bar. Back-offs: take the {_side(off)} off each side "
                    f"({load:g} lb).")
    else:
        load = max(BAR, loadable(want))
        r.backoff = (n, reps, load)
        bo = next(iter(ways(int(round((load - BAR) / 2)))), ())
        r.plates = (f"{_side(greedy)} each side of the 45 bar. Back-offs: reload to {_side(bo)} each side "
                    f"({load:g} lb).")
