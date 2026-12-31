# Sources, provenance and evidence

This is an independently maintained, AI-assisted workflow, not official Bambu Lab guidance. It combines engineering principles, manufacturer documentation, documented local experiments and maintainer-directed workflow design. The links below index sources already named in the installed references; they do not imply endorsement or permission to redistribute third-party material.

## How to read the evidence

- **Manufacturer documentation and installed profiles:** use for the exact product, software version and applicable operating conditions. Do not transfer settings across printers by default.
- **General FDM guidance:** informs design decisions, not machine-specific prescriptions or guaranteed strength/accuracy.
- **Community or secondary reporting:** a lead to confirm against current official rules, not an authoritative policy.
- **Project evidence:** physical measurements and actual test prints apply to the tested configuration only. Synthetic fixtures check narrow software behavior.
- **Original workflow synthesis:** intake gates, checkpoint schemas, test/reporting utilities and release procedures were developed iteratively with the maintainer using AI assistance. Historical AI outputs do not provide full line-by-line provenance. A complete independent similarity/licensing audit has not been performed. If you identify unattributed material, please report the exact location so it can be investigated and corrected. Do not treat a link or the repository's MIT license as permission to redistribute material belonging to someone else.

## Engineering and fit

The dated source notes in [engineering](../references/engineering.md) and [fit and calibration](../references/fit-and-calibration.md) are the evidence record. The engineering notes date their research to 2026-12-26. The dated URL audit below distinguishes retrieval from detailed claim verification.

| Source | Role |
| --- | --- |
| [Bambu filament comparison guide](https://cms.bblmw.com/Bambu_Filament_Guide_77b0b697ca.pdf) and [PETG Translucent technical data sheet](https://store.bblcdn.com/s6/default/1331c568c30c46c89ec1e8fdfe50aec7/Bambu_PETG_Translucent_Technical_Data_Sheet.pdf) | Manufacturer material guidance; test conditions matter. |
| [Smooth PEI](https://bambu-lab-global.myshopify.com/products/bambu-smooth-pei-plate), [Textured PEI](https://bambu-lab-global.myshopify.com/products/bambu-textured-pei-plate), [TPU for AMS](https://bambulab-us.myshopify.com/products/tpu-for-ams) | Product-specific manufacturer guidance; verify current compatibility. |
| [Prusa: modeling with 3D printing in mind](https://help.prusa3d.com/article/modeling-with-3d-printing-in-mind_164135), [infill](https://help.prusa3d.com/article/infill_42), [extrusion multiplier calibration](https://help.prusa3d.com/article/extrusion-multiplier-calibration_2257) | General FDM design and process principles, not Bambu presets. Modeling article rechecked 2026-12-30: tolerances depend on geometry, orientation, calibration and material. |
| [Fast Radius FDM design guide](https://www.fastradius.com/wp-content/uploads/2022/04/fdm-dfm-design-guide.pdf) | Historical DFM reference only. On 2026-12-30 the PDF URL redirected to a generic SyBridge manufacturing page; the original document was not retrieved and is not used as current evidence. |
| [Bambu Studio source translation strings](https://github.com/bambulab/BambuStudio/blob/master/bbl/i18n/BambuStudio.pot) | Historical context for calibration terminology, not a current printer profile or a code source license grant. |

## Bambu Studio and MakerWorld

| Source | Role |
| --- | --- |
| [Bambu Studio CLI wiki](https://github.com/bambulab/BambuStudio/wiki/Command-Line-Usage), [official releases](https://github.com/bambulab/BambuStudio/releases) | CLI/configuration discovery. CLI wiki rechecked 2026-12-30; installed help and profiles still control. Historical tested commands are in [Bambu workflow](../references/bambu-workflow.md); no runtime bundled. |
| [MakerWorld upload guidelines](https://wiki.bambulab.com/en/makerworld/tutorials/model-upload-guidelines), [community guidelines](https://makerworld.com/en/community-guidelines) | User-identified official live policy sources; historical publication research could not retrieve these, so check live before publishing. |
| [One-step printing](https://blog.bambulab.com/makerworld-one-step-printing/) | Manufacturer explanation of configured print projects. |
| [MakerWorld team post on low-quality models](https://forum.bambulab.com/t/actions-taken-against-spamming-of-low-quality-models-on-makerworld/59572), [Bambu security whitepaper](https://cdn1.bambulab.com/trust-center/file/Security-White-Paper%28en%29.pdf) | Historical context named in publication notes; not assurance that this skill is secure. |
| [Forum report on November 2026 image rules](https://forum.bambulab.com/t/new-rule-cover-real-photo-no-misleading-cover-30-days-to-comply/263032), [linked MakerWorld announcement](https://makerworld.com/en/community/post/1934883) | The primary announcement was unavailable during historical research; community report is secondary evidence. |
| [Fabbaloo](https://www.fabbaloo.com/news/makerworld-introduces-new-image-requirement-to-address-misleading-ai-generated-model-listings), [3Druck](https://3druck.com/en/programs/bambu-lab-takes-stronger-action-against-ai-slop-on-3d-model-platform-makerworld-57153725/) | Secondary coverage of image rules, not current platform policy. |
| [Creative Commons FAQ](https://creativecommons.org/faq/), [license guide](https://creativecommons.org/share-your-work/use-remix/cc-licenses/) | General license information; inspect the actual upstream model license and platform terms. |
| [Meshy terms](https://www.meshy.ai/terms-of-use), [commercial-use guidance](https://help.meshy.ai/en/articles/16102098-can-i-use-meshy-assets-commercially) | Optional external tool; live terms, plan, input rights and consent control. |

See [publication](../references/publication.md) and [MakerWorld upload](../references/makerworld-upload.md) for qualifications. Publication requirements may change; historical observations must not be represented as current guarantees.

## Maintaining provenance

When adding a technical rule, document what is being claimed, the exact source or local evidence, its date/version, relevant limits, and any applicable attribution/license. Paraphrase external guidance rather than copying documentation. For external code or assets, record origin, license and redistribution permission before inclusion; omit uncertain material. Do not invent a retrospective source or label unverified claims as verified. See [validation history](VALIDATION.md) for test scope.


## URL audit — 2026-12-30

Retrieval is not a claim-by-claim or similarity/license audit. All links in the tables above were attempted in the phase 1 or phase 2 review, except the official Bambu Studio releases listing, which remains a historical discovery link. The Bambu material guide and PETG Translucent TDS (v1.0), Prusa modeling/infill/extrusion guides, both PEI product pages, TPU for AMS page, Bambu Studio CLI wiki and translation-file page, One-Step Printing blog, both forum threads, both secondary image-rule articles, Creative Commons pages and Meshy terms/help pages returned their expected subject/title. Detailed live policies and product specifications still need task-specific verification; retrieval alone is not an endorsement of every historical claim.

Not retrieved: the MakerWorld upload guidelines, community guidelines, November image announcement, and Bambu security whitepaper. The historical Fast Radius PDF now redirects to a generic manufacturer page; do not rely on it as current technical evidence. Do not assert that these documents have been removed or that unavailable policy is permissive. Ask the user to confirm current official rules in the uploader when needed.

The review found no bundled manufacturer manuals, profiles or binaries in the reviewed current source tree. This does **not** establish that there is no unattributed overlap with external text or code. Historical AI-generated contributions cannot be exhaustively traced; report specific suspected overlap and correct it with attribution, removal or independently written guidance. The software license does not purport to relicense any third-party content.
