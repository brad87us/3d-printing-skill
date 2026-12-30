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

## Consolidation validation — 2026-12-30
Verified all 43 baseline Git blobs against candidate c393ca25cfa5396b5b35752d6bd3ee4c5f217d21 before local changes. Baseline 18/18 existing tests passed. Consolidated 51/51 unittest cases passed (18 maintenance, 20 archive delta, 7 scoped slice-result, 6 publication preflight); fixtures only. Exact synthetic protected-region comparison accepted a non-interface extension and rejected a changed mating feature (exit 0/2 respectively). CadQuery coupon generation, pin/strip mesh audits and identical mesh regression passed tested checks; both blank preflights blocked (exit 2). Syntax/JSON/YAML/SVG, relative refs and CLI help checked; local payload frontmatter/path/hash verification is not formal installed-skill validation.
Two independent offline forward workflow trials (maintenance with inaccessible production archive and unprinted alternate printer; generated mesh with uncertain hardware, prior coupon, scoped support) correctly kept actions private and requested actual evidence. The design trial inferred a printer from examples; explicit instruction now forbids this and recommends one integrated copy before multiplying. The latter wording correction was not independently forward-trialed again. No actual Bambu runtime discovered; no native slice, support path, printer envelope test, photo authentication, physical print, live listing, external plugin or deployment executed. Strict comparator does not compose transforms/resolve inheritance, infer effective settings, or whitelist unknown changes; review all deltas in native tooling. The suite tests serialized evidence/gates, not complete real-world performance. Official installed-skill validation deferred until separately authorized update.

## Update-awareness candidate validation — 2026-12-30

Verified 48/48 private main source blobs against tree 5ae3e9ae4b0164f75b1d8835a1ab92ec83a713e6 and current installed beta.1 payload (37/37 exact bytes). All original 51 tests plus 14 update-awareness tests passed, 65/65 total; skill structure validator passed. Cases include numeric ordering, stable/beta selection and opt-out, no downgrade, dismissal, malformed/injected/oversized JSON, fixed download URLs and CLI missing-file/disabled/local-fixture paths. The helper has no networking or write path. The seven-day cadence, user-facing notice and retrieval are agent guidance, not a deterministic background scheduler. Public endpoint not live or tested; no external-account install or real printer tests performed for this change.

## Single-repository beta.3 candidate — 2026-12-30

52/52 local base source paths matched the verified original main tree 671272386ff9146513b930a4b88db92b5bef091b by Git blob SHA and size. Existing owner installation matched all 39 beta.2 release members. 66/66 offline tests passed, including exact canonical repository URL and beta.2 upgrade comparison. Python AST/JSON/YAML/frontmatter checks passed; old icon and metadata references omitted from new source. No public endpoint, installer update, native slicer or physical test performed. Historical icon rights remain unresolved; prior releases and history must not be exposed pending disposition.
