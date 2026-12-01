#!/usr/bin/env python3
"""Measure the actual corpus and validate an isolated translated chapter.

No production edition is created. The temporary mixed-language native module
is a structural regression probe, never a publishable French resource.
"""
import argparse
from collections import Counter
import hashlib
import html
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from lxml import etree

import chapter_markdown as cm
import check_sword_roundtrip as native
from retrieve_release_payload import retrieve

ROOT = cm.ROOT
WORDS = re.compile(r"[^\W_]+(?:[’'\-][^\W_]+)*", re.UNICODE)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def require(ok, message):
    if not ok:
        raise ValueError(message)

def count_words(values):
    return len(WORDS.findall(" ".join(values)))

def chapter_inventory(root, units, edition, cache):
    baseline = json.loads((ROOT / "migration/MARKDOWN_RECEIPT.json").read_text())["editions"][edition]
    expected = {r["chapter"]: r for r in baseline["chapters"]}
    require(list(units) == [r["chapter"] for r in baseline["chapters"]], "Chapter order differs")
    rows = []
    cache.mkdir(parents=True, exist_ok=False)
    index = {}
    streams = {}
    try:
        for i, (key, node) in enumerate(units.items()):
            source, slots = cm.project(key, node)
            p = ROOT / "editions" / edition / (key + ".md")
            data = p.read_bytes()
            require(data == source.encode() and sha(data) == expected[key]["sha256"], f"Markdown drift: {key}")
            ev = node.events if isinstance(node, cm.MilestoneChapter) else cm.events(node)
            tags = Counter(etree.QName(n).localname for n, kind in ev
                           if kind == "open" and isinstance(n.tag, str))
            values = [v for _, _, v in slots]
            row = {"chapter": key, "words": count_words(values), "slots": len(values),
                   "paragraphs": tags["p"], "references": tags["reference"], "notes": tags["note"],
                   "titles": tags["title"], "longest_slot_words": max(map(lambda s: count_words([s]), values), default=0),
                   "markdown_sha256": sha(data)}
            require(row["slots"] == expected[key]["slots"], f"Slot inventory drift: {key}")
            rows.append(row)
            # Deterministic bounded records, ten chapters per file, source in the
            # reusable Markdown projection; no duplicate source corpus in Git.
            book, chapter = key.split(".")
            group = (int(chapter) - 1) // 10 * 10 + 1
            name = f"{book}.{group:03d}.jsonl"
            if name not in streams:
                streams[name] = (cache / name).open("x", encoding="utf-8")
            packet = dict(row, markdown=source, source_sha256=baseline["template_sha256"])
            streams[name].write(json.dumps(packet, ensure_ascii=False) + "\n")
            index[key] = {"file": name, "line": int(chapter) - group + 1}
    finally:
        for f in streams.values():
            f.close()
    (cache / "index.json").write_text(json.dumps({"schema": 1, "source_sha256": baseline["template_sha256"], "chapters": index}, indent=2) + "\n")
    counts = sorted(r["words"] for r in rows)
    stats = {"chapters": len(rows), "words": sum(counts),
             "word_count_definition": "Unicode alphanumeric lexical tokens with internal apostrophes/hyphens, across editable slots",
             "slots": sum(r["slots"] for r in rows),
             "paragraphs": sum(r["paragraphs"] for r in rows),
             "references": sum(r["references"] for r in rows), "notes": sum(r["notes"] for r in rows),
             "titles": sum(r["titles"] for r in rows),
             "min_words": counts[0], "median_words": counts[len(counts)//2],
             "p90_words": counts[(len(counts)-1)*90//100], "p95_words": counts[(len(counts)-1)*95//100],
             "max_words": counts[-1], "longest_chapters": sorted(rows, key=lambda x:x["words"], reverse=True)[:10],
             "chapters_over_10000_words": sum(x>10000 for x in counts), "packet_files": len(streams)}
    return rows, stats

def slot_tests(key, unit, source):
    original = cm.canonical_unit(unit)
    slots = list(cm.SLOT.finditer(source))
    require(len(slots) >= 2, "Fixture too small")
    first, last = slots[0], slots[-1]
    ref = re.search(r"\]\(osis:[^)]+\)", source)
    require(ref is not None, "Reference-dense fixture required")
    def replace_match(m, text):
        return source[:m.start()] + text + source[m.end():]
    def value(m, text):
        return source[:m.start(2)] + text + source[m.end(2):]
    cases = {
        "missing": replace_match(last, ""),
        "duplicate": replace_match(last, last[0] + last[0]),
        "reordered": source[:first.start()] + last[0] + source[first.end():last.start()] + first[0] + source[last.end():],
        "changed_reference": source[:ref.start()] + "](osis:Gen.1.1)" + source[ref.end():],
        "empty": value(last, " "),
        "raw_markup": value(last, "<tag>text</tag>"),
        "unknown_entity": value(last, "&notanentity;"),
        "noncanonical_entity": value(last, "&#65;"),
        "nested_marker": value(last, "&lt;!--s:9999--&gt;"),
        "invalid_xml_character": value(last, "\x01"),
        "late_failure_is_atomic": value(last, "") .replace(first[0], first[0].replace(first[2], "EDITED BEFORE LATE FAILURE"), 1),
    }
    for name, bad in cases.items():
        try:
            cm.apply(key, unit, bad)
        except ValueError:
            require(cm.canonical_unit(unit) == original, f"Partial mutation after {name}")
        else:
            raise ValueError(f"Bad slot edit accepted: {name}")
    good = value(first, "French &amp; text &lt;literal&gt;")
    cm.apply(key, unit, good)
    require("French & text <literal>" in "".join(unit.itertext()), "Escaped text did not propagate")
    cm.apply(key, unit, source)
    require(cm.canonical_unit(unit) == original, "Restoration failed")
    return sorted(cases) + ["valid_xml_escape_roundtrip"]

def raw_frames(path, markers):
    out = {}
    with path.open("rb") as f:
        while True:
            line = f.readline()
            require(bool(line), "Missing native summary")
            fields = line.rstrip(b"\n").decode("ascii").split("\t")
            if fields[0] == "S":
                require(int(fields[1]) == len(out) and not f.read(1), "Native framing mismatch")
                return out
            require(len(fields) == 3, "Bad native header")
            kind, key, length = fields
            length = int(length)
            require(0 <= length <= 2 * 1024 * 1024, "Bad native frame length")
            data = f.read(length)
            require(len(data) == length and (kind,key) not in out, "Truncated/duplicate frame")
            out[kind,key] = (sha(data), [k for k,m in markers.items() if m in data])

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    args = parser.parse_args()
    edition = "en/classic"
    path, pin, version = cm.PINS[edition]
    root = cm.load(ROOT / path, pin)
    units = cm.chapters(root)
    rows, stats = chapter_inventory(root, units, edition, args.cache)
    plan = json.loads((ROOT / "pilots/translation-fr/PILOT_PLAN.json").read_text())
    require(plan["source_sha256"] == pin, "Unpinned pilot source")
    cases = plan["cases"]
    keys = [r["chapter"] for r in cases]
    require(len(keys) == len(set(keys)) and all(k in units for k in keys), "Invalid pilot inventory")
    originals = {}
    reports = []
    markers = {}
    original_c14n = sha(etree.tostring(root, method="c14n", with_comments=True))
    short_key = keys[0]
    controls = slot_tests(short_key, units[short_key], (ROOT / "editions" / edition / (short_key+".md")).read_text())
    long_key = stats["longest_chapters"][0]["chapter"]
    long_controls = slot_tests(long_key, units[long_key], (ROOT / "editions" / edition / (long_key+".md")).read_text())
    try:
        cm.load(ROOT / path, "0"*64)
    except ValueError:
        controls.append("source_hash_drift")
    else:
        raise ValueError("Source drift accepted")
    before = {k: sha(cm.canonical_unit(u)) for k,u in units.items()}
    for case in cases:
        key = case["chapter"]
        source = (ROOT / "editions" / edition / (key+".md")).read_text()
        originals[key] = source
        editorial = json.loads((ROOT / case["review_receipt"]).read_text())
        require(editorial["same_editor_review"] == "complete" and editorial["independent_editorial_review"] is False, f"{key}: pilot review missing or misclassified")
        source_slots = list(cm.SLOT.finditer(source))
        if case["format"] == "full-markdown":
            target = (ROOT / case["manuscript"]).read_text()
            selected = set(range(1, len(source_slots)+1))
            require(editorial["translation_pass"]=="complete", f"{key}: incomplete translation")
        elif case["format"] == "selected-slots":
            require(editorial["chapter_complete"] is False and editorial["source_markdown_sha256"] == sha(source.encode()), "Partial unit source drift")
            records = editorial["segments"]
            expected_slots = [i for r in editorial["unit_ranges"] for i in range(r["first_slot"],r["last_slot"]+1)]
            require([r["slot"] for r in records] == expected_slots and len(expected_slots) == len(set(expected_slots)), "Partial unit inventory differs")
            selected = set(expected_slots)
            require(selected and selected < set(range(1,len(source_slots)+1)), "Invalid partial unit")
            replacements = {r["slot"]: r for r in records}
            def replace(m):
                n = int(m[1])
                if n not in replacements:
                    return m[0]
                r = replacements[n]
                require(r["source"] == m[2], f"Selected slot source differs: {key}/{n}")
                return "<!--s:"+m[1]+"-->"+r["target"]+"<!--/s:"+m[1]+"-->"
            target = cm.SLOT.sub(replace, source)
        else:
            raise ValueError("Unknown pilot format")
        target_slots = list(cm.SLOT.finditer(target))
        require(len(target_slots)==len(source_slots) and cm.skeleton(source)==cm.skeleton(target), "Pilot structural mismatch")
        require(all(a[2]==b[2] for a,b in zip(source_slots,target_slots) if int(a[1]) not in selected), "Unselected slot changed")
        cm.apply(key, units[key], target)
        require(cm.project(key, units[key])[0] == target, "Translated projection mismatch")
        markers[key] = case["native_marker"].encode("utf-8")
        reports.append({"chapter":key,"chapter_complete":case["format"]=="full-markdown","slots_reviewed":len(selected),
                        "source_words":count_words([html.unescape(m[2]) for m in source_slots if int(m[1]) in selected]),
                        "target_words":count_words([html.unescape(m[2]) for m in target_slots if int(m[1]) in selected]),
                        "full_chapter_reference_occurrences":len(re.findall(r"\]\(osis:",source)),
                        "reference_destinations_unchanged":True,
                        "source_markdown_sha256":sha(source.encode()),"target_projection_sha256":sha(target.encode()),
                        "same_editor_review":True,"independent_review":False})
    after = {k: sha(cm.canonical_unit(u)) for k,u in units.items()}
    require(set(k for k in before if before[k] != after[k]) == set(keys), "Chapter isolation failed")
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        candidate = temp / "mixed-language-pilot.osis.xml"
        candidate.write_bytes(etree.tostring(root, encoding="UTF-8", xml_declaration=True))
        parsed = cm.load(candidate, sha(candidate.read_bytes()))
        require(etree.tostring(parsed, method="c14n", with_comments=True) == etree.tostring(root, method="c14n", with_comments=True), "Pilot serialization mismatch")
        # Undo and compare entire original document including all non-chapter text.
        for key in keys:
            cm.apply(key, units[key], originals[key])
        require(sha(etree.tostring(root, method="c14n", with_comments=True)) == original_c14n, "Original restoration differs")
        published = temp / "published"
        proof = json.loads((ROOT / "modules/mhc/RELEASE_ARTIFACT_PROOF.json").read_text())
        retrieve(ROOT / "config/release-plans/mhc-1.0.0.json", published, proof["member_sha256"])
        (temp / "isolated-home").mkdir()
        raw, index = temp/"raw", temp/"index"
        for name, out in [("sword_native_commentary_raw_corpus.cpp",raw),("sword_native_commentary_index.cpp",index)]:
            subprocess.run(["g++","-std=c++17","-O2","-I/usr/include/sword",str(native.HELPERS/name),"-o",str(out),"-lsword"],check=True)
        built = temp / "pilot"
        native.compile_module(candidate, built, temp, published)
        a = native.inspect(published, temp, raw, index)
        b = native.inspect(built, temp, raw, index)
        require(a["index_sha256"] == b["index_sha256"] and a["links_sha256"] == b["links_sha256"], "Native key/link drift")
        ra, rb = raw_frames(temp/"published.raw", markers), raw_frames(temp/"pilot.raw", markers)
        require(set(ra) == set(rb), "Native keys differ")
        changes = [k for k in ra if ra[k][0] != rb[k][0]]
        allowed = {tuple(k) for case in cases for k in case["allowed_changed_native_keys"]}
        require(changes and set(changes) <= allowed, f"Unexpected native changes: {[k for k in changes if k not in allowed][:20]}")
        for case in cases:
            key=case["chapter"]
            permitted={tuple(k) for k in case["allowed_changed_native_keys"]}
            require(any(k in permitted and key in rb[k][1] for k in changes), f"French pilot not visible: {key}")
        native_result = {"keys": len(ra), "changed_keys": [list(k) for k in changes],
                         "unchanged_keys": len(ra)-len(changes), "index_and_adjacent_links_equal": True,
                         "all_pilot_markers_reach_native_module": True, "publication": False}
    receipt = {"schema": 2, "source_sha256": pin, "corpus": stats, "chapter_inventory": rows,
               "pilot": {"units":reports,"complete_chapters":sum(r["chapter_complete"] for r in reports),
                         "partial_chapters":sum(not r["chapter_complete"] for r in reports),
                         "source_words":sum(r["source_words"] for r in reports),
                         "target_words":sum(r["target_words"] for r in reports),
                         "reviewed_slots":sum(r["slots_reviewed"] for r in reports),
                         "full_xml_restoration_identical":True,"native":native_result},
               "negative_controls":controls,"long_chapter_controls":{"chapter":long_key,"checks":long_controls},
               "production_translation":False,"publication":False}
    args.receipt.write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps({k:v for k,v in receipt.items() if k != "chapter_inventory"}, indent=2))

if __name__ == "__main__":
    main()
