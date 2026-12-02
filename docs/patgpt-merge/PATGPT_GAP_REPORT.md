# PatGPT gap report (draft)

**Status:** draft 2, Dec 2 2026 (Patrick's answers on recovery and health history added). Written from PatGPT's code (`pburland/dashboard-2` at `73cda1f`) and
section 3 of the onboarding brief. Felipe's repo has not been read yet, so each "has / differs / lacks"
compares PatGPT against the brief's one-line description of the app, not against its code. Lines marked
**check** need a look at Felipe's code before they are final.

Felipe decides what gets ported (part B). Part C lists conflicts that need a decision before the import.

---

## A. This app's features, line by line

| # | This app (brief §3) | PatGPT | Notes |
|---|---|---|---|
| **Data in** |||
| 1 | Garmin activities and laps (official Personal API; Mac courier fallback) | **differs** | Unofficial `garminconnect` library. A token made once on Patrick's Mac; the server only renews it and stores each renewal (`integrations`). No courier. |
| 2 | Recovery from Garmin (HRV, sleep, resting HR, Body Battery, stress) | **differs** | Recovery comes from **Oura** (OAuth2), not Garmin. Garmin sleep/HRV is ignored on purpose so two devices never disagree (decision 2026-09-23). No Body Battery or stress. See C1. |
| 3 | Weight | **differs** | From Apple Health through an iOS Shortcut (`POST /phone/weight`) and manual entry, not Garmin. |
| 4 | VO2max | **lacks** | |
| 5 | Hevy lifting sessions | **has** | Per set (`strength_sets`), pounds, with manual exclusions (`excluded`, `exclude_reason`). |
| 6 | Load progressions from Hevy, RPE brakes the next load | **has** | `app/strength.py`: e1RM from reps + RPE, smoothed trend, top set and back-offs. Rules from a research report, graded. |
| 7 | FatSecret food diary | **lacks** | PatGPT sets daily fuel targets but logs no food. |
| 8 | Calendar feed (iCal) for travel and conflicts | **differs** | Reads a work calendar (busy times only) for best-time suggestions. Travel is its own table (`travel`), not read from a calendar. |
| 9 | Freshness check on Today and in the coach | **differs** | Today shows one "last synced" time; `sync_runs` and `/admin/diagnostics` record per-source failures. Nothing per source on Today or in the coach. |
| 10 | Race detection over history | **lacks** | Races are entered, not detected. |
| 11 | Fitness numbers (CTL/ATL) | **has** | From HR-based TRIMP (not Garmin load), shown as a trend. |
| **Planning** |||
| 12 | Season plan of record (markdown, row per week) | **differs** | Season is code (`app/planning/season.py`) rendered to a `phases` table with a database-enforced no-gap, no-overlap rule, plus a weekly template per phase (`phase_days`). |
| 13 | Weekly generator from plan row, standing rules, compliance; rule modules + reviewer | **differs** | Generator is pure code; the model never writes sessions. Health gate and validator run first; STOPs are cut, WARNs need acceptance. Re-plans 3 weeks every Sunday; morning auto-rebase. **check** how far Felipe's generator is model-driven now. |
| 14 | Plan versions: approve / lock, restore, move, swap, edit, remove | **differs** | One write path (`app/planning/changes.py`) for every change, a change log with 7-day undo, a Swap button with 2–4 checked alternatives, Sunday week approval. No named versions or restore. |
| 15 | Approved weeks to Garmin as structured workouts (run, bike by power, swim sets, strength) | **differs** | Run, ride, swim to Garmin (14 days ahead; updates only its own workouts). Rides by HR, not power (no outdoor power meter). **Strength goes to Hevy routines, not Garmin.** |
| 16 | Test results (FTP, CSS) judged nightly; accepted test restates zones, prompts, watts | **has** | Run LTHR, bike FTP, swim CSS / T-pace read from the matched activity; applied / pending / invalid, with accept or reject. |
| **Coach** |||
| 17 | Server-side chat thread, rolling summary | **has** | `conversations` / `messages`, summary folded in past ~20 messages. |
| 18 | Long-term facts (`chat_memory`) that override coach docs | **lacks** | Long-term facts live in structured tables (races, goals, health episodes, rules) set by seed migrations, not in a chat memory. |
| 19 | Per-turn context: profile, plan row, rules, activities, recovery, lifts, nutrition, notes, freshness | **has** | Plus weather where he is, work-calendar busy times, health state, the rules list with evidence grades. No freshness. |
| 20 | Plan-change cards, before → after, tick broken rules, approve, watch updates | **has** | Proposal card; confirm by button or a later message; validated again on apply; Garmin updates after. |
| 21 | Stop button, check-ins, memory view and forget | **differs** | Post-workout check-ins (RPE, feel, pain, heat symptoms) drive caution days and flags. No stop button; no memory view (no memory). |
| 22 | Weekly report with the week's truth, next week, strength loads | **has** | Numbers and next week's volume factor by rules; the model only writes the narrative. |
| **Apps** |||
| 23 | Phone PWA (Today, Plan, Reports, coach, push) | **has** | Single-page PWA served by FastAPI, web push written on `cryptography`, notification rules (8:30 PM tomorrow, 5:45 AM only on change, quiet hours, max 4/day). |
| 24 | `app2/` React app, spec-first with BDD | **lacks** | Tests are pytest (38 files), no Gherkin. |
| 25 | Progress view | **has** | Trends and season pages (load, weight, efficiency, three decision trends). |
| **Ops** |||
| 26 | Weekly notes the coach and generator read | **has** | Same typed shape (Felipe's), plus a `race_debrief` type. |
| 27 | `llm_usage` per call | **lacks** | |
| 28 | Monthly health audit | **has** | A scheduled Claude session with a read-only audit key; reports stored in `audit_reports`. |
| 29 | Backups | **has** | Whole database as CSV zip, weekly to GitHub encrypted; restore in one transaction. |

## B. PatGPT features this app lacks, with the case for porting

Ordered by how much they protect the athlete, then by effort.

| Feature | Where | Case for porting |
|---|---|---|
| **Health gate (CLEAR / CAUTION / HOLD / RETURN)** | `app/health/state.py` | An illness or injury hold stops all prescriptions until clearance is recorded; only code can end it, never the model or a date. Protects any athlete, not just Patrick. |
| **Relapse watch** | `app/health/watch.py` | After a hold, resting HR, decoupling and HRV trends flag a slow return before it becomes a relapse. |
| **Plan validator with STOP / WARN** | `app/analysis/validator.py`, `overreach.py` | Long-run jump, one session's share of the week, decoupling: checked *before* a session is shown. Would have stopped the Sep 13 run. |
| **Rules of record with evidence grades** | `app/rules.py` | Every threshold in one place with source and A–D grade; the coach may quote but not invent one. Fits the "coach cites sources" decision (D-121). |
| **Hevy routines written each week** | `app/integrations/hevy_push.py` | The week's lifts land in Hevy with target weights, rests and cues, so the athlete does not copy them by hand. |
| **Lifting card coaching** | `app/lift_coach.py` | Last week's set, why the weight moved, form cue, rest, a push line. |
| **Swap button** | `app/planning/swap.py` | 2–4 checked alternatives for a session without opening chat. |
| **Post-workout check-in → caution days** | `app/checkins.py` | Bad day or pain caps the next two days at Z2; pain twice in 7 days raises an injury note. |
| **Heat go/no-go, heat illness, heat acclimation** | `app/analysis/heat*.py`, `app/health/heat_illness.py` | NWS heat index over the session's hours; tighter limits after a heat illness. Matters for a September Chattanooga. |
| **Travel model: itinerary, travel fatigue, altitude mode** | `app/travel.py`, `app/health/travel_fatigue.py`, `altitude.py` | "Today", weather and best time follow where the athlete is; easy days after flights, time-zone shifts and altitude. |
| **Best-time suggestion** | `app/planning/timing.py` | Picks a slot inside training windows, clear of work meetings, in the best weather. |
| **Training calendar feed (.ics)** | `app/calendar_feed.py` | Approved weeks as time blocks on a separate subscribable calendar. |
| **Race profiles and race plan** | `race_profiles`, `app/planning/race_plan.py` | Course, weather, cutoffs and a verify checklist per race; pacing and fueling marked provisional until data exists. Shared-library material. |
| **Shin-load guardrail** | `app/analysis/shin_load.py` | Weekly running descent with a slowly rising cap. |
| **Daily fuel targets from RMR** | `app/nutrition.py`, `app/bodycomp.py` | Calories by day type, protein, energy-availability floor; weekly weight check adjusts ±175 kcal. Complements FatSecret logging. |
| **Phone widget and Apple Health weight** | `app/phone.py` | Scriptable widget and a Shortcut weigh-in behind a scoped key. |
| **Season checkpoints** | `app/checkpoints.py` | Block-end targets (longest swim, ride, run; resting HR) checked in the weekly report. |
| **Phase table with no-gap constraint** | `db/migrations/001_schema.sql` | The database refuses a gap or overlap in the season, the bug class behind a silent "Build" fallback. |
| **Oura** | `app/integrations/oura.py` | Readiness, temperature deviation and sleep for athletes who wear a ring. See C1. |

## C. Conflicts to decide before the import

1. **Recovery source.** *Decided by Patrick, Dec 2 2026:* he wears a Garmin watch for recovery from now on, to fit this app's Garmin sync; he keeps the Oura ring. Still open: whether PatGPT's Oura recovery history is imported as history, and what replaces the ring's temperature signal (PatGPT's heat-illness check uses it).
2. **Who writes the plan.** PatGPT's rule is "code decides, the model explains". If Felipe's generator lets the model write sessions, the health gate and validator need a place to run before anything is shown. **check** against `scripts/` in Felipe's repo.
3. **Health records.** *Decided by Patrick, Dec 2 2026:* import all of his health history (illness holds, exit criteria, return phases, check-in pain and heat notes). It needs a home in the target schema (see the mapping), and admins can view it (D-117).
4. **Strength to Hevy or Garmin.** PatGPT writes Hevy routines; this app pushes strength to Garmin. Running both would duplicate.
5. **Cutover.** PatGPT's Garmin workouts (`garmin_pushed`) and Hevy routines must be removed or handed over on the day this app starts pushing, or Patrick's watch gets two plans.
