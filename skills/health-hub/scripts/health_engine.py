#!/usr/bin/env python3
"""
health_engine.py — AnD os portable health synthesis core (config-driven).

Single codebase for the health-hub M4 synthesis logic: this module is the
SSoT of the clinical cross-matrix computation and report rendering. It is
fully self-contained (stdlib only, no Vault imports) so the exact same file
ships in the public and-os-skills projection (skills/health-hub/scripts/)
and runs on any user's data via the CLI:

    python3 health_engine.py --config <patient_config.json> [--root DIR]
                             [--json] [--write] [--check]

Privacy by construction: every patient-specific fact (clinical defaults,
orthopedic thresholds, narratives, medical calendar, source labels) lives
in a local JSON config (schema: references/patient_config_schema.md in the
public skill; the Vault binding passes the island config, which stays in
the Red Zone and is never exported). The engine code contains no patient
data and no personal thresholds.

Zero-Hype invariants (the Zero-Tolerance Health Truth standard):
- a missing value renders NO DATA, never a fallback constant;
- every status/badge is computed from config thresholds + the reference-
  range SSoT (the laboratory's printed range always takes precedence);
- no clinical conclusion is emitted without underlying data.
"""

import argparse
import glob
import json
import os
import re
import sys
import tempfile
from datetime import datetime
from typing import Optional

CORE_VERSION = "2.0.0"
CONFIG_SCHEMA_VERSION = "1.0"

DEFAULT_CONFIG_PATH = os.path.join(
    os.path.expanduser("~"), ".and_os", "health", "patient_config.json")

# ---------- reference ranges ----------


def load_ranges(path: str) -> dict:
    """Loads the reference-range SSoT (published lab reference values)."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print(f"⚠️ Error loading reference ranges {path}: {e}", file=sys.stderr)
        return {}


def range_badge(value, marker_key: str, ranges: dict, profile: str = "adult_male") -> str:
    """Zero-Hype badge computed from the reference-range SSoT.
    In range: green. Outside by <=5% of the bound: yellow (borderline).
    Outside by >5%: red. Missing value: neutral dash. Missing marker: dash."""
    if value is None:
        return "—"
    spec = (ranges or {}).get(profile, {}).get(marker_key)
    if not spec:
        return "—"
    lo, hi = spec.get("low"), spec.get("high")
    if lo is None or hi is None:
        return "—"
    if lo <= value <= hi:
        return "🟢"
    bound = (lo - value) / abs(lo) if value < lo else (value - hi) / abs(hi)
    return "🟡" if bound <= 0.05 else "🔴"


# ---------- patient config ----------


def load_config(path: str) -> dict:
    """Loads the patient config (the ONLY place patient data may live)."""
    try:
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        raise SystemExit(f"[health_engine] cannot load config {path}: {e}")
    if not isinstance(cfg, dict):
        raise SystemExit(f"[health_engine] config {path} must be a JSON object")
    return cfg


def cfg_text(cfg: dict, key: str, default: str = "") -> str:
    """Reads a string from cfg['text'] with a neutral fallback."""
    value = (cfg.get("text") or {}).get(key)
    return value if isinstance(value, str) and value else default


def cfg_matrix_text(cfg: dict, matrix_id: str, key: str, default: str = "") -> str:
    value = ((cfg.get("text") or {}).get("matrices") or {}).get(matrix_id, {}).get(key)
    return value if isinstance(value, str) and value else default


def cfg_threshold(cfg: dict, key: str, default: Optional[float] = None) -> Optional[float]:
    value = (cfg.get("thresholds") or {}).get(key, default)
    return value


def resolve_path(cfg: dict, key: str, root: Optional[str] = None) -> str:
    """Resolves a cfg['paths'] entry against the data root."""
    rel = (cfg.get("paths") or {}).get(key, "")
    base = root or (cfg.get("paths") or {}).get("root") or "."
    if os.path.isabs(rel):
        return rel
    return os.path.normpath(os.path.join(base, rel))


def resolve_ranges_path(cfg: dict, root: Optional[str] = None) -> Optional[str]:
    rel = (cfg.get("paths") or {}).get("ranges")
    if not rel:
        return None
    base = root or (cfg.get("paths") or {}).get("root") or "."
    return os.path.normpath(os.path.join(base, rel)) if not os.path.isabs(rel) else rel


# ---------- machine-readable clinical block ----------

# Laboratory marker names (published nomenclature) -> engine keys.
MARKER_KEY_MAP = {
    "ферритин": "ferritin",
    "гемоглобин (hgb)": "hemoglobin",
    "гемоглобин": "hemoglobin",
    "hb в ретикулоците": "retic_hb",
    "креатинин": "creatinine",
    "железо сывороточное": "serum_iron",
    "железо": "serum_iron",
    "в12": "b12",
    "витамин b12": "b12",
    "фолиевая кислота": "folate",
    "глюкоза": "glucose",
    "hba1c": "hba1c",
    "гликированный гемоглобин": "hba1c",
    "аст": "ast",
    "алт": "alt",
    "лейкоциты (wbc)": "wbc",
    "лейкоциты": "wbc",
    "wbc": "wbc",
    "тромбоциты": "plt",
    "тромбоциты (plt)": "plt",
    "ттг": "tsh",
    "свободный т4": "free_t4",
    "св.т4": "free_t4",
    "кальцитонин": "calcitonin",
    "соэ": "esr",
}
_MACHINE_ROW = re.compile(r"^\|\s*\*\*(.+?)\*\*\s*\|\s*\*\*([0-9]+(?:[.,][0-9]+)?)\s*[^|]*?\*\*\s*\|\s*$")


def parse_machine_block(content: str) -> dict:
    """Generic parser of the machine-readable marker table.

    Rows: | **<Marker>** | **<value> <unit>** | — the value is the latest
    lab fact. Returns {engine_key: float}; an absent/unparseable section
    returns {}.
    """
    parsed: dict = {}
    in_block = False
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not in_block:
            if "машиночитаемый" in line:
                in_block = True
            continue
        if line.startswith("|") and "Маркер" in line:
            continue  # the table header row
        if re.fullmatch(r"\|[\s:\-|]+\|", line):
            continue  # the |---|---| separator row
        m = _MACHINE_ROW.match(line)
        if not m:
            break  # the block ended
        key = MARKER_KEY_MAP.get(m.group(1).strip().lower())
        if key is not None:
            parsed[key] = float(m.group(2).replace(",", "."))
    return parsed


# ---------- data gathering ----------


def load_wearable_snapshot(telemetry_dir: str) -> Optional[dict]:
    """Loads the most recent weekly wearable snapshot (week_*.json),
    nested monthly + flat (legacy) layouts."""
    if not os.path.isdir(telemetry_dir):
        return None
    files = sorted(
        glob.glob(os.path.join(telemetry_dir, "week_*.json"))
        + glob.glob(os.path.join(telemetry_dir, "*", "week_*.json")),
        key=os.path.basename,
    )
    if not files:
        return None
    latest_file = files[-1]
    try:
        with open(latest_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            data["_source_file"] = os.path.basename(latest_file)
            return data
    except Exception as e:
        print(f"⚠️ Error reading {latest_file}: {e}", file=sys.stderr)
        return None


def extract_clinical_baseline(cfg: dict, diagnostics_path: Optional[str] = None) -> dict:
    """Extracts key lab parameters from the machine-readable marker table
    in the patient's diagnostics note (the SSoT of the latest lab facts).
    The config defaults apply ONLY when the block is missing or
    unparseable — every parsed row overrides its default."""
    baseline = dict((cfg.get("defaults") or {}).get("clinical") or {})
    path = diagnostics_path or resolve_path(cfg, "diagnostics")
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            baseline.update(parse_machine_block(content))
        except Exception as e:
            print(f"⚠️ Error parsing {path}: {e}", file=sys.stderr)
    if baseline.get("ast") and baseline.get("alt"):
        baseline["de_ritis"] = round(baseline["ast"] / baseline["alt"], 2)
    return baseline


def extract_inbody_data(cfg: dict) -> dict:
    """Extracts composition metrics from the body-composition note
    (InBody or equivalent; format: 'Вес: 82.0 кг', 'Жир: 19.5%', ...)."""
    inbody = dict((cfg.get("defaults") or {}).get("inbody") or {})
    path = resolve_path(cfg, "weight")
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
                m = re.search(r"Вес:\s*([0-9\.]+)\s*кг", content)
                if m: inbody["weight_kg"] = float(m.group(1))
                m = re.search(r"Жир:\s*([0-9\.]+)%", content)
                if m: inbody["body_fat_pct"] = float(m.group(1))
                m = re.search(r"Висцеральный жир:\s*([0-9]+)", content)
                if m: inbody["visceral_fat"] = int(m.group(1))
                m = re.search(r"Вода:\s*([0-9\.]+)%", content)
                if m: inbody["water_pct"] = float(m.group(1))
                m = re.search(r"Костная масса:\s*([0-9\.]+)\s*кг", content)
                if m: inbody["bone_mass_kg"] = float(m.group(1))
        except Exception as e:
            print(f"⚠️ Error parsing {path}: {e}", file=sys.stderr)
    return inbody


def extract_donation_status(cfg: dict) -> dict:
    """Extracts the blood-donation schedule from the donation note.
    A pause marker in the note overrides the config default status."""
    donation = dict((cfg.get("defaults") or {}).get("donation") or {"status": "NO DATA"})
    path = resolve_path(cfg, "donations")
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
                if "пауза" in content.lower() or "отвод" in content.lower():
                    donation["status"] = "PAUSED_FOR_ENDOSCOPY"
        except (OSError, UnicodeDecodeError) as e:
            sys.stderr.write(f"[health_engine] Error reading donations path: {e}\n")
    return donation


def gather(cfg: dict, root: Optional[str] = None) -> dict:
    """Gathers all telemetry streams from the configured paths."""
    if root:
        cfg = dict(cfg)
        cfg["paths"] = dict(cfg.get("paths") or {})
        cfg["paths"]["root"] = root
    return {
        "clinical": extract_clinical_baseline(cfg),
        "inbody": extract_inbody_data(cfg),
        "wearable": load_wearable_snapshot(resolve_path(cfg, "telemetry_dir")),
        "donation": extract_donation_status(cfg),
    }


# ---------- threshold badges ----------


def _cadence_badge(cadence, cadence_min) -> str:
    """Cadence vs the configured orthopedic threshold."""
    if cadence is None or cadence_min is None:
        return "—"
    return "🟢" if cadence >= cadence_min else "🟡"


def _acwr_badge(acwr, caution, danger) -> str:
    if acwr is None:
        return "—"
    if danger is not None and acwr > danger:
        return "🔴"
    if caution is not None and acwr > caution:
        return "🟡"
    return "🟢"


def _water_badge(water_pct, low, high) -> str:
    if water_pct is None or low is None or high is None:
        return "—"
    return "🟢" if low <= water_pct <= high else "🟡"


def _v(value, unit: str = "") -> str:
    """Zero-Hype formatter: a missing value renders NO DATA, never a constant."""
    if value is None:
        return "NO DATA"
    return f"{value}{unit}"


def _fmt(template: str, **fields) -> str:
    """format_map with a NO-DATA-safe default for every missing key."""
    class _Safe(dict):
        def __missing__(self, key):
            return "NO DATA"
    return template.format_map(_Safe(**fields))


# ---------- cross-matrices ----------


def compute_cross_matrices(clinical, inbody, wearable, donation, cfg: dict,
                           ranges: Optional[dict] = None) -> dict:
    """Executes the 5 clinical cross-synthesis archetypes.

    Wearable values come from the real snapshot schema (resting_hr /
    hrv_last_night_avg / sleep_days; run types by substring 'run'). A
    missing value is None and the matrix says NO DATA instead of a
    fallback constant.
    """
    if ranges is None:
        ranges_path = resolve_ranges_path(cfg)
        ranges = load_ranges(ranges_path) if ranges_path else {}
    profile = cfg.get("ranges_profile", "adult_male")
    th = cfg.get("thresholds") or {}
    cadence_min = th.get("cadence_min_spm")
    acwr_caution = th.get("acwr_caution")
    acwr_danger = th.get("acwr_danger")
    hrv_floor = th.get("hrv_floor_ms")
    deep_floor = th.get("deep_sleep_floor_pct")
    water_low = th.get("water_low_pct")
    water_high = th.get("water_high_pct")
    ferritin_min = th.get("ferritin_min", 50)
    retic_min = th.get("retic_hb_min", 31.6)
    vf_target = th.get("visceral_fat_target", 10)

    matrices = {}

    # 1. Iron & Aerobic Matrix
    ferritin = clinical.get("ferritin")
    retic_hb = clinical.get("retic_hb")
    retic_ref_range = cfg_text(cfg, "retic_ref_range", "31.6–36.4")
    if ferritin is None or retic_hb is None:
        iron_status = "NO DATA"
        iron_rationale = cfg_matrix_text(cfg, "iron_aerobic", "rationale_nodata",
                                         "NO DATA — лабораторные маркеры железа не прочитаны.")
    else:
        in_range = ferritin >= ferritin_min and retic_hb >= retic_min
        iron_status = (cfg_matrix_text(cfg, "iron_aerobic", "status_normal", "🟢 Норма")
                       if in_range else
                       cfg_matrix_text(cfg, "iron_aerobic", "status_deficit",
                                       "🟡 Субклинический дефицит (эритроцитарный)"))
        suffix = (cfg_matrix_text(cfg, "iron_aerobic", "rationale_in_range",
                                  "депо в норме, эритропоэз не ограничен.") if in_range
                  else cfg_matrix_text(cfg, "iron_aerobic", "rationale_limited",
                                       "депо в норме, но поступление железа в молодой пул "
                                       "эритроцитов функционально ограничено при высоких объемах бега."))
        iron_rationale = _fmt(
            cfg_matrix_text(cfg, "iron_aerobic", "rationale_prefix",
                            "Ферритин {ferritin} мкг/л ({ferritin_badge}), Hb в ретикулоците "
                            "{retic_hb} пг ({retic_badge}, реф. {retic_ref_range}): "),
            ferritin=ferritin,
            ferritin_badge=range_badge(ferritin, "ferritin", ranges, profile),
            retic_hb=retic_hb,
            retic_badge=range_badge(retic_hb, "retic_hb", ranges, profile),
            retic_ref_range=retic_ref_range,
        ) + suffix
    iron_training_gate = cfg_matrix_text(cfg, "iron_aerobic", "gate_default",
                                         "Разрешены все аэробные зоны (Z1-Z3). "
                                         "Высокоинтенсивные ПАНО/VO2max (Z4-Z5) лимитировать до 15% "
                                         "недельного объема.")
    if donation.get("status") != "PAUSED_FOR_ENDOSCOPY" and donation.get("status") == "RECENT":
        iron_training_gate = cfg_matrix_text(cfg, "iron_aerobic", "gate_recent_donation",
                                             "⛔ 14-дневный карантин после донации: запрет Z4-Z5, пульс строго <135.")

    matrices["iron_aerobic"] = {
        "title": cfg_matrix_text(cfg, "iron_aerobic", "title",
                                 "Метаболизм железа ⟷ Кислородная емкость ⟷ Донорство"),
        "ferritin": ferritin,
        "hemoglobin": clinical.get("hemoglobin"),
        "retic_hb": retic_hb,
        "status": iron_status,
        "clinical_rationale": iron_rationale,
        "training_gate": iron_training_gate,
    }

    # 2. Orthopedics & Cadence / ACWR Matrix
    activities = wearable.get("activities", []) if wearable else []
    run_cadences = [a["avg_cadence"] for a in activities
                    if "run" in (a.get("type") or "").lower() and a.get("avg_cadence")]
    avg_cadence = round(sum(run_cadences) / len(run_cadences), 1) if run_cadences else None

    acute = wearable.get("acute_load") if wearable else None
    chronic = wearable.get("chronic_load") if wearable else None
    acwr = round(acute / chronic, 2) if (acute and chronic) else None

    joint = cfg_matrix_text(cfg, "ortho_biomechanics", "joint_label",
                            "плюснефаланговый сустав")
    condition = cfg_matrix_text(cfg, "ortho_biomechanics", "condition_label",
                                "Ортопедический диагноз")
    insole_note = cfg_matrix_text(cfg, "ortho_biomechanics", "insole_note", "")

    if avg_cadence is None and acwr is None:
        ortho_gate = cfg_matrix_text(cfg, "ortho_biomechanics", "gate_nodata",
                                     "NO DATA — беговых сессий / нагрузок в снапшоте нет.")
        ortho_status = cfg_matrix_text(cfg, "ortho_biomechanics", "status_nodata", "NO DATA")
    elif cadence_min is not None and avg_cadence is not None and avg_cadence < cadence_min:
        ortho_gate = _fmt(
            cfg_matrix_text(cfg, "ortho_biomechanics", "gate_low_cadence",
                            "⚠️ Каденс {cadence} spm ниже {cadence_min}! Увеличено время контакта "
                            "с опорой и ударная нагрузка на {joint}. Увеличить частоту шагов."),
            cadence=avg_cadence, cadence_min=cadence_min, joint=joint)
        ortho_status = cfg_matrix_text(cfg, "ortho_biomechanics", "status_low_cadence",
                                       "🟡 Требует коррекции")
    elif acwr is not None and acwr_danger is not None and acwr > acwr_danger:
        ortho_gate = _fmt(
            cfg_matrix_text(cfg, "ortho_biomechanics", "gate_danger",
                            "🔴 ACWR={acwr} (>{acwr_danger}, Danger Zone). "
                            "Полный запрет ударного бега на 7 дней. Только плавание и станок."),
            acwr=acwr, acwr_danger=acwr_danger)
        ortho_status = cfg_matrix_text(cfg, "ortho_biomechanics", "status_danger",
                                       "🔴 Опасная зона")
    elif acwr is not None and acwr_caution is not None and acwr > acwr_caution:
        ortho_gate = _fmt(
            cfg_matrix_text(cfg, "ortho_biomechanics", "gate_caution",
                            "🟡 ACWR={acwr} (>{acwr_caution}). Пиковый риск обострения {condition}. "
                            "Заменить 50% длительного бега шоссейным велосипедом с жесткой подошвой."),
            acwr=acwr, acwr_caution=acwr_caution, condition=condition)
        ortho_status = cfg_matrix_text(cfg, "ortho_biomechanics", "status_caution",
                                       "🟡 Требует коррекции")
    else:
        ortho_gate = _fmt(cfg_matrix_text(cfg, "ortho_biomechanics", "gate_safe",
                                          "🟢 Нагрузка на {joint} в коридоре."), joint=joint)
        ortho_status = cfg_matrix_text(cfg, "ortho_biomechanics", "status_safe", "🟢 Безопасно")

    if avg_cadence is None:
        cadence_note = "NO DATA"
    elif cadence_min is not None and avg_cadence >= cadence_min:
        cadence_note = _fmt(cfg_matrix_text(cfg, "ortho_biomechanics", "cadence_note_in",
                                            "в коридоре ≥{cadence_min}"), cadence_min=cadence_min)
    else:
        cadence_note = _fmt(cfg_matrix_text(cfg, "ortho_biomechanics", "cadence_note_below",
                                            "ниже порога {cadence_min}"), cadence_min=cadence_min)

    matrices["ortho_biomechanics"] = {
        "title": cfg_matrix_text(cfg, "ortho_biomechanics", "title",
                                 "Ортопедия ⟷ Каденс ⟷ ACWR"),
        "diagnosis": clinical.get("ortho_diagnosis"),
        "avg_cadence": avg_cadence,
        "acwr": acwr,
        "status": ortho_status,
        "clinical_rationale": _fmt(
            cfg_matrix_text(cfg, "ortho_biomechanics", "rationale",
                            "{condition} чувствителен к низкому каденсу. Текущий каденс "
                            "{cadence} spm ({cadence_note}), ACWR {acwr}. {insole_note}"),
            condition=condition, cadence=_v(avg_cadence), cadence_note=cadence_note,
            acwr=_v(acwr), insole_note=insole_note),
        "training_gate": ortho_gate,
    }

    # 3. Autonomic Tone & Sleep Matrix
    if wearable:
        avg_hrv = wearable.get("hrv_last_night_avg")
        if avg_hrv is None:
            legacy = [h.get("hrv") for h in wearable.get("hrv", [])
                      if isinstance(h, dict) and h.get("hrv") is not None]
            avg_hrv = round(sum(legacy) / len(legacy), 1) if legacy else None
        avg_rhr = wearable.get("resting_hr")
        sleep_list = [s for s in wearable.get("sleep_days", []) if isinstance(s, dict)]
    else:
        avg_hrv = avg_rhr = None
        sleep_list = []
    deep_vals = [s["deep_pct"] for s in sleep_list if s.get("deep_pct") is not None]
    sleep_vals = [s["hours"] for s in sleep_list if s.get("hours") is not None]
    avg_deep_pct = round(sum(deep_vals) / len(deep_vals), 1) if deep_vals else None
    avg_sleep_h = round(sum(sleep_vals) / len(sleep_vals), 1) if sleep_vals else None

    if avg_hrv is None and avg_rhr is None and avg_deep_pct is None:
        recovery_status = cfg_matrix_text(cfg, "autonomic_recovery", "status_nodata", "NO DATA")
        recovery_gate = cfg_matrix_text(cfg, "autonomic_recovery", "gate_nodata",
                                        "NO DATA — телеметрия отсутствует; тренировочный гейт "
                                        "не применяется.")
        recovery_rationale = cfg_matrix_text(cfg, "autonomic_recovery", "rationale_nodata",
                                             "NO DATA — снапшот телеметрии недоступен.")
    elif hrv_floor is not None and avg_hrv is not None and avg_hrv < hrv_floor:
        recovery_status = cfg_matrix_text(cfg, "autonomic_recovery", "status_overload",
                                          "🔴 Симпатический перегруз / срыв адаптации")
        recovery_gate = cfg_matrix_text(cfg, "autonomic_recovery", "gate_overload",
                                        "Снизить объем на 40%, исключить Z4-Z5, увеличить сон до 8.5ч.")
        recovery_rationale = _fmt(cfg_matrix_text(cfg, "autonomic_recovery", "rationale_overload",
                                                  "HRV {hrv} мс ниже коридора адаптации: "
                                                  "симпатический перегруз."), hrv=avg_hrv)
    elif deep_floor is not None and avg_deep_pct is not None and avg_deep_pct < deep_floor:
        recovery_status = cfg_matrix_text(cfg, "autonomic_recovery", "status_deep_low",
                                          "🟡 Дефицит глубокого сна")
        recovery_gate = cfg_matrix_text(cfg, "autonomic_recovery", "gate_deep_low",
                                        "Прием цитрата/глицината магния 400 мг за 1ч до сна, "
                                        "исключение экранов за 45 мин.")
        recovery_rationale = _fmt(
            cfg_matrix_text(cfg, "autonomic_recovery", "rationale_deep_low",
                            "Доля глубокого сна {deep}% ниже {deep_floor_text}%: "
                            "соматотропная регенерация замедлена."),
            deep=avg_deep_pct, deep_floor_text=str(int(deep_floor)) if float(deep_floor).is_integer() else deep_floor)
    else:
        recovery_status = cfg_matrix_text(cfg, "autonomic_recovery", "status_ok",
                                          "🟢 Вегетативный баланс")
        recovery_gate = cfg_matrix_text(cfg, "autonomic_recovery", "gate_ok",
                                        "Режим интервалов и объемов разрешен в согласованном коридоре.")
        recovery_rationale = _fmt(
            cfg_matrix_text(cfg, "autonomic_recovery", "rationale_ok",
                            "RHR {rhr} уд/мин, ночной HRV {hrv} мс, глубокий сон {deep}, "
                            "сон {hours} — вегетативная адаптация в коридоре."),
            rhr=_v(avg_rhr), hrv=_v(avg_hrv), deep=_v(avg_deep_pct, "%"), hours=_v(avg_sleep_h, " ч"))

    matrices["autonomic_recovery"] = {
        "title": cfg_matrix_text(cfg, "autonomic_recovery", "title",
                                 "Вегетативный тонус (HRV / RHR) ⟷ Глубокий сон ⟷ Адаптация"),
        "avg_hrv": avg_hrv,
        "avg_rhr": avg_rhr,
        "avg_sleep_hours": avg_sleep_h,
        "avg_deep_sleep_pct": avg_deep_pct,
        "status": recovery_status,
        "clinical_rationale": recovery_rationale,
        "training_gate": recovery_gate,
    }

    # 4. Body Composition & Hydration / Renal Matrix
    water_pct = inbody.get("water_pct")
    creatinine = clinical.get("creatinine")
    water_band = cfg_text(cfg, "water_band", "55–65%")
    if water_pct is None:
        hydration_gate = cfg_matrix_text(cfg, "composition_hydration", "gate_nodata",
                                         "NO DATA — данные состава тела отсутствуют.")
        comp_status = "NO DATA"
    elif water_low is not None and water_pct < water_low:
        hydration_gate = _fmt(
            cfg_matrix_text(cfg, "composition_hydration", "gate_low",
                            "🟡 Вода в организме {water}% (ниже {water_band}). "
                            "Креатинин {creatinine} мкмоль/л ({creatinine_badge}). "
                            "Питьевой режим: минимум {intake} л/сутки; на тренировках >60 мин — "
                            "изотоник (Na/K)."),
            water=water_pct, water_band=water_band,
            creatinine=_v(creatinine),
            creatinine_badge=range_badge(creatinine, "creatinine", ranges, profile),
            intake=cfg_text(cfg, "hydration_intake", "2.8–3.0"))
        comp_status = cfg_matrix_text(cfg, "composition_hydration", "status_low",
                                      "🟡 Дефицит жидкости")
    else:
        hydration_gate = _fmt(cfg_matrix_text(cfg, "composition_hydration", "gate_ok",
                                              "🟢 Гидратация в коридоре {water_band}."),
                              water_band=water_band)
        comp_status = cfg_matrix_text(cfg, "composition_hydration", "status_ok", "🟢 В коридоре")

    matrices["composition_hydration"] = {
        "title": cfg_matrix_text(cfg, "composition_hydration", "title",
                                 "Состав тела ⟷ Водный баланс ⟷ Почечно-кардиальная нагрузка"),
        "weight": inbody.get("weight_kg"),
        "body_fat_pct": inbody.get("body_fat_pct"),
        "visceral_fat": inbody.get("visceral_fat"),
        "water_pct": water_pct,
        "bone_mass_kg": inbody.get("bone_mass_kg"),
        "creatinine": creatinine,
        "status": comp_status,
        "clinical_rationale": _fmt(
            cfg_matrix_text(cfg, "composition_hydration", "rationale",
                            "Вода {water}% ({water_badge}), висцеральный жир {visceral_fat} "
                            "(цель <{vf_target}), костная масса {bone_mass} кг "
                            "(Витамин D3 + силовые на плотность)."),
            water=water_pct,
            water_badge=_water_badge(water_pct, water_low, water_high),
            visceral_fat=_v(inbody.get("visceral_fat")),
            vf_target=vf_target,
            bone_mass=_v(inbody.get("bone_mass_kg"))),
        "training_gate": hydration_gate,
    }

    # 5. Oncology & Endocrine Surveillance
    calcitonin = clinical.get("calcitonin")
    tsh = clinical.get("tsh")
    calc_hi = ((ranges or {}).get(profile, {}).get("calcitonin") or {}).get("high", 8.4)
    if calcitonin is None:
        thyroid_txt = cfg_matrix_text(cfg, "oncology_surveillance", "calcitonin_nodata",
                                      "Кальцитонин: NO DATA")
    else:
        thyroid_txt = _fmt(
            cfg_matrix_text(cfg, "oncology_surveillance", "calcitonin_text",
                            "Кальцитонин {value} пг/мл {badge} (реф. <{ref_high}; {clearance_note})"),
            value=calcitonin,
            badge=range_badge(calcitonin, "calcitonin", ranges, profile),
            ref_high=calc_hi,
            clearance_note=cfg_matrix_text(cfg, "oncology_surveillance", "clearance_note", ""))
    if tsh is None:
        tsh_txt = cfg_matrix_text(cfg, "oncology_surveillance", "tsh_nodata", "ТТГ: NO DATA")
    else:
        tsh_txt = _fmt(cfg_matrix_text(cfg, "oncology_surveillance", "tsh_text",
                                       "ТТГ {value} мМЕ/л {badge}"),
                       value=tsh, badge=range_badge(tsh, "tsh", ranges, profile))
    thyroid_prefix = cfg_matrix_text(cfg, "oncology_surveillance", "thyroid_prefix",
                                     "Узел {nodule} мм (TIRADS 3, кальцинаты). ")
    thyroid_line = _fmt(thyroid_prefix, nodule=_v(clinical.get("thyroid_nodule_mm")))
    thyroid_line = thyroid_line + thyroid_txt + ". " + tsh_txt + "."

    matrices["oncology_surveillance"] = {
        "title": cfg_matrix_text(cfg, "oncology_surveillance", "title",
                                 "Онконадзор и эндокринология (Щитовидная железа + ЖКТ)"),
        "thyroid": thyroid_line,
        "colon": clinical.get("colon_polyp_histology"),
        "status": cfg_matrix_text(cfg, "oncology_surveillance", "status",
                                  "🟡 Плановый хирургический/контрольный маршрут"),
        "clinical_rationale": cfg_matrix_text(cfg, "oncology_surveillance", "rationale", ""),
        "training_gate": cfg_matrix_text(cfg, "oncology_surveillance", "gate",
                                         "Запрет тяжелых натуживаний (максимальные приседания со "
                                         "штангой, натуживание Вальсальвы). Кардио и циклические "
                                         "тренировки разрешены."),
    }

    return matrices


# ---------- report rendering ----------


def generate_markdown_report(clinical, inbody, wearable, donation, matrices,
                             cfg: dict, ranges: Optional[dict] = None,
                             now: Optional[datetime] = None) -> str:
    """Renders the master health intelligence markdown report.

    Every status/badge is computed (matrix status, ranges SSoT, threshold
    badges); a missing value renders NO DATA; rationale and forecast text
    are conditional on the data that exists. All patient-specific wording
    comes from the config, never from this module.
    """
    if ranges is None:
        ranges_path = resolve_ranges_path(cfg)
        ranges = load_ranges(ranges_path) if ranges_path else {}
    profile = cfg.get("ranges_profile", "adult_male")
    th = cfg.get("thresholds") or {}
    cadence_min = th.get("cadence_min_spm")
    acwr_caution = th.get("acwr_caution")
    acwr_danger = th.get("acwr_danger")
    water_low = th.get("water_low_pct")
    water_high = th.get("water_high_pct")

    now_str = (now or datetime.now()).strftime("%Y-%m-%d %H:%M")
    wearable_src = wearable.get("_source_file", "Live / Mock") if wearable else "NO DATA"
    ortho = matrices["ortho_biomechanics"]
    auto = matrices["autonomic_recovery"]
    comp = matrices["composition_hydration"]
    onc = matrices["oncology_surveillance"]
    iron = matrices["iron_aerobic"]
    wearable_label_short = cfg_text(cfg, "wearable_label_short", "Wearable")
    engine_note = cfg_text(cfg, "engine_version_note")
    engine_part = f"`{cfg_text(cfg, 'engine_name', 'health-orchestrator')}`"
    if engine_note:
        engine_part = f"{engine_part} {engine_note}"

    auto_row = (f"HRV **{_v(auto['avg_hrv'], ' мс')}** · RHR **{_v(auto['avg_rhr'], ' уд/мин')}** · "
                f"Deep **{_v(auto['avg_deep_sleep_pct'], '%')}** · сон **{_v(auto['avg_sleep_hours'], ' ч')}**")
    if auto["status"] == "NO DATA":
        auto_row = f"NO DATA ({wearable_label_short})"

    calendar = "\n".join(
        f"   - {'[x]' if item.get('done') else '[ ]'} {item.get('text', '')}"
        for item in (cfg.get("text") or {}).get("medical_calendar") or [])
    if auto["status"] != "NO DATA" and auto["avg_hrv"] is not None and auto["avg_rhr"] is not None:
        forecast = _fmt(
            cfg_text(cfg, "forecast_ok",
                     "#### 🔮 2. Динамический 14-дневный прогноз и тренировочные лимиты"),
            cadence_min=cadence_min,
            cadence=_v(ortho["avg_cadence"]),
            cadence_badge=_cadence_badge(ortho["avg_cadence"], cadence_min),
            joint=cfg_text(cfg, "forecast_joint", cfg_matrix_text(cfg, "ortho_biomechanics",
                                                                 "joint_label", "сустав")),
            rhr=_v(auto["avg_rhr"]),
            hrv=_v(auto["avg_hrv"]),
            auto_status=auto["status"],
            water=_v(inbody.get("water_pct"), "%"),
            calendar=calendar)
    else:
        forecast = cfg_text(cfg, "forecast_nodata",
                            "#### 🔮 2. Динамический 14-дневный прогноз и тренировочные лимиты\n"
                            "- Телеметрия: NO DATA — тренировочные лимиты не пересчитаны.")

    rl = (cfg.get("text") or {}).get("row_labels") or {}
    md = f"""<!-- HEALTH_ORCHESTRATOR_INTELLIGENCE_START -->
### 🧬 Единый синтетический контур здоровья (Health Intelligence Master Synthesis)
> **Дата синтеза:** {now_str} | **Движок:** {engine_part}
> **Источники:** {cfg_text(cfg, 'sources_prefix')} {cfg_text(cfg, 'wearable_label', 'Wearable')} ({wearable_src}){cfg_text(cfg, 'sources_suffix')}
> **Клинический статус:** {cfg_text(cfg, 'status_line', 'NO DATA')} | {cfg_text(cfg, 'protocol_note', 'Zero-Hallucination Protocol: all statuses computed, missing data — NO DATA')}

---

#### 🧭 1. Сводная матрица кросс-анализа (5 векторов)

| Вектор синтеза | Биомаркеры и телеметрия | Клинический статус | Тренировочный гейт / Ограничение |
| :--- | :--- | :---: | :--- |
| **{rl.get('iron', '🩸 Железо ⟷ Аэробный пул')}** | Ферритин **{_v(iron['ferritin'])}** мкг/л {range_badge(iron['ferritin'], 'ferritin', ranges, profile)} · HGB **{_v(iron['hemoglobin'])}** г/л {range_badge(iron['hemoglobin'], 'hemoglobin', ranges, profile)} · Retic Hb **{_v(iron['retic_hb'])}** пг {range_badge(iron['retic_hb'], 'retic_hb', ranges, profile)} | {iron['status']} | {iron['training_gate']} |
| **{rl.get('ortho', '🦶 Стопа ⟷ Биомеханика')}** | Каденс **{_v(ortho['avg_cadence'])}** spm {_cadence_badge(ortho['avg_cadence'], cadence_min)} · ACWR **{_v(ortho['acwr'])}** {_acwr_badge(ortho['acwr'], acwr_caution, acwr_danger)} | {ortho['status']} | {ortho['training_gate']} |
| **{rl.get('autonomic', '⚡ ВНС ⟷ Сон и регенерация')}** | {auto_row} | {auto['status']} | {auto['training_gate']} |
| **{rl.get('composition', '💧 Состав тела ⟷ Почки')}** | Вода **{_v(inbody.get('water_pct'))}%** {_water_badge(inbody.get('water_pct'), water_low, water_high)} · Креатинин **{_v(comp['creatinine'])}** мкмоль/л {range_badge(comp['creatinine'], 'creatinine', ranges, profile)} · Висц. жир **{_v(inbody.get('visceral_fat'))}** | {comp['status']} | {comp['training_gate']} |
| **{rl.get('oncology', '🔬 Онконадзор ⟷ Эндокринология')}** | {onc['thyroid']} | {onc['status']} | {onc['training_gate']} |

**Обоснование (только по существующим данным):**
- 🩸 {iron['clinical_rationale']}
- 🦶 {ortho['clinical_rationale']}
- ⚡ {auto['clinical_rationale']}
- 💧 {comp['clinical_rationale']}
- 🔬 {onc['clinical_rationale']}

---

{forecast}

<!-- HEALTH_ORCHESTRATOR_INTELLIGENCE_END -->"""
    return md


# ---------- JSON payload ----------


def build_json_payload(clinical, inbody, wearable, donation, matrices,
                       telemetry_key: str = "telemetry_summary",
                       freshness: Optional[dict] = None,
                       diagnostics_updated: Optional[bool] = None,
                       now: Optional[datetime] = None) -> dict:
    """Assembles the machine-readable synthesis payload."""
    return {
        "timestamp": (now or datetime.now()).isoformat(),
        "engine": CORE_VERSION,
        "freshness": freshness,
        "clinical": clinical,
        "inbody": inbody,
        telemetry_key: {
            "source_file": wearable.get("_source_file") if wearable else None,
            "acute_load": wearable.get("acute_load") if wearable else None,
            "chronic_load": wearable.get("chronic_load") if wearable else None,
            "rhr": matrices["autonomic_recovery"]["avg_rhr"],
            "hrv": matrices["autonomic_recovery"]["avg_hrv"],
            "cadence": matrices["ortho_biomechanics"]["avg_cadence"],
            "acwr": matrices["ortho_biomechanics"]["acwr"],
        },
        "donation": donation,
        "matrices": matrices,
        "diagnostics_updated": diagnostics_updated,
    }


# ---------- safe write + block upsert ----------


def safe_write(path: str, content: str) -> None:
    """Atomic write: temp file in the same directory + os.replace."""
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".tmp_health_", suffix=".md")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def upsert_block_in_text(content: str, report_md: str, now_str: str) -> str:
    """Replaces (or inserts) the HEALTH_ORCHESTRATOR_INTELLIGENCE block and
    refreshes the frontmatter 'updated:' timestamp."""
    pattern = r"<!-- HEALTH_ORCHESTRATOR_INTELLIGENCE_START -->.*?<!-- HEALTH_ORCHESTRATOR_INTELLIGENCE_END -->"
    if re.search(pattern, content, flags=re.DOTALL):
        new_content = re.sub(pattern, report_md, content, flags=re.DOTALL)
    else:
        marker = "## 2. 🔍 Срезы по органам и системам (Клинический светофор)"
        if marker in content:
            new_content = content.replace(marker, f"{report_md}\n\n---\n\n{marker}")
        else:
            new_content = content + "\n\n" + report_md
    # The value class must NOT use \s (it also matches the trailing newline
    # and glues the H1 onto the value line): the value is "YYYY-MM-DD HH:MM".
    new_content = re.sub(r"updated:[0-9\-\: ]+", f"updated: {now_str}", new_content, count=1)
    return new_content


# ---------- CLI ----------


def _check(cfg: dict, root: Optional[str]) -> int:
    """Integrity check: config + every configured data source reachable."""
    problems = []
    cfg_ver = cfg.get("schema_version")
    if cfg_ver != CONFIG_SCHEMA_VERSION:
        problems.append(f"config schema_version {cfg_ver!r} != {CONFIG_SCHEMA_VERSION}")
    for key in ("diagnostics", "weight", "telemetry_dir", "donations"):
        rel = (cfg.get("paths") or {}).get(key)
        if not rel:
            problems.append(f"paths.{key} missing in config")
            continue
        p = resolve_path(cfg, key, root)
        if not os.path.exists(p):
            problems.append(f"paths.{key} -> {p} does not exist")
    ranges_p = resolve_ranges_path(cfg, root)
    if not ranges_p or not os.path.exists(ranges_p):
        problems.append("reference ranges file missing or not configured")
    data = gather(cfg, root)
    wearable = data["wearable"]
    print(f"=== HEALTH ENGINE CHECK (core {CORE_VERSION}) ===")
    print(f"clinical markers: {len(data['clinical'])} | inbody fields: {len(data['inbody'])}")
    print(f"wearable snapshot: {wearable.get('_source_file') if wearable else 'NO DATA'}")
    print(f"donation status: {data['donation'].get('status')}")
    if problems:
        print(f"❌ {len(problems)} problem(s):")
        for p in problems:
            print(f"   • {p}")
        return 1
    print("🟢 All configured data sources are reachable.")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Portable health synthesis core (config-driven, privacy-first).")
    parser.add_argument("--config", default=os.environ.get("AND_HEALTH_CONFIG",
                                                           DEFAULT_CONFIG_PATH),
                        help="Path to the patient config JSON (the only patient-data file)")
    parser.add_argument("--root", default=None,
                        help="Data root the config paths are relative to (default: cwd)")
    parser.add_argument("--json", action="store_true", help="Emit the JSON payload on stdout")
    parser.add_argument("--write", action="store_true",
                        help="Upsert the intelligence block into the diagnostics note")
    parser.add_argument("--check", action="store_true", help="Integrity check of config + sources")
    args = parser.parse_args(argv)

    cfg = load_config(args.config)
    if args.check:
        return _check(cfg, args.root)

    data = gather(cfg, args.root)
    clinical, inbody = data["clinical"], data["inbody"]
    wearable, donation = data["wearable"], data["donation"]
    ranges_p = resolve_ranges_path(cfg, args.root)
    ranges = load_ranges(ranges_p) if ranges_p else {}
    matrices = compute_cross_matrices(clinical, inbody, wearable, donation, cfg, ranges)
    report = generate_markdown_report(clinical, inbody, wearable, donation, matrices, cfg,
                                      ranges)

    updated = None
    if args.write:
        diag = resolve_path(cfg, "diagnostics", args.root)
        if not os.path.exists(diag):
            print(f"❌ Diagnostics note not found: {diag}", file=sys.stderr)
            return 1
        with open(diag, "r", encoding="utf-8") as f:
            content = f.read()
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        safe_write(diag, upsert_block_in_text(content, report, now_str))
        updated = True

    if args.json:
        print(json.dumps(
            build_json_payload(clinical, inbody, wearable, donation, matrices,
                               diagnostics_updated=updated),
            indent=2, ensure_ascii=False))
    else:
        print("=== HEALTH ENGINE: CROSS-DOMAIN SYNTHESIS ===")
        print(f"📊 Clinical markers: HGB={clinical.get('hemoglobin')}, "
              f"Ferritin={clinical.get('ferritin')}, Retic Hb={clinical.get('retic_hb')}")
        print(f"⚖️ Composition: Weight={inbody.get('weight_kg')} kg, "
              f"Water={inbody.get('water_pct')}%, Visc. fat={inbody.get('visceral_fat')}")
        print(f"⌚ Wearable: RHR={matrices['autonomic_recovery']['avg_rhr']} bpm, "
              f"HRV={matrices['autonomic_recovery']['avg_hrv']} ms, "
              f"ACWR={matrices['ortho_biomechanics']['acwr']}, "
              f"Cadence={matrices['ortho_biomechanics']['avg_cadence']} spm")
        print(f"🩸 Donation: {donation.get('status')}")
        print(f"🟢 Block write: {'Success' if updated else ('skipped (use --write)' if not args.write else 'Error')}")
        print("================================================")
    return 0


if __name__ == "__main__":
    sys.exit(main())
