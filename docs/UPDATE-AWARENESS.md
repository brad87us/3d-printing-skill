# Prelaunch release-awareness procedure

Candidate v0.4.0-beta.3 is based on verified private v0.4.0-beta.2. The intended single repository is brad87us/3d-printing-skill. Historical source, assets, metadata and settings must be reviewed before a visibility change; the legacy icon remains in prior releases and history. No public release or index exists yet.

Owner beta.2 installations used a retired staging URL and will need an explicitly verified manual upgrade before update discovery can work.

- Publish a reviewed, immutable tagged public release and exact install ZIP
  first. Keep actual download SHA-256, artifact size, tag and source identity in
  the release receipt. Verify from a logged-out visitor perspective if possible.
- Only after that verification, publish the small repository-root
  skill-releases.json on the public main branch. Its schema is described in
  references/skill-updates.md and checked by scripts/check_skill_update.py.
  The index is distinct from assets/release-manifest.json (a model-release
  checklist), is NOT installed in the skill ZIP, and contains no personal data.
- Initially stable is null. Set beta to the verified public version and ZIP
  digest. For future stable releases set stable; keep the newest eligible beta
  entry or null if none. Do not point to drafts/private releases or unverified
  assets, and do not reuse a release version for changed bytes.
- Verify index readback against the published asset and test the comparison from
  installed beta/stable versions and offline. If index publication fails, the
  release remains available manually, but update awareness is not live; repair
  only in a separately approved action. A stale index is advisory, not proof of
  latest global version. Don't auto-install, auto-download, schedule checks,
  or report user installations/telemetry.
- If a release is withdrawn for defects, remove its index entry or replace it
  with a verified eligible release; do not silently downgrade installed copies.
  Announce material issues and corrective releases through release notes.
- GitHub release-only Watch subscriptions are optional, and allow update notices
  even if a user never invokes the skill. GitHub account not required for public
  download. The new release omits the unverified legacy icon and includes the MIT license. Never expose personal workspace data or unreviewed historical material.
- Future plugin distribution is separate, optional and not required.
