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

Use `--all` instead of `--chapter` to generate an entire volume's indexed chapter PDFs. The cached source scan is always SHA-256 checked. The index ranges remain provisional, and the complete 1,189-PDF collection has not yet been generated or retained. The source scans are public-domain according to Commons metadata; no new scan archive or PDF publication is made here.

## Electronic witnesses

The six separate CCEL ThML/XML volumes and their SHA-256 values are recorded in the existing intake contract (config/commentary-intake/mhc-crosswire.json). [CCEL's volume index](https://ccel.org/ccel/henry/mhc.i.html) links the electronic editions and downloads. They are research witnesses, not the source master; equivalence and rights for CCEL-specific digital additions remain unverified. See the archived source audit and existing Psalm 7, Psalm 8 and Acts 17 dossiers.

Track full chapter extraction and source rights in issue #1.
