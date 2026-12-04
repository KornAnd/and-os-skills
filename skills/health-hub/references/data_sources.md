# Data Sources — connecting your streams

The engine reads 4 local sources. All formats below are plain text/JSON
you maintain (or that a sync script maintains) — no cloud access, no
APIs, no network calls.

## 1. Lab ground truth (the machine block)

Your diagnostics note must contain a machine-readable marker table. The
engine parses rows between the `машиночитаемый` header and the first
non-table line:

(illustrative values — not real patient data)

```markdown
### 🔑 Ключевые маркеры (машиночитаемый блок — health-orchestrator engine)
| Маркер | Значение |
|:---|:---|
| **Ферритин** | **52.4 мкг/л** |
| **Гемоглобин (HGB)** | **148 г/л** |
| **Креатинин** | **91 мкмоль/л** |
```

- Row grammar: `| **<marker name>** | **<number> <unit>** |` — one
  value per row, the latest fact wins.
- Recognized markers (RU/EN lab nomenclature): ferritin, hemoglobin,
  retic Hb, creatinine, serum iron, B12, folate, glucose, HbA1c, AST,
  ALT, WBC, platelets, TSH, free T4, calcitonin, ESR.
- Decimal separator: `.` or `,` (both accepted).
- A missing/unparseable block ⇒ the config `defaults.clinical` apply
  (and only then).

## 2. Body composition note

Regex-anchored lines (any surrounding text allowed):

(illustrative values — not real patient data)

```
Вес: 82.0 кг
Жир: 19.5%
Висцеральный жир: 8
Вода: 58.3%
Костная масса: 3.25 кг
```

## 3. Wearable weekly snapshots

`telemetry_dir/week_YYYY-WNN.json` (flat or inside `YYYY-MM/`
subdirectories; the lexicographically latest file wins). Schema the
engine uses:

(illustrative values — not real patient data)

```json
{
  "resting_hr": 56,
  "hrv_last_night_avg": 58,
  "acute_load": 940,
  "chronic_load": 720,
  "sleep_days": [
    {"score": 88, "hours": 7.8, "deep_pct": 20.5, "rem_pct": 24.0,
     "awake_min": 12, "stress": 16}
  ],
  "activities": [
    {"date": "2026-06-12", "type": "treadmill_running",
     "avg_cadence": 171.5, "duration_min": 45},
    {"date": "2026-06-10", "type": "indoor_cycling",
     "avg_cadence": null, "duration_min": 110}
  ]
}
```

- Run cadence = mean of `avg_cadence` over activities whose `type`
  contains `run`.
- ACWR = `acute_load / chronic_load` (rounded to 2).
- Any missing field ⇒ the affected matrix says NO DATA.
- Bring your own exporter (e.g. a weekly script from your watch
  companion) — the engine only reads the resulting file.

## 4. Donation schedule note

Free text. A line containing `пауза` (pause) or `отвод` (medical
deferral) switches the status to `PAUSED_FOR_ENDOSCOPY`, which changes
the iron-matrix gate. Otherwise the `defaults.donation` status applies.

## Reference ranges

`templates/health_normal_ranges.example.json` — published lab reference
values by profile (`adult_male`, `child_12yo_male`,
`geriatric_cardiac`). Copy it, extend it with your laboratory's
printed ranges when they differ, and point `paths.ranges` at it.
**Precedence rule: the testing laboratory's printed range is always
primary** — this file only drives the engine's computed badges.
