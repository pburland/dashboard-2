# PatGPT → app schema mapping (draft)

**Status:** draft 2, Dec 2 2026 (Patrick's answers added). Source: PatGPT's migrations `db/migrations/001`–`021` (36 tables in
`public`). Target: the onboarding brief §4 (tables and after-keys). Target **column** names wait on
Felipe's `supabase_schema*.sql` and the phase 1 schema (COA-287); until then this maps table to table
and names the PatGPT columns that carry the data.

Legend: **import** (once, by `scripts/import_patgpt.py`) · **synced** (not imported: the nightly sync
rebuilds it) · **recomputed** (not imported: the app derives it) · **drop** (PatGPT-only plumbing) ·
**NO HOME** (data no source recreates and no target table holds: needs a decision).

## Identity and settings

| PatGPT table | → Target | Status | Notes |
|---|---|---|---|
| `profile` | `athletes` | **import** (by hand, deliverable 3) | name, timezone, `lthr_run`, `lthr_bike`, `ftp_watts`, `max_hr_observed` (observed, not tested), `daily_minutes` → max time per day, `user_prefs` → weekly template. `rmr_kcal` / `rmr_measured_on` → `coach_docs.body_composition`. `athlete_blurb` → `coach_docs.athlete_profile`. `assistant_name` dropped (Coach Deidland). |
| `profile.home_lat/home_lng` | — | **NO HOME** | Used for weather and heat. `athletes` has no location. |
| `profile.notification_prefs` | `app_state`? | **NO HOME** | Per-kind push switches. |
| `integrations` | `athlete_credentials` (Vault) | **not imported** | Patrick enters Garmin and Hevy keys fresh. Oura row has no target (see gap report C1). `vapid` is PatGPT's server key: drop. |
| `push_subscriptions` | `push_subscriptions` | **drop** | Phone re-subscribes to the new app. |

## Training data

| PatGPT table | → Target | Status | Notes |
|---|---|---|---|
| `activities` | `activities` | **synced** | PatGPT keys by `(provider, external_id)`; Garmin's id = `external_id`. `garmin_csv` and `manual` rows have no Garmin source: count them before cutover. |
| `laps` | `laps` | **synced** | |
| `activity_heat` | — | **recomputed** | Only if heat is ported. |
| `strength_sets` | `strength_sessions`, `lift_progression` | **synced** | Except `excluded` + `exclude_reason`: manual judgments no sync recreates → **NO HOME** (small; could be weekly notes). |
| `recovery` | `recovery` (athlete_id, date) | **synced** (going forward) | Patrick wears Garmin for recovery from Dec 2026 (his decision). PatGPT's rows are **Oura**: whether to import them as history is open. |
| `body_metrics` (weigh-ins) | `weight` (athlete_id, date) | **import** (history) | PatGPT's weights come from Apple Health and manual entry; no source recreates them. Patrick is getting a Garmin or Withings scale; new weigh-ins sync once it exists. A Withings scale only reaches this app through Garmin Connect (the brief says Withings is not used). |
| `body_metrics` (DEXA rows: `lean_lb`, `fat_lb`, `bmd`, `detail`) | `body_scans` (athlete_id, date, kind) | **import** | DEXA Sep 18 2026. kind = `dexa`. |

## Plan

| PatGPT table | → Target | Status | Notes |
|---|---|---|---|
| `phases` + `phase_days` | `coach_docs.season_plan` (markdown) → `plans` (athlete_id, week_number) | **import** (rendered) | Render each week from `phases` and `phase_days` into the season-plan markdown `scripts/season_plan.py` parses. Format **check** against Felipe's parser. Season version `pa` (Dec 2 2026). |
| `phase_volume_targets` | `plans` (volume per week) | **import** (rendered) | Folded into each week row's volume. |
| `plan_events` (scheduled tests, rehearsals) | `plans` / season plan | **import** (rendered) | Dated one-off sessions. Hard Rule 6: also a week note per event. |
| `planned_workouts` (future) | `plans`, `plan_versions` | **recomputed** | The generator builds them. |
| `planned_workouts` (past, with `status` and `activity_id`) | `weekly_history`? | **recomputed?** | Compliance history the generator reads. If `weekly_history` is derived from synced data only, past "replaced" / "skipped" reasons are lost. **check**. |
| `plan_changes`, `plan_proposals`, `plan_generations`, `plan_approvals` | — | **drop** | Audit and workflow state. |
| `garmin_pushed` | `pushed_workouts` | **drop** | But at cutover, delete the Garmin workouts it lists (gap report C5). |
| `races` | `races` (athlete_id, race_date) | **import** | Active: IRONMAN Chattanooga 2027-09-26 (A), 70.3 Pennsylvania Happy Valley 2027-05-23 (B). `priority` → A/B. `goal_time`, `stretch_time`, `target_splits`, `baseline`, `status`, `registered_on`, `notes`. Superseded / dropped races: import with status, or skip? |
| `race_profiles` | `coach_docs`: course guide (shared) + race plan (per athlete) | **import** | Split: the course facts (`profile`, `checklist`) are shared library; Patrick's pacing and fueling are his. |
| `fitness_tests` | `test_results` | **import** | `kind` run_lthr / bike_ftp / swim_css, `test_date`, `result`, `status`. Drop `planned_workout_id` / `activity_id` links, or re-link to Garmin activity id. |
| `goals` (strength, body comp) | `coach_docs.strength_plan`, `body_composition` | **import** (as docs) | e.g. bench 225 / squat 315. |
| `goals` (nutrition plan: `target.nutrition_plan`) | — | **NO HOME** | Fuel rules (RMR factor, surplus/deficit blocks, protein). Unless fuel targets are ported, store as a coach doc. |

## Coach

| PatGPT table | → Target | Status | Notes |
|---|---|---|---|
| `conversations` | `chat_summary` | **import** | `summary` → the rolling summary. PatGPT allows several conversations; this app has one thread. Merge in date order. |
| `messages` | `chat_messages` | **import** | `role`, `content`, `created_at`. Drop `context_snapshot`, `model`. |
| (none) | `chat_memory` | **written** | PatGPT has no long-term facts table. Facts to seed (dated, Hard Rule 2) come from races, goals, profile and the decisions log, chosen with Patrick. |
| `weekly_notes` | `weekly_notes` | **import** | Same shape (Felipe's). Type `race_debrief` may not exist in the target check constraint. |
| `check_ins` | `check_ins` | **import** | RPE, felt, pain, heat symptoms. Shape **check**: PatGPT's are post-workout, linked to planned/actual sessions. |
| `weekly_summaries` | `weekly_summaries` | **recomputed** | Brief: regenerated. |
| `health_episodes` | — | **import, NO HOME yet** | Patrick: import all health history (Dec 2 2026). Illness holds (mono, Sep 15 → clearance), exit criteria, return phase. Candidate home: `weekly_notes` type `illness` per affected week + a dated `chat_memory` fact, or a new table if the health gate is ported. |
| `heat_events` | `weekly_notes` (illness) | **import, NO HOME yet** | Health history (Patrick: import all). Likely empty today; check. |
| `travel` | `weekly_notes` (travel) or calendar feed | **NO HOME** | Future trips (Cotopaxi, March 2027; race trips) feed travel fatigue and altitude in PatGPT. |
| `reminders` | — | **NO HOME** | Dated to-dos (registration, gear, medical). |
| `flags` | — | **recomputed** | |

## App plumbing

| PatGPT table | Status |
|---|---|
| `sync_runs`, `notifications`, `audit_reports` | **drop** (`audit_reports` could be archived as a file) |

## Things with no home, in one list

`profile` location and notification switches · `strength_sets` exclusions · nutrition plan ·
`health_episodes` and `heat_events` (to be imported) · `travel` · `reminders` · Oura recovery history.
