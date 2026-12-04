# SYNTHETIC FIXTURE — do not treat as real health data

**SYNTHETIC.** Every value in this directory belongs to a fictional
47-year-old endurance athlete ("Athlete X"). The combinations are
deliberately different from any real patient (age, weight, diagnosis,
marker values, dates) and are used only by `scripts/canary.py` to prove
the engine parses, computes, and renders correctly.

Files:

| File | Role |
|---|---|
| `diagnostics.md` | Diagnostics note with the machine-readable marker table (synthetic labs). |
| `weight.md` | Body-composition note (synthetic InBody-style values). |
| `telemetry/week_2026-W24.json` | Wearable weekly snapshot (synthetic HRV/RHR/sleep/cadence/loads). |
| `donations.md` | Donation schedule note (active donor, synthetic dates). |

To test the engine on YOUR data, create your own files in any
directory and point `paths` in your (private) config at them.
