---
name: health-hub
description: "Use when synthesizing multi-source personal health data (lab panels, body composition, wearable telemetry, donation history) into deterministic cross-domain risk matrices, training gates, and a clinical dashboard note — config-driven and privacy-first: all patient-specific data lives in a local JSON config that never leaves the machine. Not medical advice: never diagnoses, never prescribes."
version: "2.1.0"
lifecycle: ACTIVE
ttl: STATIC
reviewed: 2026-12-04
domain: health
modality: EXECUTABLE_ENGINE
context_tier: WORK
allowed-tools: ["Read", "Write", "Bash", "Grep", "Glob"]
probe_cmd: "test -f templates/patient_config.example.json"
---

# Health Diagnostics Hub (public, config-driven)

Deterministic personal-health synthesis: 4 telemetry streams (lab ground
truth, body composition, wearable telemetry, donation schedule) are
cross-analyzed by 5 clinical matrices into computed statuses, training
gates, and a single dashboard block. Every value is either measured
(`FACT`), physician-attested (`INT`), or absent (`NO DATA`) — the engine
never invents a number.

## Privacy Model (the core invariant)

- **Patient data lives in ONE local file**: `patient_config.json`
  (schema: `references/patient_config_schema.md`). It never leaves the
  machine and is never committed to a repository.
- **The engine code contains no patient data and no personal
  thresholds** — it is identical for every user. Personalization is
  configuration, not code.
- `templates/patient_config.example.json` + `examples/synthetic/` are
  explicitly SYNTHETIC demo data (a fictional 47-year-old "Athlete X"),
  used only by the canary probe.

## Setup (3 steps)

1. `cp templates/patient_config.example.json ~/.and_os/health/patient_config.json`
2. Fill the config: your data paths, your clinical defaults (last
   verified values), your orthopedic/monitoring thresholds (as agreed
   with your physician), your medical calendar.
3. `python3 scripts/canary.py` — must print `🟢 CANARY PASS` before you
   trust the skill.

## M4: Cross-Domain Synthesis (engine)

```bash
# integrity check of the config + every data source
python3 scripts/health_engine.py --config ~/.and_os/health/patient_config.json --check

# synthesis over the four streams (stdout summary)
python3 scripts/health_engine.py --config ~/.and_os/health/patient_config.json --root /path/to/data

# machine-readable payload (JSON on stdout)
python3 scripts/health_engine.py --config ... --json

# upsert the intelligence block into your diagnostics note
python3 scripts/health_engine.py --config ... --write
```

**The 5 matrix archetypes** (thresholds are config-provided; the example
uses published literature values, not clinical prescriptions):

1. **Iron Metabolism ⟷ Aerobic Capacity ⟷ Blood Donation** — ferritin vs
   reticulocyte Hb; subclinical erythrocytic deficit at high volumes;
   14-day anaerobic quarantine after donation.
2. **Orthopedics ⟷ Cadence ⟷ ACWR** — joint-impact protection: step-rate
   floor and acute-to-chronic workload bands (0.8–1.3 literature
   corridor).
3. **Autonomic Tone (HRV/RHR) ⟷ Deep Sleep ⟷ Adaptation** — parasympathetic
   corridor: clears or gates threshold work.
4. **Body Composition ⟷ Hydration ⟷ Renal-Cardiovascular Load** — body
   water band vs creatinine; hemoconcentration risk.
5. **Oncology Surveillance ⟷ Endocrinology** — calcitonin/TSH badges vs
   the reference-range SSoT; Valsalva strain restrictions under
   surveillance.

**Zero-Hype invariants:** a missing value renders `NO DATA` (never a
fallback constant); every badge is computed from the reference-range
file + config thresholds; the laboratory's printed reference range
always takes precedence.

## M1–M3: Clinical Diagnostics Pipeline (declarative)

1. **Resolve the data directory** (your notes, exports, PDFs).
2. **Reference Range Audit:** `references/normal_ranges.md` — published
   reference values; **the testing laboratory's printed range is always
   primary** (range precedence).
3. **Empirical Fact Extraction & Epistemic Tagging** — 6-field format:
   `[TYPE] Marker = Value (Lab Reference Range) [EvidenceGrade] | YYYY-MM-DD | Δ vs Previous | Source`
   with tags `FACT` (measured) · `INT` (physician interpretation — name
   + date) · `HYP` (hypothesis — ALWAYS an explicit C1–C5 grade, never
   a definitive finding).
4. **Derived Biomarkers (DER):** eGFR (CKD-EPI 2021), de Ritis ratio,
   anemia differential (MCV/MCH/RDW/ferritin), cardiovascular reserve.
5. **Physician Recommendation Verification:** ✅ Active & Grounded ·
   🟡 Requires Fresh Telemetry (>3 months) · 🔴 Contradicts Facts ·
   ⚪ Unverifiable.
6. **Objective Risk Scoring:** `Risk = Severity (1–3) × Evidence
   (1.0 FACT / 0.6 INT / 0.3 HYP) × Urgency (1–3)` — ≥3.6 🔴 · 1.8–3.59
   🟡 · <1.8 🟢. Sort strictly by descending Risk Score.

**Output structure:** `references/diagnostics_reference.md` §1 (the
`<patient>_diagnostics.md` template); evidence scale C1–C5 in §2.

## Verification

- `python3 scripts/canary.py` — deterministic smoke probe over the
  bundled SYNTHETIC fixture: 5 matrices, threshold logic, badge
  computation, and the NO DATA discipline. Exit 0 = the engine is
  intact.
- `--check` — config schema + every configured data source reachable.

## Anti-Triggers & Constraints

- **NEVER issue definitive medical diagnoses** — report objective
  deviations and reference breaches only.
- **NEVER prescribe or modify treatment** — frame changes as "questions
  to discuss with the attending physician".
- **NEVER mask empirical uncertainty** — lack of data is `NO DATA`.
- Hypotheses without objective evidence are questions for a physician,
  not findings.

## References

| Load for | File |
|---|---|
| Config schema (every field) | `references/patient_config_schema.md` |
| Connecting lab / composition / wearable data | `references/data_sources.md` |
| Output template + C1–C5 scale | `references/diagnostics_reference.md` |
| Published reference ranges | `references/normal_ranges.md` |
| The 5 matrix archetypes (literature thresholds) | `references/cross_synthesis_matrix.md` |
| Operating index + standing invariants | `references/GUIDELINES.md` |
