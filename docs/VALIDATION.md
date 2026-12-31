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

## beta.4 trust/readability draft — 2026-12-30 (local review only)

Verified all 54 base files by byte size and Git blob SHA against main
80172893bd8d2c4e45eef74ad7a55a41340933c3. Existing 66 tests passed on the base
and the draft. Seven new synthetic preset-resolution tests passed on both
the original and revised resolver (inheritance, missing/cyclic/invalid names,
name mismatch, ordered multi-filament output and no profile writes on failed
resolution). Draft suite: 73/73. Twelve of thirteen helpers have identical
abstract syntax trees and preserved comment tokens; the resolver was intentionally
rewritten for clarity and covered by the new tests. All thirteen CLI help calls
completed. Synthetic CadQuery coupon generation, both single-shell STL audits
and identical-pin mesh regression passed their scoped checks. This is not new
native slicing, actual physical printing, dependency clean-install, or security
validation. The readability pass does not remove all dense expressions; further
manual code review, targeted tests and source/license review are outstanding.
The installed skill and release index remain beta.3. The source at this stage is
a development review, not a beta.4 installation package.

## beta.4 phase 2 candidate — 2026-12-30

Expanded the synthetic suite to 98 cases; 89 passed before the security/QA
changes, four new behavioral defects reproduced on the phase 1 version
(duplicate object IDs, negative triangle indices before preview, XML
relationship DTD acceptance, arbitrary private field labels echoed).
All added tests pass on the phase 2 candidate, including instance/geometry
budget handling, invalid numerical expectations and refusal of unsupported
UTF-16 XML in the affected prototype readers. Discovery was rewritten into
named read-only stages and tested with a synthetic executable that must not
be invoked. Formatting-only edits were checked for AST equivalence as applied.
This is targeted testing, not comprehensive security validation. Current
runtime dependencies are installed; pip check reported no broken requirements.
Clean isolated dependency installation and CI were not run. No native slicing,
physical test or external installation performed. Public case study drafts
are held privately pending listing/photo review. Source links were checked
for retrieval with limitations recorded, not every claim or copyright cleared.

## beta.5 quality and performance development — 2026-12-31

The quality initiative was split into independently reviewed phases:
formatting (PR #9), maintainability (PR #10), bounded performance (PR #11)
and quality-gate enforcement (PR #12). The final development baseline at
`e2beff81136a3393d662e613b8a964272040a4e5` passed all four hosted checks:
Python lint, regression tests and coverage, and both CodeQL analyses.
The hosted regression suite passed 132 tests; measured in-process line
coverage was 62%. Coverage does not include execution in child processes.
CodeQL checks passed; this is not a comprehensive security audit or
evidence that no existing alerts remain.

- Formatting: 331 initial diagnostics cleared; 21 Python files formatted.
  Normalized AST comparison and representative CLI outputs were preserved.
- Maintainability: 105 paired regression cases and eight CLI checks matched
  observed baseline outputs; 25 new tests expanded the suite to 123.
- Performance: bounded batches of at most 4,096 segment pairs, using float64
  and a scalar fallback. Across 121 paired cases, 11,520 scalar distances
  and 13 CLI help checks, observed outputs matched. Across 16 synthetic
  workloads, measured direct-kernel median speedups ranged from 6.17x to
  10.45x on the selected nontrivial workloads; selected synthetic CLI
  median times were 21–35% lower. Peak RSS in the measured workload was
  131.8 MiB before and 131.9 MiB after. These are local synthetic results,
  not guarantees for other geometry, hardware or slicer workloads.
- Enforcement: pinned Ruff lint and format checks are blocking. Local
  negative fixtures demonstrated that unused imports and formatting-only
  violations now fail; no intentionally failing hosted PR was run.

No new native Bambu Studio slicing, physical fit, printer tests,
cross-printer validation or independent security review were performed
for these phases. No new runtime dependency was introduced. Historical
physical case studies are distinct from this software regression evidence.
