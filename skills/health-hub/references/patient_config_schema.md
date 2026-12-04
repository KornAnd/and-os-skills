# Patient Config Schema (`patient_config.json`)

The patient config is the **only file that contains patient data**. The
engine code is data-free; everything below is where personalization
lives. Keep this file local (e.g. `~/.and_os/health/patient_config.json`),
never commit it.

**`schema_version`:** `"1.0"` (checked by `--check`).

## Top-level layout

| Key | Type | Required | Meaning |
|---|---|---|---|
| `schema_version` | string | yes | Must be `"1.0"`. |
| `patient` | object | no | `{id, label}` — cosmetic identifiers only (never rendered as health data). |
| `ranges_profile` | string | no | Profile key inside the reference-range file (default `"adult_male"`). |
| `paths` | object | yes | Where the engine reads (and `--write` writes). |
| `defaults` | object | yes | Last-verified values, applied ONLY when the live note lacks the value. |
| `thresholds` | object | yes | Numeric gates — set with your physician, not by this skill. |
| `text` | object | yes | Every patient-specific string the report renders. |

## `paths`

All relative paths resolve against `paths.root` (or the CLI `--root`).

| Key | Meaning |
|---|---|
| `root` | Data root (absolute or `""` to use `--root`/cwd). |
| `diagnostics` | Your diagnostics note with the machine-readable marker table (§ Machine block, `references/data_sources.md`). Also the `--write` target. |
| `weight` | Body-composition note (`Вес:` / `Жир:` / `Висцеральный жир:` / `Вода:` / `Костная масса:` lines). |
| `telemetry_dir` | Directory of weekly wearable snapshots `week_*.json` (flat or `YYYY-MM/` nested). |
| `donations` | Donation-schedule note (a pause marker overrides the default status). |
| `ranges` | Reference-range JSON (published values; see `templates/health_normal_ranges.example.json`). |

## `defaults`

- `defaults.clinical` — marker → last-verified number (`ferritin`,
  `hemoglobin`, `retic_hb`, `creatinine`, `calcitonin`, `tsh`,
  `thyroid_nodule_mm`, plus free-text fields `colon_*`,
  `ortho_diagnosis`, `ent_finding` for the surveillance narrative).
  Every row parsed from the machine block **overrides** its default.
- `defaults.inbody` — `weight_kg`, `bmi`, `body_fat_pct`,
  `visceral_fat`, `water_pct`, `bone_mass_kg`, `skeletal_muscle_kg`.
- `defaults.donation` — `status` (`PAUSE` / `ACTIVE` / `RECENT`),
  `last_donation_date`, `next_eligible_date`, `policy`.

## `thresholds`

| Key | Example (literature) | Used by |
|---|---|---|
| `cadence_min_spm` | 170 | Matrix 2 (joint-impact floor) + cadence badges |
| `acwr_caution` / `acwr_danger` | 1.3 / 1.5 | Matrix 2 workload bands |
| `hrv_floor_ms` | 50 | Matrix 3 (sympathetic-overload trigger) |
| `deep_sleep_floor_pct` | 15.0 | Matrix 3 (deep-sleep deficit) |
| `water_low_pct` / `water_high_pct` | 55.0 / 65.0 | Matrix 4 (hydration band) |
| `ferritin_min` | 50 | Matrix 1 (athletic iron floor) |
| `retic_hb_min` | 31.6 | Matrix 1 (erythropoiesis floor) |
| `visceral_fat_target` | 10 | Matrix 4 narrative |

A missing threshold disables the corresponding gate (the matrix
degrades to NO DATA / neutral, never to a hardcoded clinical claim).

## `text`

All report wording. Placeholders use `{name}` substitution; a missing
placeholder renders `NO DATA`.

| Key | Meaning |
|---|---|
| `engine_name`, `engine_version_note` | Rendered as `**Движок:** `name`` note`` in the block header. |
| `status_line` | The one-line clinical status line (yours to maintain). |
| `protocol_note` | The zero-hallucination note after the status line. |
| `sources_prefix`, `wearable_label`, `wearable_label_short`, `sources_suffix` | The `**Источники:**` line: `{prefix} {label} ({snapshot}){suffix}`. |
| `row_labels` | `{iron, ortho, autonomic, composition, oncology}` — the five table-row labels. |
| `retic_ref_range`, `water_band`, `hydration_intake`, `forecast_joint` | Short repeated facts (ref range string, hydration band string, intake string, genitive joint name for the forecast). |
| `matrices.<id>.<field>` | Per-matrix: `title`, `status_*` variants, `rationale*` templates, `gate*` templates, `insole_note`/`joint_label`/`condition_label`, `clearance_note`, `thyroid_prefix`, `calcitonin_text`, `tsh_text`, `calcitonin_nodata`, `tsh_nodata`. |
| `forecast_ok` | The 14-day forecast template (telemetry branch) with `{cadence_min} {cadence} {cadence_badge} {joint} {rhr} {hrv} {auto_status} {water} {calendar}`. |
| `forecast_nodata` | The static fallback when telemetry is absent. |
| `medical_calendar` | `[{"done": bool, "text": str}]` — rendered as `   - [x] …` / `   - [ ] …` lines. |

**Rule:** a string in `text` must be a fact or a physician-agreed
instruction, not a diagnosis. The engine renders it verbatim.
