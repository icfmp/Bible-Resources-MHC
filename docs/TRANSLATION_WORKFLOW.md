# MHC Markdown-first translation workflow

## Baseline and authority

The single accepted English source is MHC 1.0.0, curated from CrossWire MHC 2.2, with cleaned OSIS SHA-256 `069d18e5be5839e3082fbdd33280802c5287b0d5be2703cb0494f4c29f1f4749`. The unmodified original source remains in sources/original/. Published module ID MHC and existing distribution remain unchanged.

Use only editions/en/classic/ for chapter work. All 1,189 Markdown files were generated from the latest published master; no translation or modernization has been performed. The exact parsed XML inverse, actual complete file reconstruction, edited-slot propagation and missing-slot rejection all passed. See migration/OSIS_ROUNDTRIP.json. The 81 non-chapter text slots (355 characters) remain preserved in the structural template and must be explicitly reviewed for a new language.

The English classic is both translation base and theological comparison source. A modern English intermediary is unnecessary. The independent historic six-volume witnesses support investigation of uncertain readings, not automatic replacements.

## Editorial process

- Translate directly into the intended contemporary language; preserve all arguments, nuances, theology, embedded quotations, qualifications, structure, note ownership and reference occurrence identities. Do not silently correct the author or source.
- Retain the numbered Markdown text slots and fixed structure. The MHC source uses paired chapter milestones that can cross XML element boundaries; the generic ordered-event projection preserves the original tree and text ownership. Never flatten or change verse associations. Work with the existing exposition boundaries.
- Complete a second meaningful comparison with the actual English source, then verify exact chapter/slot inventory, source pins, reference identities and semantic anchoring. Record unresolved questions and proposed substantive corrections separately; obtain owner approval before changing source.
- Use measured word-budgeted cohorts, allowing oversized chapters to be processed by their original exposition/paragraph boundaries. A chapter is complete only after every unit has passed both editorial passes. Save durable cohort commits, explicit partial checkpoints and a compact progress ledger.
- Do not generate intermediate OSIS or SWORD modules during routine translation. Once all target manuscripts and non-chapter material/header are reviewed, generate an OSIS candidate, validate official schema, BRNP, full content and reference inventory, compile and compare native SWORD, test readers, then obtain explicit publication authorization and verify live catalogue/package.

## Technical checks

The retained Markdown baseline is verified via `python scripts/check_markdown_roundtrip.py --edition en/classic --receipt /tmp/mhc-roundtrip.json`. This is a read-only exact publication replay, not an editorial or publication approval. It expects the immutable baseline manuscript hashes; after actual editorial edits, use structural checks and an explicit reviewed target-language ledger, not the baseline identity test.

The current script `scripts/chapter_markdown.py` supports container and paired milestone chapters. Source XML remains the immutable structural template: Markdown is the editorial text, not yet a standalone self-contained OSIS serialization. The independent SWORD baseline build passed in run 46716198330: all seven payload hashes and exact complete native entry, index and adjacent-link streams match the published 1.0.0 module. See migration/SWORD_ROUNDTRIP.json. Future target-language builds, reader tests and central release integration remain distinct gates. Archived shared scripts are historical evidence, not an autonomous distribution pipeline.

See issue #2 for remaining translation readiness, including the complete real pilot and measured cohort throughput. Issue #1 tracks source witness navigation, standalone compilation and central catalogue integration.

Store completed and reviewed target-language OSIS masters in `sources/derived/mhc-<language>.osis.xml`; keep editable chapter Markdown and editorial evidence under `editions/<language>/`. Do not create a placeholder master or a modern-English intermediary. A target master becomes a release candidate only after editorial and technical gates pass.

## Measured cohort preparation

The complete source has 7,304,504 operational word tokens, 549,017 editable slots, 31,495 paragraphs and 69,172 reference occurrences; median chapter 5,217 words, P95 14,851, maximum Ps.119 40,080. The source-pinned JSONL cache is retained in commit `5d546510fba0234d948633fc52a0510cc403c8fd` on `cache/mhc-chapter-packets-069d18e5`; `chapter-packets/index.json` resolves all 1,189 chapters to 155 packet files and exact line positions. The cache is disposable and must not be merged into main. Use measured word-budgeted cohorts, starting conservatively and increasing only after actual completed two-pass cohorts. Split oversized chapters at existing exposition/paragraph boundaries and record partial progress without declaring the chapter complete. Use provisional historical PDFs only when an editorial question calls for them, reviewing the specific visual boundary as needed. Pilot and baseline validation are not independent editorial certification. Production target-language header and non-chapter material must still be reviewed separately.
