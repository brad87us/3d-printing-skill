# 3D Printing Skill for ChatGPT

**Current published beta: v0.4.0-beta.4.** An independent, open-source workflow
for designing, modifying, preparing and validating FDM-printable models, focused
on Bambu Lab printers, Bambu Studio and MakerWorld. Not affiliated with or
endorsed by Bambu Lab, MakerWorld or OpenAI.

## About the project

I'm Brad, with a background in data and analytics and a growing interest in software development. I use AI to assist with technical implementation, documentation and efficiency. I direct the requirements and design decisions, review outputs, test the workflow and approve releases. This is a learning project; it has not received a comprehensive independent code or security audit. Constructive feedback is welcome.

- [Sources and evidence](docs/SOURCES.md) — manufacturer guidance, external references and the limits of historical provenance.
- [Inspect and test before installing](docs/INSPECT-AND-TEST.md) — what the package contains, optional scripts, dependencies and data handling.
- [Optional dependencies and licensing](docs/DEPENDENCIES.md) — observed direct dependency versions and declared licenses.
- [Validation history](docs/VALIDATION.md) — what has and has not been tested.
- [Real-world applications](docs/examples/README.md) — three owner-tested projects, their evidence and validation limits.
- [Repository quality checks](docs/CI.md) — automated tests, lint, coverage, and how to inspect actual results.
- [Security reporting](SECURITY.md) — how to report a concern privately.

## What it can help with

- Start from an idea, measured physical object, existing STL/3MF/CAD or generated mesh.
- Identify missing critical measurements, make targeted fit prototypes, and preserve editable source.
- Choose material, orientation, print settings and plate layout for your actual printer.
- Audit geometry and revisions, and generate native Bambu Studio projects when compatible tools exist.
- Prepare MakerWorld listings and review existing models when authorized.

## Install and use

1. On the [v0.4.0-beta.4 release page](https://github.com/brad87us/3d-printing-skill/releases/tag/v0.4.0-beta.4) download the explicit **3d-printing-v0.4.0-beta.4.zip**
   asset, not GitHub's automatic Source code archive.
2. Inspect the skill and its optional scripts. In an eligible ChatGPT account,
   open Plugins > Skills > Add > Upload from your computer. Select the ZIP and
   review the prompts. See [official Skills guidance](https://help.openai.com/en/articles/20001066-skills-in-chatgpt).
   Availability and workspace settings may vary.
3. Start a project or chat, ask for help with your normal 3D printing workflow,
   and mention the 3D Printing skill if needed. It should adapt to your confirmed
   printer, nozzle, plates, materials and preferences.

No GitHub account, Meshy subscription, or local CAD/slicer installation is required
to use the basic guidance. Some file-generation and verification features depend
on available tools; missing tools should result in explicit fallback guidance, not
a claim of verification. Check the actual 3MF, settings, plate and preview in your
slicer before printing. Use appropriate physical testing for fit and function.

You can read the complete source in GitHub before installing. Compare the release ZIP checksum against the release information. See the inspection guide for an offline test command and scope.

## Updates

The skill can optionally check the public release index on substantive use,
then approximately weekly when authorized private state is available (otherwise
at most once per new chat/project). Beta installations watch beta and stable
releases, stable installations watch stable releases only. You can opt out,
select a channel or dismiss a release. Offline or inaccessible index: the skill
continues working normally. No background checks, telemetry, automatic download
or installation. To install an update, review the new release ZIP and use the
supported ChatGPT installation/update prompts. Preserve private project records
and preferences; do not delete the old skill until the replacement is verified.

For optional GitHub release notifications, sign in and choose Watch > Custom >
Releases from the public repository. You do not need an account to download.

## Feedback

Use it naturally. If something works well, fails or could be improved, open an
issue on this repository. Printer/slicer and skill version are useful if known.
Do not post private data, restricted models or credentials. No formal test report
is required.

## Beta limitations

Offline regression tests cover synthetic cases; the workflow has been used on
real projects on an X1C, but cross-printer native slice/round-trip, physical
performance and external ChatGPT installation are not independently verified for
all environments. No guarantee of printability, fit, strength or compatibility.
Review all consequential decisions and avoid relying on unqualified FDM parts
for safety-critical applications.

The MIT license for this reviewed revision applies to this software, not to third-party tools, model files,
user-generated content or trademarks. See LICENSE.
