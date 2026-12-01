#!/usr/bin/env python3
"""Read-only check of source layout, editorial baseline and live distribution."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://icfmp.github.io/Bible-Resources/"
def read(path):
    return json.loads((ROOT / path).read_text())
def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()
def require(ok, message):
    if not ok:
        raise ValueError(message)
def local_paths(value):
    if isinstance(value, dict):
        for v in value.values():
            yield from local_paths(v)
    elif isinstance(value, list):
        for v in value:
            yield from local_paths(v)
    elif isinstance(value, str) and value.startswith(("sources/", "modules/", "editions/", "config/", "docs/", "scripts/", "migration/", "witnesses/", "archive/")):
        yield value
def download(url, path):
    subprocess.run(["curl", "--fail", "--location", "--proto", "=https",
                    "--retry", "2", "--max-time", "180", url, "-o", str(path)], check=True)
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    tree = ast.parse((ROOT / "scripts/chapter_markdown.py").read_text())
    pins, = [ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
             and any(isinstance(t, ast.Name) and t.id == "PINS" for t in n.targets)]
    baseline = read("migration/MARKDOWN_RECEIPT.json")["editions"]
    require(set(pins) == set(baseline), "Edition inventory mismatch")
    masters = set()
    editions = []
    for edition, (path, expected, version) in pins.items():
        p = ROOT / path
        require(p.parent in (ROOT / "sources/cleaned", ROOT / "sources/derived"), f"Misplaced master: {path}")
        require(sha(p) == expected, f"Source hash mismatch: {path}")
        require(path not in masters, f"Duplicate master: {path}")
        masters.add(path)
        row = baseline[edition]
        require(row["template"] == path and row["template_sha256"] == expected and row["version"] == version, f"Stale editorial pin: {edition}")
        expected_chapters = {r["chapter"]: r["sha256"] for r in row["chapters"]}
        actual = {f.stem: sha(f) for f in (ROOT / "editions" / edition).glob("*.md")}
        require(len(expected_chapters) == len(row["chapters"]) == 1189 and actual == expected_chapters, f"Published chapter baseline mismatch: {edition}")
        editions.append({"edition": edition, "master": path, "sha256": expected, "chapters": len(actual)})
    for name in ("cleaned", "derived"):
        require((ROOT / "sources" / name).is_dir(), f"Missing source directory: {name}")
    actual_masters = {p.relative_to(ROOT).as_posix() for name in ("cleaned", "derived") for p in (ROOT / "sources" / name).glob("*.osis.xml")}
    require(actual_masters == masters, "Unexpected current OSIS master")
    require(not any(p.is_dir() for p in (ROOT / "sources/original").iterdir()), "Original sources must be flat")
    require(not list((ROOT / "editions").glob("**/editorial/manuscripts/*.xml")), "Retired XML manuscripts returned")
    require(not list((ROOT / "modules").glob("*/payload")), "Duplicate compiled payload returned")
    require(not (ROOT / "sources/cleaned/commentaries").exists(), "Legacy source hierarchy returned")
    path_count = 0
    for p in sorted((ROOT / "config").rglob("*.json")):
        for path in local_paths(json.loads(p.read_text())):
            require((ROOT / path).exists(), f"Unresolved config path in {p}: {path}")
            path_count += 1
    provenance = read("sources/original/PROVENANCE.json")
    original = provenance.get("original_file")
    if original:
        require(sha(ROOT / "sources/original" / original) == provenance["original_sha256"], "Original source hash mismatch")
    plans = [json.loads(p.read_text()) for p in sorted((ROOT / "config/release-plans").glob("*.json"))]
    require(bool(plans), "No published release plans")
    dist = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        download(BASE + "catalog/v1/catalog.json", tmp / "catalog.json")
        catalog = json.loads((tmp / "catalog.json").read_text())
        for plan in plans:
            rows = [r for r in catalog["modules"] if r["id"] == plan["module_id"]]
            require(len(rows) == 1, f"Catalogue identity missing or duplicated: {plan['module_id']}")
            r = rows[0]
            d = r["download"]
            require(r["version"] == plan["version"] and r["sword_id"] == plan["sword_id"] and d["sha256"] == plan["package_sha256"] and d["size_bytes"] == plan["package_size_bytes"], f"Catalogue pin mismatch: {plan['module_id']}")
            require(d["url"].startswith(BASE + "sword/packages/"), "Unexpected catalogue package URL")
            dest = tmp / plan["zip_name"]
            download(d["url"], dest)
            require(dest.stat().st_size == d["size_bytes"] and sha(dest) == d["sha256"], f"Live catalogue package differs: {plan['module_id']}")
            dist.append({"id": r["id"], "sword_id": r["sword_id"], "version": r["version"], "url": d["url"], "sha256": d["sha256"], "bytes": d["size_bytes"]})
    receipt = {"schema": 1, "editions": editions, "resolved_config_paths": path_count, "original_file_hash_verified": bool(original), "live_catalogue_packages": dist, "publication": False}
    args.receipt.write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))
if __name__ == "__main__":
    main()
