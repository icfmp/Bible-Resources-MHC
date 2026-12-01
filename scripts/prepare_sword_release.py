#!/usr/bin/env python3
"""Build a native SWORD candidate from a pinned, reviewed OSIS source.

The shared Bible-Resources schema/BRNP gate and native C++ inspectors are reused
at a pinned revision. ZIP serialization follows the existing central build.py.
Baseline mode proves all current release bytes independently. Candidate mode
does not authorize publication or certify editorial/native source parity.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tempfile
import zipfile
from retrieve_release_payload import retrieve

ROOT = Path(__file__).resolve().parents[1]
def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()
def require(ok, message):
    if not ok:
        raise ValueError(message)
def read(path):
    return json.loads(path.read_text())
def safe_file(path, root=ROOT):
    p = root / path
    require(not p.is_symlink() and p.is_file() and p.resolve().is_relative_to(root.resolve()), f"Unsafe or missing input {path}")
    return p
def run(args, out, env=None, timeout=300):
    with out.open("xb") as f:
        subprocess.run([str(x) for x in args], stdout=f, stderr=subprocess.PIPE, check=True, env=env, timeout=timeout)
def conf_values(path):
    identity = None
    d = {}
    for line in path.read_text().splitlines():
        if line.startswith("[") and line.endswith("]"):
            require(identity is None, "Multiple module identities")
            identity = line[1:-1]
        elif "=" in line and not line.startswith(("#",";")):
            key, value = line.split("=", 1)
            if key in ("Version","ModDrv","DataPath","Versification","CompressType","BlockType","SourceType","Lang","Encoding"):
                require(key not in d, f"Duplicate conf field {key}")
                d[key] = value
    require(identity and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,79}", identity), "Invalid native module ID")
    return identity, d
def file_hashes(root):
    return {p.relative_to(root).as_posix(): sha(p) for p in sorted(root.rglob("*")) if p.is_file()}
def inspect(root, identity, raw, index, work, name):
    home = work/"home"
    home.mkdir(exist_ok=True)
    env = dict(os.environ, SWORD_PATH=str(root), HOME=str(home))
    result = {}
    for label, args in [("raw", [raw, identity]), ("index", [index, identity]), ("adjacent_links", [index, identity, "--adjacent-links"])]:
        path = work / f"{name}-{label}"
        run(args, path, env=env)
        result[label+"_sha256"] = sha(path)
        if label != "raw":
            with path.open() as f:
                lines = f.read().splitlines()
            result[label+"_summary"] = lines[-1]
    result["member_sha256"] = file_hashes(root)
    return result
def package(root, dest):
    # Same deterministic format as pinned shared-toolchain scripts/build.py:
    # sorted POSIX paths, 1980 timestamp, ZIP_DEFLATED, regular-file permissions.
    with zipfile.ZipFile(dest, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted((p for p in root.rglob("*") if p.is_file()), key=lambda p:p.relative_to(root).as_posix()):
            rel = p.relative_to(root).as_posix()
            info = zipfile.ZipInfo(rel, (1980,1,1,0,0,0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, p.read_bytes())
    with zipfile.ZipFile(dest) as z:
        require(z.testzip() is None and len(z.namelist()) == len(set(z.namelist())), "Bad generated ZIP")
        require(set(z.namelist()) == set(file_hashes(root)), "Package inventory mismatch")
        for name in z.namelist():
            require(hashlib.sha256(z.read(name)).hexdigest()==sha(root/name), "Package member mismatch")
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--toolchain", type=Path, required=True)
    parser.add_argument("--schema", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("baseline","candidate"), default="baseline")
    parser.add_argument("--edition", help="Build one configured edition; default all")
    args = parser.parse_args()
    toolchain = args.toolchain.resolve()
    config = read(ROOT/"config/standalone-builds.json")
    actual_commit = subprocess.check_output(["git","-C",str(toolchain),"rev-parse","HEAD"],text=True).strip()
    require(actual_commit == config["shared_toolchain_commit"], "Shared toolchain revision drift")
    output = args.output.resolve()
    require(not output.is_relative_to(ROOT), "Candidates must not be written into source tree")
    output.mkdir(parents=True, exist_ok=False)
    builds = config["editions"]
    if args.edition:
        builds = [r for r in builds if r["edition"]==args.edition]
    require(bool(builds), "No matching build")
    historical = {r["tag"]:r for r in read(ROOT/"migration/RELEASE_PAYLOAD_RECEIPT.json")["records"]} if args.mode=="baseline" else {}
    receipts = []
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        raw, index = work/"native-raw", work/"native-index"
        for name,out in [("sword_native_commentary_raw_corpus.cpp",raw),("sword_native_commentary_index.cpp",index)]:
            subprocess.run(["g++","-std=c++17","-O2","-I/usr/include/sword",str(toolchain/"scripts"/name),"-o",str(out),"-lsword"],check=True)
        for build in builds:
            plan_path = safe_file(build["release_plan"])
            plan = read(plan_path)
            source = safe_file(build["source"])
            conf = safe_file(build["conf"])
            require(sha(source)==build["source_sha256"] and sha(conf)==build["conf_sha256"], "Source or configuration hash drift")
            identity, settings = conf_values(conf)
            require(identity==plan["sword_id"] and settings.get("Version")==plan["version"], "Native ID/version mismatch")
            require(settings.get("SourceType")=="OSIS" and settings.get("Encoding")=="UTF-8", "Unsupported source/encoding")
            driver = settings.get("ModDrv")
            require(driver in ("zCom","zCom4") and settings.get("CompressType")=="ZIP" and settings.get("BlockType")=="CHAPTER" and settings.get("Versification")=="KJV", "Unsupported native configuration")
            path = PurePosixPath(settings["DataPath"])
            require(not path.is_absolute() and ".." not in path.parts and path.parts[:2]==("modules","comments"), "Unsafe native DataPath")
            flags = build["compiler_flags"]
            require(isinstance(flags,list) and all(isinstance(x,str) for x in flags), "Invalid compiler profile")
            require(flags in (["-z","z","-b","3"], ["-C","-z","z","-s","4","-b","3","-v","KJV","-N"]), "Unreviewed compiler profile")
            require((driver=="zCom4") == ("-s" in flags), "Driver/compiler mismatch")
            meta = read(safe_file(str(Path(plan["editorial_path"]).parent / "metadata.json")))
            require(meta["id"]==plan["module_id"] and meta["sword_id"]==identity and meta["version"]==plan["version"], "Metadata identity differs")
            tag = plan["tag"]
            require(re.fullmatch(r"[a-z][a-z0-9-]+-\d+\.\d+\.\d+",tag) and plan["zip_name"]==identity+"-"+plan["version"]+".zip", "Invalid plan identity")
            stage = work/tag
            stage.mkdir()
            # Mandatory existing schema and BRNP checks, no new allowlists.
            brnp = output / (tag+"-BRNP.json")
            subprocess.run(["python",str(toolchain/"scripts/check_brnp.py"),str(source),"--kind","commentary","--schema",str(args.schema.resolve()),"--report",str(brnp)],check=True,timeout=300)
            payload = stage/"payload"
            data = payload.joinpath(*path.parts)
            data.mkdir(parents=True)
            (payload/"mods.d").mkdir()
            shutil.copyfile(conf,payload/"mods.d"/(identity.lower()+".conf"))
            run(["osis2mod",data,source,*flags],stage/"compiler.log")
            native = inspect(payload,identity,raw,index,stage,"candidate")
            archive = output / plan["zip_name"]
            package(payload, archive)
            record = {"edition":build["edition"],"tag":tag,"sword_id":identity,"version":plan["version"],
                      "source":build["source"],"source_sha256":sha(source),"compiler_flags":flags,
                      "conf_sha256":sha(conf),"brnp_report_sha256":sha(brnp),
                      "native":native,"package_name":archive.name,"package_sha256":sha(archive),
                      "package_size_bytes":archive.stat().st_size,"publication":False,"owner_release_approval_claimed":False}
            if args.mode=="baseline":
                pin = historical[tag]
                published = stage/"published"
                retrieve(plan_path,published,pin["member_sha256"])
                baseline = inspect(published,identity,raw,index,stage,"published")
                checks = {k:native[k]==baseline[k] for k in ("raw_sha256","index_sha256","adjacent_links_sha256","member_sha256")}
                checks["package_sha256"] = sha(archive)==plan["package_sha256"] and archive.stat().st_size==plan["package_size_bytes"]
                record["baseline_comparison"]=checks
                record["all_baseline_checks_passed"]=all(checks.values())
                receipts.append(record)
            else:
                receipts.append(record)
        result = {"schema":1,"mode":args.mode,"shared_toolchain_commit":actual_commit,"records":receipts,
                  "candidate_only":True,"publication":False}
        (output/"BUILD_RECEIPT.json").write_text(json.dumps(result,indent=2)+"\n")
        print(json.dumps(result,indent=2),flush=True)
        if args.mode=="baseline" and not all(r["all_baseline_checks_passed"] for r in receipts):
            raise SystemExit("Native or ZIP baseline differs; do not approve publication")
if __name__=="__main__":
    main()
