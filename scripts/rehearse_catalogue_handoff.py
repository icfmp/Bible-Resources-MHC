#!/usr/bin/env python3
"""Read-only rehearsal: feed dedicated build artifacts to the existing central preflight.

The central checkout is disposable and pinned. No source, catalogue or release
is changed remotely. Current editions are used as byte-identical test cases;
a future new release must separately pass the actual central intake gate.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()
def load(p):
    return json.loads(p.read_text())
def require(ok, message):
    if not ok:
        raise ValueError(message)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--central",type=Path,required=True)
    p.add_argument("--artifact",type=Path,required=True)
    p.add_argument("--receipt",type=Path,required=True)
    a=p.parse_args()
    central=a.central.resolve()
    require(central!=ROOT and (central/".git").exists(), "Expected disposable central checkout")
    config=load(ROOT/"config/standalone-builds.json")
    commit=subprocess.check_output(["git","-C",str(central),"rev-parse","HEAD"],text=True).strip()
    require(commit==config["shared_toolchain_commit"], "Unexpected central revision")
    retained=load(ROOT/"migration/STANDALONE_BUILD_RECEIPT.json")
    built=load(a.artifact/"BUILD_RECEIPT.json")
    require(all(built[k]==retained[k] for k in ("schema","mode","shared_toolchain_commit","records","candidate_only","publication")), "Artifact differs from verified dedicated build receipt")
    require(built["mode"]=="baseline" and all(r["all_baseline_checks_passed"] for r in built["records"]), "Unverified candidate")
    plans={r["edition"]:r for r in config["editions"]}
    require(len(plans)==len(built["records"]), "Edition inventory mismatch")
    modules=[]
    for r in built["records"]:
        build=plans[r["edition"]]
        plan=load(ROOT/build["release_plan"])
        resource=plan["module_id"]
        require(r["tag"]==plan["tag"] and r["package_sha256"]==plan["package_sha256"],"Release plan mismatch")
        local_meta=ROOT/Path(plan["editorial_path"]).parent/"metadata.json"
        central_meta=central/"modules"/resource/"metadata.json"
        require(local_meta.read_bytes()==central_meta.read_bytes(),"Metadata differs from central baseline")
        meta=load(local_meta)
        central_source=central/"sources/cleaned/commentaries"/meta["language"]/resource
        masters=list(central_source.glob("*.osis.xml"))
        require(len(masters)==1 and sha(masters[0])==r["source_sha256"]==sha(ROOT/build["source"]),"Source identity mismatch")
        archive=a.artifact/r["package_name"]
        require(sha(archive)==r["package_sha256"] and archive.stat().st_size==r["package_size_bytes"],"Handoff ZIP differs")
        payload=central/"modules"/resource/"payload"
        old={f.relative_to(payload).as_posix():sha(f) for f in payload.rglob("*") if f.is_file()}
        expected=r["native"]["member_sha256"]
        require(old==expected,"Central baseline payload differs")
        with zipfile.ZipFile(archive) as z:
            seen={}
            for info in z.infolist():
                name=info.filename; path=PurePosixPath(name)
                require(not info.is_dir() and not path.is_absolute() and ".." not in path.parts and str(path)==name and "\\" not in name and not stat.S_ISLNK(info.external_attr>>16) and name not in seen and name in expected,"Unsafe or unexpected ZIP member")
                raw=z.read(info)
                require(hashlib.sha256(raw).hexdigest()==expected[name],"Member differs from native proof")
                seen[name]=raw
            require(set(seen)==set(expected) and z.testzip() is None,"Incomplete/corrupt ZIP")
        shutil.rmtree(payload)
        for name,raw in seen.items():
            dest=payload.joinpath(*PurePosixPath(name).parts)
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(raw)
        require({f.relative_to(payload).as_posix():sha(f) for f in payload.rglob("*") if f.is_file()}==old,"Handoff changed payload")
        modules.append(resource)
    # This is the existing central production preflight, not a bypass.
    preflight=a.receipt.with_name("CENTRAL_PREFLIGHT.json")
    cmd=[sys.executable,str(central/"scripts/release_preflight.py"),"--root",str(central),"--report",str(preflight)]
    for module in modules:
        cmd.extend(["--module-id",module])
    subprocess.run(cmd,check=True,timeout=600)
    proof=load(preflight)
    require({x["resource_id"] for x in proof["modules"]}==set(modules),"Central preflight incomplete")
    require(proof["public_release_created"] is False and proof["catalogue_changed"] is False,"Unexpected publication")
    result={"schema":1,"central_commit":commit,"dedicated_build_run":retained["verification_run"],"modules":proof["modules"],"central_preflight_sha256":sha(preflight),"source_and_payload_exact":True,"publication":False,"catalogue_cutover":False}
    a.receipt.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
if __name__=="__main__":
    main()
