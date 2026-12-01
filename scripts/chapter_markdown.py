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

ROOT = Path(__file__).resolve().parents[1]
OSIS = "{http://www.bibletechnologies.net/2003/OSIS/namespace}"
KEY = re.compile(r"[1-4]?[A-Za-z][A-Za-z0-9]*\.[1-9][0-9]*")
SLOT = re.compile(r"<!--s:(\d{4,})-->(.*?)<!--/s:\1-->", re.S)
PINS = {
    "en/classic": ("sources/cleaned/commentaries/en/mhc-crosswire/mhc.osis.xml", "069d18e5be5839e3082fbdd33280802c5287b0d5be2703cb0494f4c29f1f4749", "1.0.0"),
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

def chapters(root):
    result = {}
    chapter_nodes = set()
    for n in root.iter():
        if n.tag != OSIS + "chapter" and not (n.tag == OSIS + "div" and n.get("type") == "chapter"):
            continue
        if n.get("sID") or n.get("eID"):
            continue
        key = n.get("osisID", "")
        if not KEY.fullmatch(key) or key in result or any(a in chapter_nodes for a in n.iterancestors()):
            raise ValueError(f"Invalid chapter {key}")
        result[key] = n
        chapter_nodes.add(n)
    if len(result) != 1189:
        raise ValueError(f"Unexpected chapter count {len(result)}")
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
    def visit(n, top=False):
        if not isinstance(n.tag, str):
            return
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
        parts.append(prefix)
        add(n, "text")
        for child in n:
            visit(child)
            add(child, "tail")
        parts.append(suffix)
    visit(root, True)
    return "".join(parts) + "\n", slots

def skeleton(text):
    return SLOT.sub(lambda m: "<!--s:"+m[1]+"--><!--/s:"+m[1]+"-->", text)

def apply(key, node, text, require_identity=False):
    expected, slots = project(key, node)
    matches = list(SLOT.finditer(text))
    if skeleton(text) != skeleton(expected) or len(matches) != len(slots):
        raise ValueError(f"{key}: changed slot order, section context, or protected markup")
    for idx, (match, (owner, attr, original)) in enumerate(zip(matches, slots), 1):
        if int(match[1]) != idx:
            raise ValueError(f"{key}: missing/duplicate slot")
        value = html.unescape(match[2])
        if not value.strip() or "<!--s:" in value or "<!--/s:" in value:
            raise ValueError(f"{key}: empty or nested slot {idx}")
        if require_identity and value != original:
            raise ValueError(f"{key}: source round-trip differs at slot {idx}")
        setattr(owner, attr, value)
    return len(slots)

def outside_inventory(root, chapter_nodes):
    ids = set(chapter_nodes)
    result = []
    for node in root.iter():
        if node in ids or any(parent in ids for parent in node.iterancestors()):
            continue
        if not isinstance(node.tag, str):
            continue
        for attr in ("text", "tail"):
            value = getattr(node, attr)
            if value and value.strip():
                result.append({"xpath": root.getroottree().getpath(node), "slot": attr,
                               "sha256": digest(value.encode("utf-8")), "characters": len(value)})
    # Chapter-container tails are outside the chapter itself.
    for node in chapter_nodes:
        if node.tail and node.tail.strip():
            result.append({"xpath": root.getroottree().getpath(node), "slot": "tail",
                           "sha256": digest(node.tail.encode()), "characters": len(node.tail)})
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
