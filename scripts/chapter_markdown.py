#!/usr/bin/env python3
"""Lossless chapter Markdown text-slot projection of maintained OSIS editions.

Markdown is the editable manuscript; frozen XML supplies structural context.
No translation, editorial approval, or release is implied by a round trip.
"""
import argparse
import hashlib
import html
import json
from pathlib import Path
import re
from lxml import etree
from dataclasses import dataclass

ROOT = Path(__file__).resolve().parents[1]
OSIS = "{http://www.bibletechnologies.net/2003/OSIS/namespace}"
KEY = re.compile(r"[1-4]?[A-Za-z][A-Za-z0-9]*\.[1-9][0-9]*")
SLOT = re.compile(r"<!--s:(\d{4,})-->(.*?)<!--/s:\1-->", re.S)
PINS = {
    "en/classic": ("sources/cleaned/mhc.osis.xml", "069d18e5be5839e3082fbdd33280802c5287b0d5be2703cb0494f4c29f1f4749", "1.0.0"),
}
def digest(data):
    return hashlib.sha256(data).hexdigest()

def load(path, sha):
    raw = Path(path).read_bytes()
    if digest(raw) != sha:
        raise ValueError(f"Unpinned template: {path}")
    tree = etree.fromstring(raw, etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False))
    if tree.getroottree().docinfo.doctype or any(isinstance(n, etree._Entity) for n in tree.iter()):
        raise ValueError("Unexpected DTD/entity")
    return tree

@dataclass(frozen=True)
class MilestoneChapter:
    events: tuple

    def itertext(self):
        for node, kind in self.events:
            if kind in ("text", "tail"):
                value = getattr(node, kind)
                if value:
                    yield value

def events(root):
    """Document-order events, including tails and non-element nodes."""
    yield root, "open"
    if isinstance(root.tag, str):
        yield root, "text"
        for child in root:
            yield from events(child)
            yield child, "tail"
    yield root, "close"

def canonical_unit(unit):
    if not isinstance(unit, MilestoneChapter):
        return etree.tostring(unit, method="c14n", with_comments=True)
    values = []
    for node, kind in unit.events:
        if kind in ("text", "tail"):
            values.append((kind, getattr(node, kind)))
        elif isinstance(node.tag, str):
            values.append((kind, node.tag, sorted(node.attrib.items()), sorted((str(k),v) for k,v in node.nsmap.items())))
        else:
            values.append((kind, etree.tostring(node, encoding="unicode", with_tail=False)))
    return json.dumps(values, ensure_ascii=False).encode("utf-8")

def chapters(root):
    result = {}
    containers = set()
    active = None
    active_events = []
    for n, kind in events(root):
        is_chapter = n.tag == OSIS + "chapter" or (n.tag == OSIS + "div" and n.get("type") == "chapter")
        if kind == "open" and is_chapter:
            sid, eid = n.get("sID"), n.get("eID")
            if sid and not eid:
                if active is not None or not KEY.fullmatch(sid) or sid in result or n.get("osisID", sid) != sid or any(a in containers for a in n.iterancestors()):
                    raise ValueError(f"Invalid or nested chapter start {sid}")
                active = sid
                active_events = []
            elif eid and not sid:
                if active != eid:
                    raise ValueError(f"Unpaired chapter milestone {eid}")
            elif sid or eid:
                raise ValueError("Both chapter milestone attributes present")
            else:
                key = n.get("osisID", "")
                if active is not None or not KEY.fullmatch(key) or key in result or any(a in containers for a in n.iterancestors()):
                    raise ValueError(f"Invalid chapter {key}")
                result[key] = n
                containers.add(n)
        if active is not None:
            active_events.append((n, kind))
            if kind == "close" and is_chapter and n.get("eID"):
                result[active] = MilestoneChapter(tuple(active_events))
                active = None
                active_events = []
    if active is not None or len(result) != 1189:
        raise ValueError(f"Unexpected chapter count or unclosed milestone: {len(result)}")
    return result

def project(key, root):
    """Emit every nonblank text/tail in document order. Immutable Markdown
    context shows headings, ranges and references; comments identify slots.
    Whitespace-only XML slots remain in the pinned template.
    """
    parts, slots = [f"# {key}\n\n"], []
    def add(owner, attr):
        value = getattr(owner, attr)
        if value is None or not value.strip():
            if value:
                parts.append(value)
            return
        i = len(slots) + 1
        slots.append((owner, attr, value))
        # HTML-escape text, not the structural markers.
        parts.append(f"<!--s:{i:04d}-->{html.escape(value, quote=False)}<!--/s:{i:04d}-->")
    def decorate(n, top=False):
        if not isinstance(n.tag, str):
            return "", ""
        tag = etree.QName(n).localname
        ref = n.get("annotateRef") or n.get("osisID") or ""
        prefix = suffix = ""
        if tag == "title":
            prefix, suffix = "\n\n### ", "\n\n"
        elif tag in ("p", "lg", "l", "list", "item", "table", "row", "cell"):
            prefix, suffix = "\n\n", "\n\n"
        elif tag == "div" and not top:
            if n.get("eID"):
                suffix = "\n\n"
            elif ref:
                prefix = "\n\n#### " + html.escape(ref, quote=False) + "\n\n"
            else:
                prefix = "\n\n"
            suffix = "\n\n"
        elif tag == "reference":
            dest = n.get("osisRef", "")
            prefix, suffix = "[", f"](osis:{dest})" if dest else "]"
        elif tag == "note":
            prefix, suffix = "\n\n> **Note:** ", "\n\n"
        elif tag in ("hi", "emphasis"):
            marker = "**" if n.get("type") in ("bold", "b") else "*"
            prefix = suffix = marker
        elif tag in ("lb", "milestone"):
            suffix = "\n" if tag == "lb" or n.get("type") == "line" else ""
        return prefix, suffix
    def visit(n, top=False):
        if not isinstance(n.tag, str):
            return
        prefix, suffix = decorate(n, top)
        parts.append(prefix)
        add(n, "text")
        for child in n:
            visit(child)
            add(child, "tail")
        parts.append(suffix)
    if isinstance(root, MilestoneChapter):
        for n, kind in root.events:
            if kind in ("text", "tail"):
                add(n, kind)
            elif kind == "open":
                parts.append(decorate(n)[0])
            elif kind == "close":
                parts.append(decorate(n)[1])
    else:
        visit(root, True)
    return "".join(parts) + "\n", slots

def skeleton(text):
    return SLOT.sub(lambda m: "<!--s:"+m[1]+"--><!--/s:"+m[1]+"-->", text)

def apply(key, node, text, require_identity=False):
    expected, slots = project(key, node)
    matches = list(SLOT.finditer(text))
    if skeleton(text) != skeleton(expected) or len(matches) != len(slots):
        raise ValueError(f"{key}: changed slot order, section context, or protected markup")
    replacements = []
    for idx, (match, (owner, attr, original)) in enumerate(zip(matches, slots), 1):
        if int(match[1]) != idx:
            raise ValueError(f"{key}: missing/duplicate slot")
        raw = match[2]
        value = html.unescape(raw)
        if (not value.strip() or "<!--s:" in value or "<!--/s:" in value
                or html.escape(value, quote=False) != raw):
            raise ValueError(f"{key}: empty, nested, or noncanonical escaped slot {idx}")
        if any(not (ord(c) in (9,10,13) or 0x20 <= ord(c) <= 0xd7ff
                    or 0xe000 <= ord(c) <= 0xfffd or 0x10000 <= ord(c) <= 0x10ffff)
               for c in value):
            raise ValueError(f"{key}: invalid XML character in slot {idx}")
        if require_identity and value != original:
            raise ValueError(f"{key}: source round-trip differs at slot {idx}")
        replacements.append((owner, attr, value))
    # Fail before touching any XML slot if any later slot is invalid.
    for owner, attr, value in replacements:
        setattr(owner, attr, value)
    return len(slots)

def outside_inventory(root, chapter_nodes):
    covered = set()
    for unit in chapter_nodes:
        ev = unit.events if isinstance(unit, MilestoneChapter) else events(unit)
        for node, kind in ev:
            if kind in ("text", "tail"):
                covered.add((node, kind))
    result = []
    for node, kind in events(root):
        if kind not in ("text", "tail") or (node, kind) in covered:
            continue
        value = getattr(node, kind)
        if value and value.strip():
            result.append({"xpath": root.getroottree().getpath(node), "slot": kind,
                           "sha256": digest(value.encode("utf-8")), "characters": len(value)})
    return result

def export_all():
    inventory = {}
    chapter_order = None
    for edition, (path, sha, version) in PINS.items():
        root = load(ROOT / path, sha)
        before = etree.tostring(root, method="c14n")
        units = chapters(root)
        if chapter_order is not None and list(units) != chapter_order:
            raise ValueError("Edition chapter inventory/order mismatch")
        chapter_order = list(units)
        dest = ROOT / "editions" / edition
        dest.mkdir(parents=True, exist_ok=True)
        if set(p.stem for p in dest.glob("*.md")) - set(units):
            raise ValueError(f"Unexpected manuscripts in {edition}")
        records = []
        outside = outside_inventory(root, list(units.values()))
        for key, node in units.items():
            text, slots = project(key, node)
            p = dest / (key + ".md")
            data = text.encode("utf-8")
            if p.exists() and p.read_bytes() != data:
                raise ValueError(f"Refusing to overwrite edited manuscript {p}")
            p.write_bytes(data)
            count = apply(key, node, p.read_text(encoding="utf-8"), require_identity=True)
            records.append({"chapter": key, "slots": count, "sha256": digest(data)})
        if etree.tostring(root, method="c14n") != before:
            raise ValueError(f"Full XML round-trip differs: {edition}")
        inventory[edition] = {"version": version, "template": path, "template_sha256": sha,
                              "chapters": records, "outside_chapter_text": outside,
                              "roundtrip": "exact parsed XML content, attributes, order and structure; not byte reserialization",
                              "editorial_reaudit": False}
    dest = ROOT / "migration" / "MARKDOWN_RECEIPT.json"
    dest.write_text(json.dumps({"schema": 1, "editions": inventory}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({edition: {"chapters": len(v["chapters"]), "slots": sum(x["slots"] for x in v["chapters"]), "outside_chapter_slots": len(v["outside_chapter_text"])} for edition,v in inventory.items()}))

def reconstruct(args):
    # Existing or independently reviewed target-language template only.
    root = load(args.template, args.template_sha)
    units = chapters(root)
    files = {p.stem:p for p in Path(args.manuscripts).glob("*.md")}
    if set(files) != set(units):
        raise ValueError("Incomplete or unexpected manuscript inventory")
    for key,node in units.items():
        apply(key,node,files[key].read_text(encoding="utf-8"))
    if args.output:
        ledger = json.loads(Path(args.review_ledger).read_text(encoding="utf-8")) if args.review_ledger else {}
        expected = {key:digest(p.read_bytes()) for key,p in files.items()}
        if (ledger.get("template_sha256") != args.template_sha
                or ledger.get("reviewed_manuscript_sha256") != expected
                or ledger.get("outside_chapter_text_and_header_reviewed") is not True):
            raise ValueError("All chapter hashes and explicit header/non-chapter review required before generating OSIS")
        with Path(args.output).open("xb") as f:
            f.write(etree.tostring(root, encoding="UTF-8", xml_declaration=True))
    print(json.dumps({"chapters":len(units), "structural_check":True, "candidate_written":bool(args.output), "semantic_certification":False, "publication":False}))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("export")
    r = sub.add_parser("reconstruct")
    r.add_argument("--template", required=True)
    r.add_argument("--template-sha", required=True)
    r.add_argument("--manuscripts", required=True)
    r.add_argument("--review-ledger")
    r.add_argument("--output")
    args = parser.parse_args()
    if args.command == "export":
        export_all()
    else:
        reconstruct(args)
