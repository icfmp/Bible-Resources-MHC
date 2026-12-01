# Historical witnesses — complete Matthew Henry

The current editorial source is the accepted CrossWire-derived MHC 1.0.0, not a reconstruction from these witnesses. Consult independent witnesses only to investigate specific discrepancies, preserving historical variants and attribution (including posthumous completion of the Epistles and Revelation).

## Printed facsimile

[Wikisource edition introduction](https://en.wikisource.org/wiki/An_Exposition_of_the_Old_and_New_Testament_(1828)) identifies an undated Barrington & Haswell reprint of the 1828 Towar & Hogan American edition, not a verified first printing. The reprint contains documented variant readings. Wikimedia Commons identifies the scans as public-domain historical works; the Wikisource modern transcription has separate contribution terms.

| Volume | Books | Scan | Page index |
| --- | --- | --- | --- |
| 1 | Genesis–Deuteronomy | [DJVU](https://commons.wikimedia.org/wiki/File:An_Exposition_of_the_Old_and_New_Testament_(1828)_vol_1.djvu) | [Index](https://en.wikisource.org/wiki/Index:An_Exposition_of_the_Old_and_New_Testament_(1828)_vol_1.djvu) |
| 2 | Joshua–Esther | [DJVU](https://commons.wikimedia.org/wiki/File:An_Exposition_of_the_Old_and_New_Testament_(1828)_vol_2.djvu) | [Index](https://en.wikisource.org/wiki/Index:An_Exposition_of_the_Old_and_New_Testament_(1828)_vol_2.djvu) |
| 3 | Job–Song of Solomon | [DJVU](https://commons.wikimedia.org/wiki/File:An_Exposition_of_the_Old_and_New_Testament_(1828)_vol_3.djvu) | [Index](https://en.wikisource.org/wiki/Index:An_Exposition_of_the_Old_and_New_Testament_(1828)_vol_3.djvu) |
| 4 | Isaiah–Malachi | [DJVU](https://commons.wikimedia.org/wiki/File:An_Exposition_of_the_Old_and_New_Testament_(1828)_vol_4.djvu) | [Index](https://en.wikisource.org/wiki/Index:An_Exposition_of_the_Old_and_New_Testament_(1828)_vol_4.djvu) |
| 5 | Matthew–John | [DJVU](https://commons.wikimedia.org/wiki/File:An_Exposition_of_the_Old_and_New_Testament_(1828)_vol_5.djvu) | [Index](https://en.wikisource.org/wiki/Index:An_Exposition_of_the_Old_and_New_Testament_(1828)_vol_5.djvu) |
| 6 | Acts–Revelation | [DJVU](https://commons.wikimedia.org/wiki/File:An_Exposition_of_the_Old_and_New_Testament_(1828)_vol_6.djvu) | [Index](https://en.wikisource.org/wiki/Index:An_Exposition_of_the_Old_and_New_Testament_(1828)_vol_6.djvu) |

The six scans contain 5,696 physical pages (756, 930, 896, 1,194, 974, 946). The existing historical audit locates Psalm 7 in [volume 3, frame 223](https://en.wikisource.org/wiki/Page:An_Exposition_of_the_Old_and_New_Testament_(1828)_vol_3.djvu/223) and [frame 224](https://en.wikisource.org/wiki/Page:An_Exposition_of_the_Old_and_New_Testament_(1828)_vol_3.djvu/224).

All six Commons scan files were downloaded and verified against publisher SHA-1 and pinned SHA-256, with public-domain metadata retained in [SCAN_RECEIPT.json](SCAN_RECEIPT.json). The embedded text layer covers 5,622 of 5,696 physical pages; 1,033 candidate chapter headings were detected (not a chapter inventory). The [complete research chapter index](chapter-index/README.md) contains conservative whole-page ranges for all 1,189 chapters. The initial locator found 1,174 provisional ranges and flagged 15; all 15 were examined in a second pass (see [review evidence](edge-review/REVIEW_RECEIPT.json)). No exact visual boundary certification is claimed. In particular Esther 1 and Isaiah 56 contain unmatched source opening text, Acts 1 includes a preface printed elsewhere in this witness, and Hebrews 13 has apparent scan ordering/repetition irregularities. Keep the whole source pages; do not silently repair the scans or infer a text omission from OCR alone.

## Generate research PDFs

The pilot run [46718432643](https://github.com/icfmp/Bible-Resources-MHC/actions/runs/46718432643) produced Genesis 1 and 2, checked 28 full-page RGB images against native DjVu decoding (27 distinct pages, one shared page), and confirmed exact raster equality. Physical PDF display dimensions use 300 dpi; source pixel dimensions are unchanged. These are image-only research PDFs, not a copy of the DjVu hidden text layer.

Install DjVuLibre command-line tools, then from the repository root:

```sh
python -m pip install PyMuPDF==1.26.5 Pillow==11.3.0
python scripts/extract_historical_pdf.py --volume 1 --chapter Gen.1 --chapter Gen.2 --allow-provisional --work /tmp/mhc-volume-1 --receipt /tmp/mhc-pdf-receipt.json
```

Use `--all` instead of `--chapter` to generate an entire volume's indexed chapter PDFs. The cached source scan is always SHA-256 checked. To work independently of Commons, first retrieve the archived scan using `python scripts/retrieve_historical_witness.py --original --volume 1 --out /tmp/mhc-volume-1/volume-1.djvu`. All six complete original DjVu scans are retained in the same unpublished archival release as the chapter PDFs (see [ORIGINAL_ARCHIVE_RECEIPT.json](ORIGINAL_ARCHIVE_RECEIPT.json)). To retrieve one chapter PDF, authenticate GitHub CLI with draft-release access and run `python scripts/retrieve_historical_witness.py --chapter Gen.1 --out /tmp/Gen.1.pdf`. The verified cohort ZIP is cached locally. All 5,696 physical source pages, including the 122 outside chapter ranges, are preserved in our archive. Commons links remain provenance, not mandatory dependencies. The complete 1,189-PDF research collection has been generated and retained in 24 ZIP assets in [unpublished draft release 465257969](https://github.com/icfmp/Bible-Resources-MHC/releases/tag/untagged-a2b5461e47de5c815368). See [collection receipt](pdf-collection/COLLECTION_RECEIPT.json) and [cohort receipts](pdf-collection/cohorts/) for the chapter-to-archive inventory, exact PDF and ZIP hashes, and scan page evidence. The collection contains 7,589 PDF pages, 5,574 distinct source pages and 2,015 intentional repeated page copies; all decoded RGB rasters and remote ZIP SHA-256 digests passed verification in [run 46720486189](https://github.com/icfmp/Bible-Resources-MHC/actions/runs/46720486189). Total ZIP size: 17,386,481,548 bytes. Index ranges remain provisional; 122 of the 5,696 physical scan pages are outside the chapter collection, including front/back matter and other nonindexed material. No complete source-page coverage or exact visual chapter boundary certification is implied. The pinned source scans remain the authority for page inspection. The source scans are public-domain according to Commons metadata. The archive is not publicly released; access requires repository release permissions.

## Individual reading PDFs

The complete reading derivative collection passed [run 46731317039](https://github.com/icfmp/Bible-Resources-MHC/actions/runs/46731317039). The [direct receipt](reading-pdfs/DIRECT_RECEIPT.json) records 1,189 individually addressable PDFs in six unpublished draft releases, totaling 11,427,952,677 bytes, at nominal 220 dpi. All remote asset digests and full-page/decoded-image checks passed; the page inventory matches the exact-resolution collection. Compared with the archived native PDF ZIP assets (17,386,481,548 bytes), the total stored size is 34.3% smaller. The original DjVu scans and exact native PDF collection remain unchanged.

With authenticated GitHub CLI access to draft releases, retrieve a chapter directly without downloading a cohort ZIP:

```sh
python scripts/retrieve_historical_witness.py --chapter Gen.1 --out /tmp/Gen.1.pdf
```

Add `--exact` to retrieve the native-resolution research PDF instead. The direct receipt contains asset identifiers, download URLs, hashes and source page ranges. Draft assets require authorization; this is not a public release. The reading derivatives do not certify chapter boundaries or replace original witnesses.

## Electronic witnesses

The six separate CCEL ThML/XML volumes and their SHA-256 values are recorded in the existing intake contract (config/commentary-intake/mhc-crosswire.json). [CCEL's volume index](https://ccel.org/ccel/henry/mhc.i.html) links the electronic editions and downloads. They are research witnesses, not the source master; equivalence and rights for CCEL-specific digital additions remain unverified. See the archived source audit and existing Psalm 7, Psalm 8 and Acts 17 dossiers.

Track remaining visual boundary review, source rights and distribution decisions in issue #1.

## Owner scope decision (2026-12-01)

Use the provisional chapter PDFs as research aids; inspect and certify specific boundaries progressively when an editorial question requires it. Exhaustive visual certification is no longer a prerequisite to the translation workflow. Preserve the existing review queue, original scans and anomalies; do not claim unperformed visual certification.
