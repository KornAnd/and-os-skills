# Security Policy

## Air-Gap Boundary

and-os-skills is a public projection of a private sovereign system. The
hard boundary:

- **Never public:** patient health data, clinical narratives, wearable
  telemetry, financial accounts, local paths, credentials. The health
  engine is config-driven — the patient config file is explicitly
  documented as machine-local and is not part of this repository.
- **Public:** engine code, published reference ranges, methodology,
  SYNTHETIC demo fixtures (marked `SYNTHETIC` in every file).

## Privacy Invariant

If you believe this repository contains real personal data, treat it as
a P0 incident: open a **private** vulnerability report (below) — do not
open a public issue quoting the content.

## Vulnerability Disclosure

1. Use GitHub's private vulnerability reporting
   (`Security → Report a vulnerability`) on this repository.
2. Do not disclose the issue publicly until an acknowledgment is issued.
3. Acknowledgment: within 5 business days. Remediation target: 30 days
   (P0 data-leak claims: 72 h).

## Reporting a Gate Defect

The integrity auditor lives at
`skills/github-ops/references/scripts/staged_integrity_audit.py`. If a
leak class is missing from its pattern set, report it there (the pattern
set is the first line of defense, not the only one).
