# Diagnostics References (on demand)

> Detail reference for `health-hub`: the full output template and the
> C1–C5 evidence grading scale. All examples below are generic/synthetic.

## 1. Output Structure (`<patient>_diagnostics.md`)
```markdown
# Comprehensive Clinical Diagnostics: <Name>
> **Patient:** ... | **Date:** YYYY-MM-DD | **Active Protocols:** ...

## 0. Empirical Fact Registry (Tagged Raw Telemetry)
- [FACT] Hemoglobin = 152 g/L (130–160) | 2026-09-15 | Δ: +2.0 | Lab Panel
- [INT] "Suspected thyroid nodule" | Endocrinologist, 2026-09-10
- [HYP, medium] Unilateral paresthesia linked to L5-S1 compression | Neurology

## 1. Organ System Status Matrix
| System | Status | Core Empirical Fact | Longitudinal Delta |
|---|---|---|---|
| Cardiovascular | 🟢 Nominal | RHR 54 bpm, ECG normal | Stable |
| Gastrointestinal | 🟡 In Review | Stool antigen pending | Awaiting lab |

## 2. Physician Recommendations & Verification
| Directive | Physician / Date | Evidence Basis | Evidentiary Weight | Verification Status | Notes |
|---|---|---|---|---|---|
| Omeprazole 20 mg/d | Gastro, 2026-09-01 | EGD | FACT | ✅ Active | Adherence verified |

## 3. Derived Metrics (DER) & Functional Reserves
| Metric | Value | Reference Formula | Clinical Interpretation |
|---|---|---|---|
| eGFR | 98 mL/min | CKD-EPI 2021 | Optimal renal function |

## 4. Key Vulnerabilities & Risk Prioritization
| Clinical Factor | Risk Score | Severity × Evidence × Urgency | Status | Evidence Rationale |
|---|---|---|---|---|

## 5. Verification Feedback Loop & Pending Deliverables
| Due Date | Expected Deliverable | Diagnostic Purpose | Audit Action Upon Arrival |
|---|---|---|---|
```

## 2. Evidence Grading Scale (C1–C5 Standard)
- `[C5]` — clinical guideline of official societies (ESC, AHA, ACR),
  systematic review of RCTs, meta-analysis.
- `[C4]` — large blinded RCT or large prospective cohort study
  (UK Biobank, Framingham).
- `[C3]` — mid-size observational/cohort study + plausible biological
  mechanism.
- `[C2]` — limited/conflicting clinical data, in-vitro/animal studies,
  or unverified n-of-1 pattern.
- `[C1]` — expert opinion, wellness/biohacking blog, brand-funded
  marketing literature.
