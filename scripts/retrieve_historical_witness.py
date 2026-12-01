#!/usr/bin/env python3
"""Retrieve pinned historical witnesses from the repository archive, never the source website.

Requires authenticated GitHub CLI access to the unpublished archival release.
An existing local file is reused only after SHA-256 verification.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[1]
def sha(path):
    with open(path,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def load(path):return json.loads((ROOT/path).read_text())
def download(repo,release_id,name,expected,out):
    out.parent.mkdir(parents=True,exist_ok=True)
    if out.exists():
        if sha(out)!=expected:raise ValueError(f"Existing file has wrong hash: {out}")
        return
    pages=json.loads(subprocess.check_output(["gh","api",f"repos/{repo}/releases/{release_id}/assets?per_page=100","--paginate","--slurp"]))
    matches=[a for page in pages for a in page if a["name"]==name]
    if len(matches)!=1:raise ValueError(f"Missing/ambiguous archival asset: {name}")
    a=matches[0]
    if a.get("digest")!="sha256:"+expected or a.get("state")!="uploaded":raise ValueError("Remote asset digest or state mismatch")
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        p=Path(tmp)/name
        with p.open("wb") as f:
            subprocess.run(["gh","api","-H","Accept: application/octet-stream",f"repos/{repo}/releases/assets/{a['id']}"],stdout=f,check=True)
        if p.stat().st_size!=a["size"] or sha(p)!=expected:raise ValueError("Downloaded archival asset hash mismatch")
        p.replace(out)
def direct_asset(repo,r,out):
    expected=r["sha256"]
    out.parent.mkdir(parents=True,exist_ok=True)
    if out.exists():
        if sha(out)!=expected:raise ValueError("Existing output has wrong hash")
        return
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        f=Path(tmp)/"chapter.pdf"
        with f.open("wb") as stream:
            subprocess.run(["gh","api","-H","Accept: application/octet-stream",f"repos/{repo}/releases/assets/{r['asset_id']}"],stdout=stream,check=True)
        if sha(f)!=expected or f.stat().st_size!=r["bytes"]:raise ValueError("Direct asset digest mismatch")
        f.replace(out)

def copy_verified(src,out,expected):
    if sha(src)!=expected:raise ValueError("Local chapter digest mismatch")
    out.parent.mkdir(parents=True,exist_ok=True)
    if out.exists():
        if sha(out)!=expected:raise ValueError("Existing output has wrong hash")
        return
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        f=Path(tmp)/"chapter.pdf"
        shutil.copyfile(src,f)
        f.replace(out)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    selection=p.add_mutually_exclusive_group(required=True)
    selection.add_argument("--chapter")
    selection.add_argument("--original",action="store_true")
    p.add_argument("--volume",type=int)
    p.add_argument("--exact",action="store_true",help="Use exact native-resolution MHC PDF rather than the smaller reading derivative.")
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--cache",type=Path,default=Path.home()/".cache"/"bible-resources-witness")
    a=p.parse_args()
    concise=(ROOT/"witnesses/pdf/index.json").exists()
    if concise:
        repo="icfmp/Bible-Resources-MHCC"
        m=load("witnesses/pdf/ARCHIVE_RECEIPT.json")
        sources=[m["source"]]
    else:
        repo="icfmp/Bible-Resources-MHC"
        m=load("witnesses/pdf-collection/COLLECTION_RECEIPT.json")
        s=load("witnesses/ORIGINAL_ARCHIVE_RECEIPT.json")
        assert m["draft_release_id"]==s["draft_release_id"]
        sources=s["sources"]
    release=m["draft_release_id"]
    if a.original:
        if concise and a.volume is not None:p.error("MHCC has one original PDF, not numbered volumes")
        if not concise and a.volume is None:p.error("Select --volume 1 through 6")
        selected=[x for x in sources if concise or x["volume"]==a.volume]
        if len(selected)!=1:p.error("Unknown volume")
        s=selected[0]
        download(repo,release,s["name"],s["sha256"],a.out)
    else:
        if a.volume is not None:p.error("--volume applies only to original scan retrieval")
        k=a.chapter
        if k not in m["chapters"]:p.error("Unknown OSIS chapter ID")
        r=m["chapters"][k]
        local=ROOT/"witnesses/pdf/chapters"/(k+".pdf")
        if concise and local.is_file():
            copy_verified(local,a.out,r["sha256"])
            print(f"Verified local chapter: {a.out} ({sha(a.out)})")
            return
        reading=ROOT/"witnesses/reading-pdfs/DIRECT_RECEIPT.json"
        if not concise and not a.exact and reading.is_file():
            direct=json.loads(reading.read_text())
            if not direct["all_direct_assets_verified"] or direct["chapter_count"]!=1189:raise ValueError("Unverified reading collection")
            d=direct["chapters"][k]
            if d["native_pdf_sha256"]!=r["pdf_sha256"]:raise ValueError("Reading derivative has wrong native source")
            direct_asset(repo,d,a.out)
            print(f"Verified reading derivative (220 dpi): {a.out} ({sha(a.out)})")
            return
        found=[(name,x) for name,x in m["archives"].items() if k in x["chapters"]]
        if len(found)!=1:raise ValueError("Missing or duplicate chapter archive")
        name,archive=found[0]
        cached=a.cache/repo.split("/")[-1]/name
        download(repo,release,name,archive["sha256"],cached)
        expected=r["sha256"] if concise else r["pdf_sha256"]
        member=r["member"] if concise else k+".pdf"
        a.out.parent.mkdir(parents=True,exist_ok=True)
        if a.out.exists():
            if sha(a.out)!=expected:raise ValueError("Existing output has wrong hash")
        else:
            with tempfile.TemporaryDirectory(dir=a.out.parent) as tmp:
                f=Path(tmp)/"chapter.pdf"
                with zipfile.ZipFile(cached) as z:
                    if z.namelist().count(member)!=1:raise ValueError("Missing or duplicate PDF member")
                    with z.open(member) as src,f.open("wb") as dst:shutil.copyfileobj(src,dst)
                if sha(f)!=expected:raise ValueError("Chapter PDF digest mismatch")
                f.replace(a.out)
    print(f"Verified archived file: {a.out} ({sha(a.out)})")
if __name__=="__main__":main()
