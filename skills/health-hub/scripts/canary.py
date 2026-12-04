#!/usr/bin/env python3
"""
canary.py — deterministic smoke probe for the portable health engine.

Runs the engine over the bundled SYNTHETIC fixture
(examples/synthetic/, a fictional "Athlete X") and asserts the
deterministic expectations: the 5 matrices, threshold logic, badge
computation, and the NO DATA discipline (missing data never renders a
fallback constant). Exit 0 = the engine is intact. Run it on every
fresh clone before trusting the skill:

    python3 scripts/canary.py
"""
import copy
import json
import os
import sys

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def _find_root() -> str:
    """The skill root = the directory holding templates/ (works for the
    public repo layout and for the in-Vault development overlay)."""
    for cand in (os.path.join(_SCRIPT_DIR, ".."),
                 os.path.join(_SCRIPT_DIR, "..", "..")):
        if os.path.isfile(os.path.join(cand, "templates", "patient_config.example.json")):
            return os.path.abspath(cand)
    raise SystemExit("[canary] cannot locate the skill root "
                     "(templates/patient_config.example.json)")


SKILL_ROOT = _find_root()
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)
try:
    import health_engine as core  # noqa: E402  (public layout: scripts/health_engine.py)
except ModuleNotFoundError:
    # Vault development binding: the core SSoT lives in the kernel health
    # library (the same file ships in this directory at export time).
    sys.path.insert(0, os.path.abspath(os.path.join(SKILL_ROOT, "..", "..", "..", "health")))
    import health_engine as core  # noqa: E402

PINNED_NOW = core.datetime(2026, 12, 4, 12, 0, 0)
RANGES_PATH = os.path.join(SKILL_ROOT, "templates", "health_normal_ranges.example.json")
CONFIG_PATH = os.path.join(SKILL_ROOT, "templates", "patient_config.example.json")

failures = []


def check(name, cond):
    if not cond:
        failures.append(name)


def main() -> int:
    cfg = core.load_config(CONFIG_PATH)
    ranges = core.load_ranges(RANGES_PATH)
    data = core.gather(cfg, SKILL_ROOT)
    matrices = core.compute_cross_matrices(
        data["clinical"], data["inbody"], data["wearable"], data["donation"],
        cfg, ranges)
    report = core.generate_markdown_report(
        data["clinical"], data["inbody"], data["wearable"], data["donation"],
        matrices, cfg, ranges, now=PINNED_NOW)

    check("5 matrices present", set(matrices) == {
        "iron_aerobic", "ortho_biomechanics", "autonomic_recovery",
        "composition_hydration", "oncology_surveillance"})
    check("wearable snapshot loaded", data["wearable"] is not None
          and data["wearable"].get("_source_file") == "week_2026-W24.json")
    # Iron: ferritin 38.0 < 50 -> subclinical deficit (yellow), not green.
    check("iron subclinical (ferritin 38 < 50)",
          matrices["iron_aerobic"]["status"].startswith("🟡"))
    # Ortho: cadence (176.8+175.4)/2 = 176.1 >= 170, ACWR 812/740 = 1.1 -> safe.
    check("ortho safe (cadence 176.1 >= 170, ACWR 1.1)",
          matrices["ortho_biomechanics"]["avg_cadence"] == 176.1
          and matrices["ortho_biomechanics"]["acwr"] == 1.1
          and matrices["ortho_biomechanics"]["status"].startswith("🟢"))
    # Autonomic: HRV 62 >= 50 floor, deep 18.2% >= 15% -> balance.
    check("autonomic balance (HRV 62 >= 50, deep 18.2% >= 15%)",
          matrices["autonomic_recovery"]["status"].startswith("🟢"))
    # Composition: water 56.2% inside the 55-65 band -> in range.
    check("hydration in range (water 56.2%)",
          matrices["composition_hydration"]["status"].startswith("🟢"))
    # Oncology: calcitonin 3.1 < 8.4 -> green badge in the thyroid line.
    check("calcitonin green (3.1 < 8.4)",
          "🟢" in matrices["oncology_surveillance"]["thyroid"])
    # Report block markers + computed values rendered, no constants.
    check("report markers present",
          "<!-- HEALTH_ORCHESTRATOR_INTELLIGENCE_START -->" in report
          and "<!-- HEALTH_ORCHESTRATOR_INTELLIGENCE_END -->" in report)
    check("report renders the computed cadence", "**176.1**" in report)
    check("report renders NO DATA nowehere as a constant",
          "HRV **74.0**" not in report and "RHR **44.0**" not in report)

    # NO DATA discipline: strip the live sources + the config defaults;
    # every dependent matrix must say NO DATA, never a fallback constant.
    cfg2 = copy.deepcopy(cfg)
    cfg2["paths"]["diagnostics"] = "examples/nonexistent.md"
    cfg2["paths"]["telemetry_dir"] = "examples/nonexistent"
    cfg2["paths"]["weight"] = "examples/nonexistent.md"
    cfg2["paths"]["donations"] = "examples/nonexistent.md"
    cfg2["defaults"] = {}
    data2 = core.gather(cfg2, SKILL_ROOT)
    m2 = core.compute_cross_matrices(
        data2["clinical"], data2["inbody"], data2["wearable"], data2["donation"],
        cfg2, ranges)
    r2 = core.generate_markdown_report(
        data2["clinical"], data2["inbody"], data2["wearable"], data2["donation"],
        m2, cfg2, ranges, now=PINNED_NOW)
    check("NO DATA: iron without labs", m2["iron_aerobic"]["status"] == "NO DATA")
    check("NO DATA: autonomic without telemetry",
          m2["autonomic_recovery"]["status"] == "NO DATA")
    check("NO DATA: composition without InBody",
          m2["composition_hydration"]["status"] == "NO DATA")
    check("NO DATA renders in the report", "NO DATA" in r2)

    if failures:
        print(f"❌ CANARY FAILED ({len(failures)} expectation(s)):")
        for f in failures:
            print(f"   • {f}")
        return 1
    print(f"🟢 CANARY PASS (core {core.CORE_VERSION}): 5 matrices, threshold "
          "logic, badges, and the NO DATA discipline — all deterministic "
          "expectations met over the SYNTHETIC fixture.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
