# Contributing to and-os-skills

These skills are a public projection of the AnD os kernel. The code is
deterministic, privacy-first, and zero-leak by construction.

## Standards (Clean Code)

- One skill = one directory = one responsibility (the SKILL.md frontmatter
  is the contract).
- 0 silent exceptions: every `except` handles a declared failure mode.
- Nesting depth at most 4; functions small and single-purpose.
- English in code, configs, and skill documentation.
- Skills ship a deterministic probe: `scripts/canary.py` (smoke test,
  <500 ms, stdlib only) or a declared `probe_cmd`.

## PR workflow

1. Fork + branch `feat/<skill>-<topic>`.
2. Update the skill's `SKILL.md` (version bump per SemVer, `reviewed` date).
3. Run the skill's canary (or `probe_cmd`) and the validator:
   `python3 skills/skill-creator/scripts/validate_skill.py skills/<skill>`.
4. **Zero-leak gate (blocking):** run
   `python3 skills/github-ops/references/scripts/staged_integrity_audit.py .`
   from the repo root — it must finish with 0 hard-fail findings.

## The Zero-Leak Rule (non-negotiable)

No repository artifact may contain: personal names of data subjects,
clinical values, diagnoses, dates of medical events, financial
instruments, broker or bank identifiers, local filesystem paths, or
secrets. Personalization of the health skill is configuration
(`patient_config.json`), and that file **never leaves the machine** —
only the SYNTHETIC example template is published.

PRs containing real patient/financial data are closed without review.
