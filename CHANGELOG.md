# and-os-skills — Storefront Changelog

> Newest first. Every skill carries its own SemVer in `SKILL.md`
> frontmatter (that is the per-skill SSoT); this file tracks the
> storefront waves.

## v1.1.0 — 2026-12-04

- **Added `health-hub` 2.1.0** — config-driven, privacy-first personal
  health synthesis (5 cross-matrix archetypes, NO DATA discipline,
  SYNTHETIC demo fixture + `scripts/canary.py` probe). Patient data lives
  in a machine-local `patient_config.json` that is never published.
- Resynced all published skills to their current versions
  (dev-flow 2.1.0, memory 2.1.1, system-architect 1.3.1, task-graph 2.0.0)
  and shipped the missing `benchmark.json` / `canary.py` files.
- Removed `system-audit/audits.md` — an internal audit ledger that must
  not be public (export-exclusion fix: `audits.md` is now ignored).
- Storefront DoD completed: `CONTRIBUTING.md`, `SECURITY.md`,
  `CHANGELOG.md`, `.gitignore` added; LICENSE author normalized to
  "System Architect" (identity neutralization per the Zero-Leak protocol).

## v1.0.0 — 2026-11-15

- Initial public release: 12 standalone skills (system-architect,
  task-graph, dev-flow, system-audit, memory, file-lifecycle,
  temporal-consistency-guard, skill-creator, skill-router,
  context-compressor, github-ops, obsidian-bases) + README/LICENSE/ARTICLE.
