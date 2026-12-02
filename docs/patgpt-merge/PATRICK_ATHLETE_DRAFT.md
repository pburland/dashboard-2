# Patrick's athlete draft (draft 1, for Patrick to correct)

**Written:** Dec 2 2026, from PatGPT's records (seed migrations to `031`, and PatGPT's audit snapshot of
Dec 2 2026). Nothing here is a new guess: every value names where it came from. Patrick confirms or
corrects each line before it goes into the app.

**Source tags:** **lab** = measured in a lab · **test** = field test · **observed** = seen in data, not
tested · **set** = a choice Patrick made · **default** = a coaching default PatGPT used · **none** = no
value exists yet.

## `athletes` row

| Field | Value | Source |
|---|---|---|
| name | Patrick Burland | set (Dec 2 2026) |
| role | admin (D-117) | brief |
| timezone | America/New_York (Arlington, VA) | set |
| units | imperial: lb, miles, yards | set (PatGPT stores lb and mi) |
| Max HR | 190 bpm | observed (Garmin run, Sep 1 2026). Not for zones. |
| Run LTHR / zones | — | **none.** No test recorded yet (PatGPT audit, Dec 2 2026). |
| Bike FTP / LTHR | — | **none.** Bike test scheduled for Dec 16. |
| Swim CSS | — | **none.** CSS test (400 + 200) scheduled. |
| Run paces | — | **none.** Follow from the run test. |
| Easy HR cap until tested | run 125–145, ride 110–140 bpm | default (PatGPT Garmin workouts) |
| Weekly template | Mon swim technique · Tue Push + easy run · Wed Pull + bike · Thu Legs + swim · Fri easy run · Sat long ride · Sun long run | set (Base 3, from Dec 14 2026; template varies by period) |
| Training windows | weekdays after 4:30 PM, no mornings; Saturday free; Sunday not 9 AM–1 PM | set (Oct 2026) |
| Max time per day | 3.5 h | set |
| Max sessions per day | — | **ask Patrick** (PatGPT caps time, not sessions) |
| Pool length | 25 yd | set (Dec 1 2026) |
| A race | IRONMAN Chattanooga, Sun Sep 26 2027 | set; registered Nov 29 2026 |
| B race | IRONMAN 70.3 Pennsylvania Happy Valley, Sun May 23 2027 | set Dec 2 2026; **not registered yet** |

## Race calendar (`races`)

| Race | Date | Priority | Goal | Source |
|---|---|---|---|---|
| IRONMAN Chattanooga (140.6) | 2027-09-26 | A | 12:35, stretch 12:30 (range 12:30–12:45) | estimate: 20% better than the full-distance equivalent of Eagleman 7:19:30. Provisional until the July pacing model. |
| IRONMAN 70.3 Pennsylvania Happy Valley | 2027-05-23 | B | none set | — |

**History (import with status, for context):** Eagleman 70.3, 7:19:30 (swim 42:41, bike 3:40:29,
run 2:39:46), the baseline every goal is built from (Eagleman's date isn't recorded in PatGPT). Superseded:
70.3 Puerto Rico (Mar 14 2027), 70.3 Texas (candidate), IRONMAN Lake Placid (Jul 25 2027, sold out),
Marine Corps Marathon (Oct 25 2026, dropped after mono).

**Course guides (shared library):** PatGPT has a course profile and a verify checklist for both active
races (swim, bike, run, weather, cutoffs, fuel, travel), most items still marked "verify".

## athlete_profile (first draft)

- Amateur triathlete in Arlington, VA who also lifts; calls himself an AI and tech layman. *(set)*
- **Health:** illness hold from Sep 15 2026 (mono). Return phase Nov 23 – Dec 13 2026; the hold closes
  at the end of the return. Full history is imported (Patrick, Dec 2 2026). *(PatGPT health record)*
- **Watch-outs:** shins go first; downhill running loads them hardest. *(set, Nov 29 2026)* Heat: the
  Sep 13 2026 long run in ~85°F drifted HR 133 → 153. *(observed)*
- **Left leg** 6% less lean mass than right (DEXA): raise at the bike fit. *(lab)*
- **Trips:** Cotopaxi (Ecuador, altitude), March 2027, ~8 days: no training there, easy days after. *(set)*
- **Recovery data:** Garmin watch from Dec 2026 (to match the app); also wears an Oura ring. *(set, Dec 2 2026)*

## body_composition

| Measure | Value | Source |
|---|---|---|
| DEXA, Sep 18 2026 | 160 lb, 19.4% fat, 124 lb lean, bone density normal | **lab** (taken during mono) |
| RMR, Sep 23 2026 | 1,958 kcal/day (+12% vs predicted) | **lab** (during mono; retest planned) |
| Working RMR | 1,850 kcal/day | estimate (until a healthy retest) |
| Daily-life factor | RMR × 1.35 | default |
| Protein | 160 g/day | set |
| Goal | build muscle, then lean out: surplus Dec 14 2026 – Feb 28 2027 (+350 lifting days / +150 other), maintenance through Chattanooga, off-season surplus Oct 2027 – Jan 2028 (+400 / +300), lean out Feb–Apr 2028; max gain 0.5 lb/week | set (Nov 29 2026; dates re-derived for Happy Valley, Dec 2 2026) |
| Scale | getting a Garmin or Withings scale; history so far from Apple Health | set (Dec 2 2026) |

## Strength goals (strength_plan)

| Goal | Now | Target | Source |
|---|---|---|---|
| Bench press 1RM | ~145 lb (Nov 30 2026) | 185 by Sep 26 2027 (stretch 195); checkpoints 160 Jan 31, 175 Apr 11, 180 Jun 20 | set; "now" is an estimate after mono |
| Squat 1RM | ~145 lb (Nov 30 2026) | 185 by Sep 26 2027 (stretch 205); checkpoints 160 Jan 31, 170 Apr 11, 175 Jun 20 | set; estimate |
| Lifting blocks | — | hypertrophy to Jan 31, max strength Feb 1 – Apr 11, maintenance to the 70.3, short block in June, Ironman maintenance | set (Dec 2 2026) |
| Off-season | — | bench 225 / squat 315, Oct 25 2027 – Jan 2028 | set |

## Questions for Patrick

1. Max sessions per day?
2. Are the HR caps above still right until the tests are in, or should the app wait for tests?
3. Has the run test (scheduled Dec 1) been done? PatGPT has no result.
4. Anything PatGPT never knew that the coach should (injuries, gear, work travel, power meter)?
