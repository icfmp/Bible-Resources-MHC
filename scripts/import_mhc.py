#!/usr/bin/env python3
"""One-time byte-exact import of MHC source and historical evidence."""
import hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
UP=Path(sys.argv[1])
PINS={"published":"3740be892e52bd285768d3f7ea9c885701e6853e","historical":"7164e5ceb3bb43d10f449de76bde63866669b7ef"}
def git(*a):return subprocess.check_output(["git","-C",str(UP),*a])
records=[]
for kind,ref in PINS.items():
    for line in git("ls-tree","-r","-z",ref).split(b"\0"):
        if not line:continue
        meta,raw=line.split(b"\t",1)
        mode,typ,oid=meta.decode().split()
        path=raw.decode()
        if typ!="blob":continue
        dest=None
        if kind=="published":
            if path=="COPYING" or (path.startswith(("sources/","modules/","config/")) and ("mhc-crosswire" in path or "/mhc-1.0.0.json" in path)):
                dest=path
            elif path.startswith(("scripts/","tests/","docs/")) and ("commentary" in path.lower() or "sword_native" in path.lower()) and not any(x in path.lower() for x in ("mhcc","hmcc")):
                dest="archive/shared-toolchain/"+path
        elif path.startswith(("docs/evidence/mhc-285/","work/commentaries/mhc-crosswire/")) or path in ("docs/PILOT_SEGOND_MHC.md","docs/releases/MHC-0.1.0.md","docs/releases/MHC-0.1.0-DRAFT.md"):
            dest="archive/historical/"+path
        if not dest:continue
        data=git("cat-file","blob",oid)
        assert hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()==oid
        p=ROOT/dest
        p.parent.mkdir(parents=True,exist_ok=True)
        if p.exists() and p.read_bytes()!=data:raise ValueError(f"Refusing overwrite {dest}")
        p.write_bytes(data)
        if mode=="100755":p.chmod(0o755)
        records.append(dict(commit=ref,source=path,destination=dest,blob=oid,sha256=hashlib.sha256(data).hexdigest(),bytes=len(data)))
for path,sha in [
("sources/original/commentaries/en/mhc-crosswire/mhc.osis.xml","3cf367f00c498a3124b339c00896aaef4ef1196a2d5c310ecb20ea42abd130f6"),
("sources/cleaned/commentaries/en/mhc-crosswire/mhc.osis.xml","069d18e5be5839e3082fbdd33280802c5287b0d5be2703cb0494f4c29f1f4749")]:
    assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==sha
assert len(list((ROOT/"modules/mhc-crosswire/payload").rglob("*.cz?")))==6
for r in records:assert hashlib.sha256((ROOT/r["destination"]).read_bytes()).hexdigest()==r["sha256"]
out=ROOT/"migration"
out.mkdir(exist_ok=True)
(out/"IMPORT_RECEIPT.json").write_text(json.dumps({"pins":PINS,"files":records,"publication":False},indent=2)+"\n")
print(json.dumps({"imported_files":len(records),"bytes":sum(r["bytes"] for r in records),"exact_original_and_cleaned_sha256":True}))
