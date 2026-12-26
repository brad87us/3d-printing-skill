# Baseline validation

Assessment date: 2026-12-26. Testing was performed locally against the installed 0.3 beta source in an isolated disposable workspace; installed source was not edited. No external publishing, account operations, or production writes were invoked.

| Check | Result |
|---|---|
| Python syntax, JSON/YAML parsing, SVG XML | Pass |
| Relative references | 27 distinct references resolved |
| Ten Python CLI --help calls | Pass |
| CadQuery synthetic fit coupon generation | Pass, BRep assertions completed |
| Single-shell mesh audit of synthetic hole strip and pin | Both PASS_TESTED_CHECKS_ONLY |
| Identical-input synthetic pin mesh regression | PASS_TESTED_CHECKS_ONLY |
| Blank template release preflight | BLOCKED as expected, exit 2 |
| Bambu Studio native slicing / actual print / full regression / CI | Not run |

## Reproduce offline smoke checks

With suitable locally installed dependencies, use a disposable output directory (replace `<temp>` with that path). Review script arguments and avoid real project data:

- Run Python syntax compilation without writing bytecode into the installed skill; parse JSON templates, YAML metadata, and SVG XML.
- Run each Python script with `--help`; all ten support a CLI.
- Run `python scripts/fit_coupon.py <temp>/fixture`.
- Run `python scripts/mesh_audit.py <temp>/fixture/fit_hole_strip.stl --stl-units millimeter --expected-shells 1`.
- Run `python scripts/mesh_audit.py <temp>/fixture/fit_pin.stl --stl-units millimeter --expected-shells 1`.
- Run `python scripts/mesh_regression.py <temp>/fixture/fit_pin.stl <temp>/fixture/fit_pin.stl --baseline-units millimeter --candidate-units millimeter --tolerance-mm 0.001`.
- Run `python scripts/release_preflight.py assets/release-manifest.json`; expect BLOCKED (exit 2) for the blank template.

## Observed dependency environment

NumPy 2.3.5, SciPy 1.17.0, Matplotlib 3.10.8, Pillow 13.0.0, CadQuery 2.7.0, PyYAML 6.0.3. OpenSCAD found on PATH; Bambu Studio command not found on PATH (not an exhaustive discovery). These are observed versions, not a tested compatibility matrix or dependency lockfile. Install trusted packages as permitted by the active environment. Do not assume required native CAD/slicer binaries are available.

The checks are smoke tests on synthetic inputs only. They do not establish print quality, physical strength, actual fit, full release eligibility, or universal Bambu compatibility. Reproduce project-specific acceptance tests and report any missing checks before release.
