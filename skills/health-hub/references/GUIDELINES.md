# Health Diagnostics Hub Reference Guide

Operational index: which reference to load for which mode (links, not copies).

## Mode → Reference Map

| Task | Load |
|---|---|
| M1 full diagnostics / M2 lab panel / M3 protocol audit — output structure | `diagnostics_reference.md` §1 (template) |
| Any evidence grading (C1–C5) | `diagnostics_reference.md` §2 |
| Reference ranges (published values) | `normal_ranges.md` (the lab's printed range is always primary) |
| M4 cross-domain synthesis archetypes (literature thresholds) | `cross_synthesis_matrix.md` |
| Config schema (every field of `patient_config.json`) | `patient_config_schema.md` |
| Connecting lab / composition / wearable / donation data | `data_sources.md` |
| Running the engine (check / synthesize / JSON / write) | `SKILL.md` § M4 + `scripts/canary.py` |

## Standing Invariants (summary)

- Range precedence: the testing laboratory's printed reference range overrides any table in this skill.
- Epistemic tagging is mandatory: `FACT` / `INT` / `HYP` (C1–C5); `HYP` is never presented as a finding.
- Risk flags come from the Risk Score formula, never manual.
- M4 runs over fresh data only; a missing value renders `NO DATA` (never a fallback constant); zero clinical conclusions below C3.
- Privacy: the patient config is the only patient-data file; it never leaves the machine.
