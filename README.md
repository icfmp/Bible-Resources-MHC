# Bible Resources — Matthew Henry's Complete Commentary

Dedicated editorial workspace for MHC, distinct from MHCC. The published English 1.0.0 (CrossWire MHC 2.2-derived) is the immutable starting point. The central [Bible-Resources](https://github.com/icfmp/Bible-Resources) repository continues to distribute existing releases.

Use the accepted classic English source for direct contemporary translations and theological review; no artificial modern English edition is required. Work in chapter Markdown with reversible structural slots, retain all source content, reference occurrences, notes and scope. Larger chapters may be processed by existing exposition/paragraph boundaries with a word budget; completion requires both passes of every unit. Generate OSIS only after complete review, then validate and compile SWORD. No new release or substantive editorial revision is authorized by migration.

Migration tracking: #1. Source and PDF witness identity/rights are separate; historical witness bytes must not be redistributed without sufficient authorization.

## Verified migration

- [1,189 current classic English chapter Markdown files](editions/en/classic/), generated from the exact published master.
- [OSIS round-trip receipt](migration/OSIS_ROUNDTRIP.json): 549,017 text slots, no differences in complete canonical XML; 81 non-chapter text slots remain in the pinned structural template.
- [Original and cleaned source/module import receipt](migration/IMPORT_RECEIPT.json).
- [Translation workflow](docs/TRANSLATION_WORKFLOW.md) and [historical witness sources](witnesses/README.md).
- [Original issue history](archive/issues/INDEX.json): eight issues and 146 comments; active readiness work in #2.

The complete Markdown → OSIS → SWORD baseline regression passed: all seven published module members and the complete native entry/adjacent-link streams are byte-identical. See [native receipt](migration/SWORD_ROUNDTRIP.json). The six historical scans are authenticated and pinned; all 1,189 chapter research PDFs have been generated, raster-verified and retained in 24 unpublished ZIP assets. See [collection receipt](witnesses/pdf-collection/COLLECTION_RECEIPT.json). Exact visual boundary review and central catalogue cutover remain open. Existing releases remain unchanged.

## Source layout

The exact upstream OSIS and provenance are in `sources/original/`; the maintained OSIS, cleanup manifest and editorial evidence are in `sources/cleaned/`. CrossWire is a provenance identifier, not a directory level. The original and cleaned XML blobs are unchanged. Historical import receipts and dated editorial evidence retain their recorded former paths; see `migration/SOURCE_LAYOUT.json` for the relocation mapping.

## Compiled module

`modules/mhc/` retains the metadata and verification records of published MHC 1.0.0. Compiled binaries are retrieved from the pinned public release on the central repository, verified against the exact ZIP and member hashes in [release payload receipt](migration/RELEASE_PAYLOAD_RECEIPT.json). The prior committed payload remains available in Git history. The native regression uses the verified downloaded baseline; no release was changed or republished. Standalone publication integration is still pending.

Future reviewed translation masters belong in `sources/derived/`, named `mhc-<language>.osis.xml` (for French: `mhc-fr.osis.xml`). No derived edition has yet been created. Chapter manuscripts belong in `editions/`; release evidence in `modules/`. See [derived source policy](sources/derived/README.md).

## Repository integrity

`python scripts/check_repository_layout.py --receipt /tmp/layout-receipt.json` checks the frozen published source and manuscript hashes, active configuration paths, source/module layout and actual live central catalogue downloads. It is read-only and does not authorize publication. The original source status and historical witness rights remain separate concerns. Update the baseline pins only as part of an approved edition transition.

## Current readiness

Owner decision (2026-12-01): visually certify historical witness boundaries progressively when a specific editorial question requires them; no exhaustive visual gate before translation. Current intervals remain provisional. The full verified corpus packet cache is retained outside main at [cache snapshot](https://github.com/icfmp/Bible-Resources-MHC/tree/5d546510fba0234d948633fc52a0510cc403c8fd/chapter-packets). See [translation pilot receipt](migration/TRANSLATION_PILOT_RECEIPT.json) and issue #2.
