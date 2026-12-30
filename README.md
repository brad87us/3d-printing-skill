# 3D Printing skill

A private, in-development ChatGPT/Codex skill for functional FDM design, CAD and mesh preparation, fit calibration, slicer workflows, validation, and MakerWorld-ready release preparation.

**Current imported baseline:** installed workflow **0.3 (beta)**. Source was preserved without changes on December 26, 2026. This repository is not a public release or an automatic installer. The development branch contains the 0.4 beta candidate; see [candidate scope and validation](docs/V0.4-DEVELOPMENT.md). The installed version remains 0.3 until separately approved and updated.

## Layout

- `SKILL.md`: skill instructions and decision authority.
- `agents/`: agent integration metadata and references to assets.
- `assets/`: generic templates, checklists, and icon.
- `references/`: engineering, calibration, Bambu Studio, and publication guidance.
- `scripts/`: local validation and engineering prototypes.
- `docs/`: baseline and validation records, separate from the installed skill bundle.
- `tests/`: synthetic offline regression tests (repository-only; do not install in skill payload).

The skill supports ChatGPT/Codex environments that can load skills with their relative files intact. For development, retain the layout above. Installation/update is a separate authorized action using the supported skill workflow; GitHub changes do not automatically update installed copies. Do not include repository-only governance files or private project records in a future distributable skill package without a packaging review.

## Dependencies and limitations

Python dependencies used by the scripts include NumPy, SciPy, Matplotlib, Pillow, and CadQuery. Optional CAD/slicer capabilities depend on a suitable verified runtime (for example OpenSCAD or Bambu Studio). See [validation notes](docs/VALIDATION.md) for the observed environment, smoke checks, and limitations. No universal printer compatibility, strength rating, or physical-print guarantee is implied.

## Development

Read [AGENTS.md](AGENTS.md), the [baseline record](docs/BASELINE.md), and [changelog](CHANGELOG.md). Work on focused branches, use synthetic test data where practical, and request separate authorization before updating an installed skill or publishing any model, package, or repository.

Do not commit personal equipment data, project records, credentials, third-party geometry or restricted MakerWorld artifacts. All data templates here are generic.

## License and publication

Private development repository. No distribution license has been selected. Public release, including any beta package, requires explicit owner authorization, privacy and rights review, selected license, documentation, and tests. Vendor tool and platform references do not grant rights to redistribute their software or assets.

## Consolidated candidate
The proposed v0.4.0-beta.1 changes extend component provenance, scoped configuration review, optional private inventory/preferences and published-profile QA. The native archive comparator is a bounded serialized-delta reporter, not a general semantic equivalence checker or replacement for native slicing. See docs/V0.4-DEVELOPMENT.md and docs/VALIDATION.md for dated scope and limitations. Repository tests/docs are excluded from the skill payload.
