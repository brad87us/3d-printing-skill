# Adaptive fit and calibration 
Apply this only when empirical fit profiling is useful.

## Principle
Start with established FDM design practice and current compatible manufacturer presets. No setup test or recurring calibration is required simply to use the skill. When relevant, use optional printer-, setup-, material- and feature-specific physical fit observations to refine the starting design clearance. Never claim universal print accuracy or substitute an empirical fit result for an unknown mounting dimension, safety assessment, or project-specific physical test.

## Three evidence levels
1. General starting guidance: confirmed mating dimensions and requested fit class; select a candidate clearance based on published general/manufacturer guidance, feature type, orientation, material, and consequences of failure. Explicitly label as an untested estimate. A candidate 0.30 mm total diametral gap on a small vertical cylindrical interface is an illustrative starting point, not a guaranteed value, not ±0.30 mm positional tolerance, and not automatically correct for all sliding joints.
2. Matching empirical record: consult the user's saved measurements from physical coupons or earlier prints with similar setup, material, feature and acceptance criteria. If comparable and still credible, use as a better starting point; disclose source/date and remaining uncertainty. Avoid transferring a successful clearance between unlike feature geometries, size scales, printing orientations, materials, or profiles without a justified test.
3. Project-specific verification: when fit is consequential, uncertain, or conditions differ, generate a compact coupon that reproduces the actual interface. Verify real-world success before releasing a physically validated design. This is needed even if empirical records exist when uncertainty materially affects function.

## Optional test menu
- Cylindrical pin / hole ladder (vertical and separately horizontal, as applicable): several specified total diameter differences, explicit per-side relationship for concentric parts; chamfer and wall thickness match intended geometry.
- Rectangular tab / slot and sliding rail ladder: explicit per-side or total clearance, insertion depth, surrounding walls and corner radius.
- Dimensional coupon: known external length and internal openings in different axes, relevant span and orientation, adequate measurement surfaces. Record errors separately (printed size minus CAD nominal); do not infer general X/Y scaling from a single small test.
- Press / snap or moving joint: reproduce actual engagement, load, deflection, material and release; never force a fit or extrapolate a universal interference value.
- Prefer smallest relevant specimen and routine official calibration/configuration. Generate native editable 3MF, source, and concise test instructions. Do not need to print all coupons for every material/color or before every project. Use existing fit coupon as an initial optional example (not a mandatory test). The existing 6.0 mm peg / 6.1–6.5 mm vertical hole ladder is digitally inspected and sliced but no physical observations recorded yet.

## Condition and diagnosis
Keep routine printer calibration (manufacturer-provided bed leveling/flow dynamics etc. as available and configured), material-specific flow calibration, equipment maintenance, and empirical dimensional/fit characterization distinct. Use the user's usual calibration before each print; optional fit profiling is not an alternative to it. Do not alter firmware or permanent settings automatically.
If behavior changes materially, assess plausible causes: filament wetness or condition, spool/formulation change, under/over-extrusion, nozzle wear or blockage, hardware change, plate/first-layer or temperature/airflow, settings changes, measurement error, shrinkage and warping. Follow current manufacturer instructions to resolve cause (e.g. dry compatible material under its documented procedure, clean or service equipment safely, run appropriate official calibration). Reprint a comparable coupon under stable conditions before replacing baseline. Do not compensate for wet filament, worn hardware, or unstable flow in all CAD geometry. A compromised test can be recorded as diagnostic evidence but is not a valid general baseline. After major changes mark affected observations 'review' rather than automatically delete them. No arbitrary expiration; use contextual triggers and recorded date.

## Record scope / lifecycle
Separate from the shared skill; store per user and printer setup in a durable, editable project file when requested/authorized; retrieve saved records in later projects where accessible. Do not hard-code personally identifying printer details, exact inventory, cloud credentials, or personal profiles into public skill. No assumption of automated sync or persistence unless demonstrated.
- Printer identifier (user label, model), nozzle diameter/type and condition, relevant hardware/maintenance generation, plate type, accessory when relevant.
- Material manufacturer, product/formulation, optional color, optional spool/lot label if known, moisture/drying condition, profile ID/version.
- Slicer version, process profile, layer height/line widths, orientation, compensation (XY hole/contour and elephant foot), relevant flow and temperatures; snapshot or reference exact configured 3MF.
- Feature family, nominal dimensions, geometry/scale, axis, target fit, candidate clearances with definition (diametral/per-side/total), actual test measurements (instrument and uncertainty if known), qualitative outcome (free, sliding, snug, binding, cannot insert), force or load only if safe and meaningful, photos/reference, print date and test protocol.
- Measurement repeatability: where important measure at multiple positions/axes, repeat coupon if needed, note sample count and variability. No false precision. Identify sample, measured value vs CAD nominal, no guessed caliper reading.
- Status: untested / provisional (one or limited observations) / characterized (repeatable relevant observations) / review (drift or condition change) / superseded (retain historic record). Characterized does NOT mean good across all parts or certified.
- Preserve earlier observations; record new test IDs, timestamps, linked configuration and reason for supersession. Missing fields are unknown, not default assumptions. Do not interpolate an unsupported result or average unrelated conditions.
- When selecting a record, prefer relevant geometry and matching setup; a different color/lot alone does not automatically mean a whole new test is required; if uncertainty or drift appears, retest. If no useful matching record use starting guidance and determine if a targeted test is worthwhile. Distinguish whether clearance comes from best practice, measured prior fit, or current physical test.
- Avoid double compensation: specify whether measured result includes slicer XY hole/contour and elephant-foot compensation. Choose deliberate CAD and slicer corrections with a test, not additive global corrections.

## Suggested record shape (illustrative only)
A printer setup can have multiple empirical fit entries, each carrying its own exact conditions. Use stable references to printer/profile/inventory records, not blanket values:
```json
{
  "test_id": null,
  "date": null,
  "printer_ref": null,
  "nozzle_mm": null,
  "hardware_condition": null,
  "plate_ref": null,
  "filament_ref": null,
  "spool_lot": null,
  "filament_condition": null,
  "slicer_version": null,
  "process_profile_ref": null,
  "configuration_3mf_ref": null,
  "feature_type": "vertical_cylindrical_pin_hole",
  "nominal_pin_mm": 6.0,
  "orientation": "vertical",
  "clearance_definition": "diametral_total_mm",
  "candidate_clearances_mm": [0.1, 0.2, 0.3, 0.4, 0.5],
  "desired_fit": null,
  "measured_pin_mm": null,
  "observations": [],
  "sample_count": 0,
  "recommended_candidate_mm": null,
  "status": "untested",
  "limitations": [],
  "supersedes": null
}
```
This is not the user's measured profile; do not populate as an empirical record until physical testing is performed. Include explicit profile snapshot and qualitative criteria in production schema.

## Example decision flow
Existing suitable record → use as starting point if matching and stable → assess consequence of fit error → targeted physical confirmation as needed.
No suitable record → start from best practice → optional characterization only if useful → project-specific coupon when significant uncertainty.
Symptoms of changing print behavior → review conditions, troubleshoot, use manufacturer maintenance/calibration → retest under stable conditions → update/supersede record.

## Sources
Prusa FDM design guidance (clearances depend on geometry, orientation, calibration, settings and material): https://help.prusa3d.com/article/modeling-with-3d-printing-in-mind_164135
Prusa extrusion multiplier guidance (material/spool variability; a reference for general principle, not Bambu-specific settings): https://help.prusa3d.com/article/extrusion-multiplier-calibration_2257
Bambu Studio official source strings describe flow-ratio/dynamics calibration and filament condition context: https://github.com/bambulab/BambuStudio/blob/master/bbl/i18n/BambuStudio.pot
Always verify exact model, filament and manufacturer documentation before giving actual calibration/drying/maintenance instructions.

## Avoid redundant controls; keep integration gates
Use already observed controls and comparable coupons when they answer the same question; if a known-loose or known-failed specimen does not need repeating, document the previous artifact/configuration, shared interface, evidence, difference and reason. Reprint only if setup, geometry, condition, uncertainty or risk makes prior evidence insufficient. A component fit/retention or reinforcement coupon is not acceptance of the full assembly. Preserve approved mating surfaces and separately validate intentional fit/contact and integrated ordinary use; do not convert qualitative results into exact force or cycle claims.
