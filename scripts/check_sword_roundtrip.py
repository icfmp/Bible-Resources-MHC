#!/usr/bin/env python3
"""Read-only MHC baseline: committed Markdown -> OSIS -> SWORD -> native comparison."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from lxml import etree

import chapter_markdown as cm
from retrieve_release_payload import retrieve

ROOT = cm.ROOT
HELPERS = ROOT / "archive/shared-toolchain/scripts"
SOURCE, PIN, VERSION = cm.PINS["en/classic"]
SOURCE = ROOT / SOURCE
MANUSCRIPTS = ROOT / "editions/en/classic"
RELEASE_PLAN = ROOT / "config/release-plans/mhc-1.0.0.json"

def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def execute(args, output, env=None, timeout=300):
    with open(output, "wb") as f:
        subprocess.run(args, stdout=f, stderr=subprocess.PIPE, env=env, check=True, timeout=timeout)

def compile_module(src, root, work, published):
    data = root / "modules/comments/zcom4/mhc"
    data.mkdir(parents=True)
    (root / "mods.d").mkdir()
    shutil.copyfile(published / "mods.d/mhc.conf", root / "mods.d/mhc.conf")
    execute(["osis2mod", str(data), str(src), "-C", "-z", "z", "-s", "4", "-b", "3", "-v", "KJV", "-N"], work / (root.name + ".compiler.log"))

def inspect(root, work, raw, index):
    env = dict(os.environ, SWORD_PATH=str(root), HOME=str(work / "isolated-home"))
    report = {}
    for kind, args in [("raw", [raw, "MHC"]), ("index", [index, "MHC"]), ("links", [index, "MHC", "--adjacent-links"])]:
        path = work / (root.name + "." + kind)
        execute([str(x) for x in args], path, env=env)
        report[kind + "_sha256"] = sha(path)
        if kind != "raw":
            lines = path.read_text().splitlines()
            report[kind + "_summary"] = lines[-1]
            if kind == "index":
                report["engine"] = lines[0]
    report["member_sha256"] = {str(p.relative_to(root)):sha(p) for p in sorted(root.rglob("*")) if p.is_file()}
    return report

def main():
    receipt = Path(sys.argv[1])
    history = json.loads((ROOT / "migration/MARKDOWN_RECEIPT.json").read_text())["editions"]["en/classic"]
    expected = {r["chapter"]:r["sha256"] for r in history["chapters"]}
    actual = {p.stem:sha(p) for p in MANUSCRIPTS.glob("*.md")}
    assert history["template_sha256"] == PIN and expected == actual
    proof = json.loads((ROOT / "modules/mhc/RELEASE_ARTIFACT_PROOF.json").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        published = tmp / "published"
        retrieve(RELEASE_PLAN, published, proof["member_sha256"])
        (tmp / "isolated-home").mkdir()
        ledger = tmp / "ledger.json"
        ledger.write_text(json.dumps({"template_sha256":PIN,"reviewed_manuscript_sha256":expected,"outside_chapter_text_and_header_reviewed":True,"scope":"test-only replay of published edition"}))
        rebuilt = tmp / "reconstructed.osis.xml"
        subprocess.run([sys.executable,str(ROOT/"scripts/chapter_markdown.py"),"reconstruct","--template",str(SOURCE),"--template-sha",PIN,"--manuscripts",str(MANUSCRIPTS),"--review-ledger",str(ledger),"--output",str(rebuilt)],check=True)
        a = etree.tostring(cm.load(SOURCE,PIN),method="c14n",with_comments=True)
        b = etree.tostring(cm.load(rebuilt,sha(rebuilt)),method="c14n",with_comments=True)
        assert a == b
        del a,b
        raw,index=tmp/"native-raw",tmp/"native-index"
        for name,out in [("sword_native_commentary_raw_corpus.cpp",raw),("sword_native_commentary_index.cpp",index)]:
            subprocess.run(["g++","-std=c++17","-O2","-I/usr/include/sword",str(HELPERS/name),"-o",str(out),"-lsword"],check=True)
        regenerated = tmp / "regenerated"
        baseline = tmp / "baseline"
        compile_module(rebuilt,regenerated,tmp,published)
        compile_module(SOURCE,baseline,tmp,published)
        reports = {k:inspect(p,tmp,raw,index) for k,p in [("published",published),("compiled_original",baseline),("compiled_markdown",regenerated)]}
        checks = {}
        for kind in ("raw","index","links","member"):
            key = kind+"_sha256"
            checks[kind] = {"markdown_vs_original":reports["compiled_markdown"][key]==reports["compiled_original"][key],"markdown_vs_published":reports["compiled_markdown"][key]==reports["published"][key]}
        # The complete native framing includes every occupied numbered,
        # introductory and opaque TOP key and its exact raw bytes.
        result = {"version":VERSION,"chapters":len(actual),"source_sha256":PIN,"reconstructed_sha256":sha(rebuilt),"canonical_xml_identical":True,"compiler_flags":["-C","-z","z","-s","4","-b","3","-v","KJV","-N"],"checks":checks,"reports":reports,"publication":False,"reader_gui_tested":False}
        receipt.parent.mkdir(parents=True,exist_ok=True)
        receipt.write_text(json.dumps(result,indent=2)+"\n")
        print(json.dumps(result,indent=2),flush=True)
        if not all(checks[k]["markdown_vs_original"] and checks[k]["markdown_vs_published"] for k in ("raw","index","links")):
            raise SystemExit("Native regression detected; inspect report before accepting.")

if __name__=="__main__":
    main()
