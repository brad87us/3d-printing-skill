# Project instructions

## Maintenance rules
- Treat `SKILL.md`, `agents/`, `assets/`, `references/`, and `scripts/` as the installed skill source. Preserve their relative paths and the behavior of the approved baseline unless specifically authorized to change it.
- Before work, confirm the Git baseline and actual installed version independently; do not assume GitHub and installed skill are synchronized.
- Define requirements, acceptance criteria, and affected files; use a short-lived feature/fix branch for substantial changes; document validation and review before merge.
- Keep source, development commit, approved release, and installed version distinct. Do not forge prior history, claim unrun tests, or install/deploy/publish without explicit approval.
- Use generic or synthetic fixtures, never user-specific calibration, inventory, personal project records, financial/customer data, real credentials, or third-party assets without appropriate rights. Verify security and licensing before any upload or public release.
- Preserve original CAD/print files and protected design features; never claim physical fit, release clearance, safety, material ratings or actual slicer execution based only on generated geometry or a smoke test.
- Run appropriate offline syntax, reference, and regression checks; disclose missing runtime/physical tests. Do not invoke real external write operations while testing.
- Keep `README.md`, `AGENTS.md`, `CHANGELOG.md`, `.gitignore`, and `docs/` as repository management documentation, not automatically installed skill payload.
- Return commit/PR identifiers, tests, limitations, and observed install state to central development management. Public visibility, release license, collaboration permissions, automated deployment and production modifications require owner approval.

## Code quality
- Use the repository's pinned development tools and Ruff configuration. Keep names, functions, and comments clear; justify narrowly scoped lint or formatter exceptions.
- Separate formatting-only cleanup from behavioral refactoring and optimization. Preserve validated behavior and run regression tests; compare representative outputs when feasible.
- Review duplication, unnecessary dependencies, processing and API calls. Measure performance when a meaningful improvement is claimed; formatting or passing tests alone is not performance evidence.
- Record unresolved technical debt, exceptions, test evidence and limitations. Escalate changes to required checks, release artifacts or dependencies through their own approval gates.
