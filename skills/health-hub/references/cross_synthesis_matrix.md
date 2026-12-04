# The 5 Cross-Synthesis Matrix Archetypes

> Standard: Zero-Tolerance Health Truth. Thresholds below are PUBLISHED
> literature reference values (sports medicine, workload monitoring) —
> the engine itself is threshold-agnostic: every gate is config-provided.
> Set your own thresholds with your physician; never copy a clinical
> number from this document.

## Archetype 1: Iron Metabolism ⟷ Aerobic Capacity ⟷ Blood Donation
- **Markers:** Ferritin (published athletic floor: >50 µg/L for
  high-volume endurance athletes), Reticulocyte Hb (published ref.
  31.6–36.4 pg).
- **Clinical logic:** at high weekly running volume, ferritin can be
  deceptively normal (inflammatory component or a stable store), while
  a low reticulocyte Hb reveals functional iron limitation exactly in
  the young red-cell pool.
- **Action template:** limit glycolytic/high-intensity work; pause
  donation during a deficit; monitor transferrin saturation.

## Archetype 2: Orthopedics (joint impact) ⟷ Cadence ⟷ ACWR
- **Markers:** mean run cadence (step-rate floor from your
  orthopedist, spm), Acute-to-Chronic Workload Ratio (published
  monitoring corridor 0.8–1.3; danger >1.5).
- **Clinical logic:** impact-sensitive joints (hallux valgus, knee OA,
  Achilles tendinopathy…) progress with excessive ground-contact time
  and repetitive impact; a low step rate lengthens each contact.
- **Action template:** wider footwear, prescribed orthotics, and — when
  cadence is under the floor or ACWR is elevated — divert aerobic
  volume to non-impact modalities (cycling, swimming).

## Archetype 3: Autonomic Tone (HRV / RHR) ⟷ Deep Sleep ⟷ Adaptation
- **Markers:** nightly resting HRV (rMSSD), resting HR, deep-sleep
  share (published minimum ~15% for adults).
- **Clinical logic:** multi-day HRV depression with rising RHR signals
  sympathetic overdrive / non-adaptation; a deep-sleep deficit slows
  somatotropic recovery.
- **Action template:** below the HRV floor — cut volume, exclude
  threshold work; below the deep-sleep floor — sleep-hygiene protocol
  (light, screens, timing) and re-test in 7 days.

## Archetype 4: Body Composition ⟷ Hydration ⟷ Renal-Cardiovascular Load
- **Markers:** total body water (published healthy band 55–65%),
  creatinine (lab range), visceral-fat grade.
- **Clinical logic:** dehydration hemoconcentrates plasma — creatinine
  rises relatively, cramp and ectopic-beat risk grows on long efforts.
- **Action template:** published hydration floor (≈2.8–3.0 L/day),
  isotonic electrolyte drink on efforts >60 min.

## Archetype 5: Oncology Surveillance ⟷ Endocrinology ⟷ Strain
- **Markers:** calcitonin (published upper reference <8.4 pg/mL), TSH,
  nodule size/TI-RADS grade, GI surveillance status.
- **Clinical logic:** a thyroid nodule under surveillance requires
  excluding medullary carcinoma (calcitonin); during a GI
  surveillance window, heavy Valsalva strain is contraindicated.
- **Action template:** no maximal lifts / breath-hold straining;
  cardio and cyclical work allowed; follow the imaging schedule.

## Defining your own matrix

A matrix = `{id, title, streams, markers, thresholds, action templates}`
in your `patient_config.json` (`text.matrices.<id>.*`). The five
archetypes above are the built-in computation cores; their wording,
thresholds, and actions are fully config-driven, so the same engine
serves any patient profile without a code change.
