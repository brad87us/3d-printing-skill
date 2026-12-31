# Changelog

## v0.4.0-beta.5 — public prerelease (2026-12-31)

- Improve readability and maintainability of Python helpers, with scoped lint
  exceptions and named internal steps. Preserve existing workflows and CLI
  contracts; no new user-facing features or runtime dependencies.
- Bound and batch mesh-regression distance evaluation, retaining double
  precision and the scalar fallback. Synthetic comparisons preserved observed
  outputs; performance improvements are workload-specific.
- Expand the automated regression suite from 98 to 132 tests. Enforce
  repository lint and formatting alongside regression checks and coverage
  reporting; retain CodeQL analysis.
- Add documented real-world case studies to the repository, separate from the
  installable skill package. See [examples](docs/examples/README.md).
- See [validation](docs/VALIDATION.md) for tested scope and limitations.
  Published and verified the immutable [beta.5 prerelease](https://github.com/brad87us/3d-printing-skill/releases/tag/v0.4.0-beta.5)
  and exact installation ZIP. All 132 regression tests passed on the merged
  release source in GitHub Actions; lint, formatting and both CodeQL analyses
  passed. No new native slicer validation or physical printing tests.

## v0.4.0-beta.4 — public prerelease (2026-12-30)

- Improve public source attribution and inspection guidance; document AI-assisted development, data boundaries, optional dependencies and responsible reporting.
- Refactor dense helper code, including named discovery and preset-resolution steps; preserve normal CLI contracts.
- Reject invalid or ambiguous 3MF geometry and XML earlier, bound repeated-component expansion, validate numeric expectations, and redact arbitrary private metadata field names in reports.
- Add synthetic mesh, protected-region, preview, candidate-discovery and privacy regression coverage. Keep publisher and printer actions outside the test suite.
- Record dependency license metadata, source retrieval gaps and limitations. The release index is synchronized separately from the immutable release asset.
- Published the verified 39-file package as an immutable prerelease; 98/98 local automated regression tests passed during candidate review. No new native slicer or physical tests, clean dependency installation, CI or independent security/provenance audit were performed.

## v0.4.0-beta.3 — public prerelease (2026-12-30)

- Consolidate intended public distribution and development to the original repository; redirect advisory version index and links.
- Provide public onboarding, MIT license and contribution guidance; omit the unverified legacy icon from new packages.
- Historical beta.1 and beta.2 artifacts retained; the repository subsequently became public. The advisory release index was separately activated after the beta.3 release. Prior tags and released bytes were preserved.

## v0.4.0-beta.2 — private prerelease (2026-12-30)

- Add optional, privacy-preserving version awareness, explicit beta/stable selection, and a strict offline release-index comparator. No automatic downloads, installations, telemetry or background schedule.
- Introduce a release-index publication procedure, public onboarding and regression coverage.

## v0.4.0-beta.1 — private prerelease (2026-12-30)

Private prerelease and owner installation verified. No public release.
- Added typed source provenance, component acceptance and optional private version-control references.
- Added scoped per-instance serialized support/bed observations and conservative native 3MF archive comparison.
- Added functional subset/plate grouping guidance, profile version/review attribution and filter-aware QA.
- Added generic hardware inventory and tool/budget/refusal preferences, and complete listing replacement guidance.
- Retained strict per-profile physical/photo gates and existing maintenance checks; added synthetic regression cases.

## Earlier v0.4 candidate (historical)

0.4 beta candidate (development only, not released or installed):

- Added published-model intake, evidence-tiered community feedback, production archive status per profile, and proportional revision routing.
- Added generic publishing profile and portfolio registry, maintenance audit, listing-only manifest and offline preflight; retained original technical release schema and gates.
- Strengthened legacy gallery/permission, rendered description spacing, review-to-live QA, BOM monetization and monitoring guidance.
- Added synthetic maintenance regression tests and documented offline validation and outstanding real-project work in `docs/V0.4-DEVELOPMENT.md`.

## 0.3 (beta) — imported baseline (2026-12-26)

- Imported the exact installed 0.3 beta source bundle (29 files); no workflow behavior changed.
- Recorded source provenance, per-file SHA-256, and offline smoke-test evidence.
- Added repository governance/documentation separately from skill source.

This entry records the observed baseline import, not an assertion of a historical original release date or a public release. Prior version history was not reconstructed.
