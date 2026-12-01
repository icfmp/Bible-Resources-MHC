#!/usr/bin/env python3
"""Build a bounded chapter-PDF cohort and package verified results for retention.

Uses the validated historical PDF extractor, not an alternative raster path.
No scan redistribution or SWORD release is performed by this script.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
LIMIT=1_800_000_000

def sha(path):
    with open(path,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--volume",type=int,required=True)
    p.add_argument("--part",type=int,required=True)
    p.add_argument("--start",type=int,required=True)
    p.add_argument("--end",type=int,required=True)
    p.add_argument("--work",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    index_path=ROOT/"witnesses/chapter-index/INDEX.json"
    index=json.loads(index_path.read_text())
    volume=[r for r in index["chapters"] if r["volume"]==a.volume]
    assert 0<=a.start<a.end<=len(volume)
    expected=volume[a.start:a.end]
    a.work.mkdir(parents=True,exist_ok=True)
    a.out.mkdir(parents=True,exist_ok=True)
    name=f"mhc-v{a.volume:02d}-part{a.part:02d}"
    receipt=a.work/"extract-receipt.json"
    args=[sys.executable,str(ROOT/"scripts/extract_historical_pdf.py"),"--volume",str(a.volume),"--allow-provisional","--work",str(a.work),"--receipt",str(receipt)]
    for r in expected:args+=["--chapter",r["chapter"]]
    subprocess.run(args,check=True)
    result=json.loads(receipt.read_text())
    assert [r["chapter"] for r in result["chapters"]]==[r["chapter"] for r in expected]
    assert result["total_pdf_pages"]==sum(r["last_page"]-r["first_page"]+1 for r in expected)
    for r,e in zip(result["chapters"],expected,strict=True):
        f=a.work/(r["chapter"]+".pdf")
        assert r["source_raster_exact"] and not r["boundary_verified"]
        assert [r["first_candidate_page"],r["last_candidate_page"]]==[e["first_page"],e["last_page"]]
        assert f.stat().st_size==r["pdf_bytes"] and sha(f)==r["pdf_sha256"]
    groups=[];group=[];size=0
    for r in result["chapters"]:
        n=r["pdf_bytes"]
        if n>LIMIT:raise ValueError("Individual PDF exceeds safe archive limit")
        if group and size+n>LIMIT:
            groups.append(group);group=[];size=0
        group.append(r);size+=n
    if group:groups.append(group)
    archives=[]
    for i,group in enumerate(groups,1):
        path=a.out/f"{name}-{i:02d}.zip"
        with zipfile.ZipFile(path,"x",compression=zipfile.ZIP_STORED) as z:
            for r in group:z.write(a.work/(r["chapter"]+".pdf"),r["chapter"]+".pdf")
        assert path.stat().st_size<2_000_000_000
        with zipfile.ZipFile(path) as z:
            assert z.namelist()==[r["chapter"]+".pdf" for r in group]
            for r in group:
                with z.open(r["chapter"]+".pdf") as f:
                    assert hashlib.file_digest(f,"sha256").hexdigest()==r["pdf_sha256"]
        archives.append({"name":path.name,"bytes":path.stat().st_size,"sha256":sha(path),"chapters":[r["chapter"] for r in group]})
    result.update({"part":a.part,"start":a.start,"end":a.end,"index_sha256":sha(index_path),"archives":archives})
    (a.out/(name+"-receipt.json")).write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"cohort":name,"chapters":len(expected),"pages":result["total_pdf_pages"],"archives":archives},ensure_ascii=False),flush=True)

if __name__=="__main__":main()
