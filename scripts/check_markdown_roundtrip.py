#!/usr/bin/env python3
"""Read-only published-baseline Markdown -> OSIS round-trip regression.

The historical migration receipt is used only to prove the exact existing
published baseline. No new editorial or publication authorization is created.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from lxml import etree

import chapter_markdown as cm

def sha(data):
    return hashlib.sha256(data).hexdigest()

def inventory(root):
    counts = Counter(etree.QName(n).localname for n in root.iter() if isinstance(n.tag, str))
    return dict(sorted(counts.items()))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edition", choices=cm.PINS, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    path, pin, version = cm.PINS[args.edition]
    source = cm.ROOT / path
    manuscripts = cm.ROOT / "editions" / args.edition
    historical = json.loads((cm.ROOT / "migration/MARKDOWN_RECEIPT.json").read_text())["editions"][args.edition]
    if historical["version"] != version or historical["template_sha256"] != pin:
        raise ValueError("Baseline receipt does not match pinned publication")
    expected = {r["chapter"]: r["sha256"] for r in historical["chapters"]}
    actual = {p.stem: sha(p.read_bytes()) for p in manuscripts.glob("*.md")}
    if expected != actual:
        raise ValueError("Working manuscripts differ from the previously published baseline")
    original = cm.load(source, pin)
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        candidate = temp / "reconstructed.osis.xml"
        # Test-only ledger: exact existing publication, no authorization of a
        # new edition. Non-chapter material is retained from the pinned source.
        ledger = temp / "baseline-test-ledger.json"
        ledger.write_text(json.dumps({
            "template_sha256": pin,
            "reviewed_manuscript_sha256": expected,
            "outside_chapter_text_and_header_reviewed": True,
            "scope": "test-only exact published baseline replay; no new editorial or release approval"
        }))
        subprocess.run([sys.executable, str(cm.ROOT / "scripts/chapter_markdown.py"),
            "reconstruct", "--template", str(source), "--template-sha", pin,
            "--manuscripts", str(manuscripts), "--review-ledger", str(ledger),
            "--output", str(candidate)], check=True)
        generated = candidate.read_bytes()
        rebuilt = cm.load(candidate, sha(generated))
        old_c14n = etree.tostring(original, method="c14n", with_comments=True)
        new_c14n = etree.tostring(rebuilt, method="c14n", with_comments=True)
        old_units, new_units = cm.chapters(original), cm.chapters(rebuilt)
        differing = [k for k in old_units if k not in new_units or
                     etree.tostring(old_units[k], method="c14n", with_comments=True) !=
                     etree.tostring(new_units[k], method="c14n", with_comments=True)]
        if list(old_units) != list(new_units) or differing or old_c14n != new_c14n:
            raise ValueError(f"Round-trip XML mismatch: {differing[:20]}")
        # Prove the Markdown, not merely the template, controls the output.
        key = next(iter(new_units))
        node = new_units[key]
        text = (manuscripts / (key + ".md")).read_text()
        match = cm.SLOT.search(text)
        if not match:
            raise ValueError("No text slot for negative controls")
        sentinel = " ROUNDTRIP_TEST_SENTINEL "
        modified = text[:match.end(2)] + sentinel + text[match.end(2):]
        cm.apply(key, node, modified)
        if sentinel not in "".join(node.itertext()):
            raise ValueError("Edited Markdown did not reach XML")
        cm.apply(key, node, text, require_identity=False)
        if etree.tostring(rebuilt, method="c14n", with_comments=True) != new_c14n:
            raise ValueError("Reverting test edit failed")
        try:
            cm.apply(key, node, text.replace(match.group(0), "", 1))
        except ValueError:
            pass
        else:
            raise ValueError("Missing-slot negative control failed")
        data = {
            "edition": args.edition, "published_version": version,
            "original_bytes": source.stat().st_size, "generated_bytes": len(generated),
            "original_sha256": pin, "generated_sha256": sha(generated),
            "byte_identical": source.read_bytes() == generated,
            "canonical_xml_identical": True, "canonical_sha256": sha(old_c14n),
            "chapters_compared": len(old_units), "differing_chapters": len(differing),
            "text_slots": sum(r["slots"] for r in historical["chapters"]),
            "element_counts": inventory(original),
            "non_chapter_material": "retained unchanged from pinned template",
            "negative_controls": {"edited_text_reaches_xml": True, "missing_slot_rejected": True},
            "sword_compilation": False, "publication": False
        }
        args.receipt.parent.mkdir(parents=True, exist_ok=True)
        args.receipt.write_text(json.dumps(data, indent=2) + "\n")
        print(json.dumps(data, indent=2))

if __name__ == "__main__":
    main()
