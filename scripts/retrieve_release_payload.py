#!/usr/bin/env python3
"""Retrieve pinned published SWORD ZIPs and verify their exact payload members."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import stat
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
CENTRAL = "https://github.com/icfmp/Bible-Resources/releases/download"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def retrieve(plan_path, dest, expected_members=None):
    plan = json.loads(Path(plan_path).read_text())
    url = f"{CENTRAL}/{plan['tag']}/{plan['zip_name']}"
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        package = Path(tmp) / "package.zip"
        subprocess.run(["curl", "--fail", "--location", "--retry", "2",
                        "--connect-timeout", "20", "--max-time", "180",
                        url, "-o", str(package)], check=True)
        data = package.read_bytes()
        if len(data) != plan["package_size_bytes"] or sha(data) != plan["package_sha256"]:
            raise ValueError(f"Published archive differs from release plan: {url}")
        with zipfile.ZipFile(package) as z:
            seen = set()
            members = {}
            for entry in z.infolist():
                if entry.is_dir():
                    continue
                name = entry.filename
                p = PurePosixPath(name)
                mode = entry.external_attr >> 16
                if (p.is_absolute() or ".." in p.parts or "\\" in name
                        or str(p) != name or name in seen or stat.S_ISLNK(mode)):
                    raise ValueError(f"Unsafe or duplicate ZIP member: {name}")
                seen.add(name)
                if not p.parts or p.parts[0] not in ("mods.d", "modules"):
                    raise ValueError(f"Unexpected package member: {name}")
                members[name] = sha(z.read(entry))
            if expected_members is not None and members != expected_members:
                raise ValueError(f"Published payload members differ: {plan['tag']}")
            for name in sorted(members):
                target = dest.joinpath(*PurePosixPath(name).parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(z.read(name))
    return {"tag": plan["tag"], "sword_id": plan["sword_id"],
            "version": plan["version"], "url": url,
            "package_sha256": plan["package_sha256"],
            "package_size_bytes": plan["package_size_bytes"],
            "member_sha256": members}

def check_all(receipt):
    baseline = json.loads((ROOT / "migration/RELEASE_PAYLOAD_RECEIPT.json").read_text())
    pinned = {r["tag"]: r for r in baseline["records"]}
    records = []
    with tempfile.TemporaryDirectory() as tmp:
        for path in sorted((ROOT / "config/release-plans").glob("*.json")):
            plan = json.loads(path.read_text())
            pin = pinned[plan["tag"]]
            if (not pin["local_members_equal"] or
                    plan["package_sha256"] != pin["package_sha256"] or
                    plan["package_size_bytes"] != pin["package_size_bytes"]):
                raise ValueError(f"Release plan differs from verified baseline: {plan['tag']}")
            local = (ROOT / plan["editorial_path"]).parent / "payload"
            if local.exists():
                expected = {p.relative_to(local).as_posix(): sha(p.read_bytes())
                            for p in sorted(local.rglob("*")) if p.is_file()}
                if expected != pin["member_sha256"]:
                    raise ValueError(f"Local payload differs: {local}")
            r = retrieve(path, Path(tmp) / plan["tag"], pin["member_sha256"])
            r["release_plan"] = path.relative_to(ROOT).as_posix()
            r["verified_baseline_members_equal"] = True
            records.append(r)
    if not records or {r["tag"] for r in records} != set(pinned):
        raise ValueError("Release plan inventory differs from verified baseline")
    result = {"schema": 1, "records": records, "publication": False}
    Path(receipt).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipt", required=True)
    check_all(p.parse_args().receipt)
