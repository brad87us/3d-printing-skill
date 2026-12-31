# Inspect and test before installing

Installing the skill is optional. The versioned ZIP is a set of workflow instructions, reference documents, templates, Python helpers and a license, not a standalone CAD application. Read SKILL.md and optional scripts in an archive viewer or extracted disposable folder. Use the release notes and published checksum to compare the exact download; a matching hash verifies bytes, not trustworthiness. Do not execute unfamiliar files just to inspect them.

## Data access and side effects

The skill directs ChatGPT to work with project inputs and, when authorized, available tools. Inputs may include measurements, photos, CAD, inventory, slicer files and publication records. ChatGPT and any separately selected connected service handle data under their own settings and policies; local helper behavior does not imply all processing stays on your device. Keep personal records out of shared repositories and review outputs before sharing them.

The optional version check requests a public JSON index; it does not intentionally include project contents, and ordinary network metadata may be visible to the host. It can be disabled. The comparison script itself reads a local JSON file. No bundled script directly downloads updates, contacts a printer, publishes to MakerWorld or performs network requests; this is a source-inspection observation, not a security audit. Native slicer/CAD and optional plugins are separate capabilities with their own dependencies and permissions.

## Optional helper scripts

| Script | Main input / output | Dependency beyond Python standard library |
| --- | --- | --- |
| discover_bambu.py | Searches candidate installation paths; reports paths, does not execute them | None |
| resolve_presets.py | Reads named local vendor profiles; writes resolved JSON to specified folder | None |
| bambu_slice_qa.py | Reads two 3MFs, result JSON and optional expectations/log; prints scoped evidence | None |
| native_3mf_compare.py | Reads two 3MF archives; prints serialized deltas | None |
| mesh_audit.py | Reads STL/3MF; reports mesh geometry/topology | NumPy |
| mesh_regression.py | Compares selected mesh geometry; prints differences | NumPy, SciPy |
| preview_mesh.py | Reads geometry; writes static image to specified path | NumPy, Matplotlib |
| fit_coupon.py | Generates prototype geometry and manifest in specified folder | CadQuery |
| verify_coupon.py | Reads exported coupon 3MF; reports section geometry | NumPy |
| public_3mf_privacy.py | Reads 3MF; reports possible privacy issues; explicit optional metadata-only copy | None |
| release_preflight.py | Reads manifest, files and images; reports attestation/check results | Pillow |
| maintenance_preflight.py | Reads listing-only manifest; reports attestation/check results | None |
| check_skill_update.py | Reads local release index; prints comparison result | None |

See [dependency licensing](DEPENDENCIES.md) for the direct dependency inventory. Use disposable output folders. The local scripts may report or contain paths and file-derived data; inspect reports and exported files before sharing. Untrusted archives, images, profiles and dependency packages may be malicious or malformed. The mesh reader rejects invalid or duplicate object references and bounds recursive expansion; the privacy helper redacts unfamiliar field names. Some archive readers have explicit limits; coverage is not uniform and there is no sandbox or security certification. Use trusted inputs, isolate experiments, and do not grant unnecessary access. A privacy scan is not proof of anonymization.

## Reproduce offline tests

From the repository source checkout (tests are not included in the installed ZIP), use Python 3.12 and an isolated environment. Review the dependency list before installing. The following optional dependencies are the versions observed in the current development environment, not a complete lockfile or a compatibility promise.

```sh
python -m venv .venv
# Activate the environment using the method for your OS.
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

Installing dependencies contacts the configured Python package index. This is not required to use the workflow instructions. Tests use synthetic local files and do not initiate printing, publishing or installation. See [validation history](VALIDATION.md) for earlier test scope. No physical or native slicer guarantees follow from passing tests.
