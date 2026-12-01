#!/usr/bin/env python3
"""Verify the complete staged historical PDF archive from cohort receipts and GitHub asset metadata."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--receipts",type=Path,required=True)
    p.add_argument("--release-id",type=int,required=True)
    p.add_argument("--repository",required=True)
    p.add_argument("--run-id",required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    idx=ROOT/"witnesses/chapter-index/INDEX.json"
    expected={r["chapter"]:r for r in json.loads(idx.read_text())["chapters"]}
    pins={r["volume"]:r for r in json.loads((ROOT/"witnesses/SCAN_RECEIPT.json").read_text())["volumes"]}
    index_sha=hashlib.sha256(idx.read_bytes()).hexdigest()
    chapters={};archives={};cohorts=set();pages={}
    for file in sorted(a.receipts.glob("mhc-*-receipt.json")):
        data=json.loads(file.read_text())
        v,part=data["volume"],data["part"]
        assert (v,part) not in cohorts and data["index_sha256"]==index_sha
        assert data["source_sha256"]==pins[v]["source_sha256"]
        cohorts.add((v,part))
        packed=[]
        for archive in data["archives"]:
            assert archive["name"] not in archives
            archives[archive["name"]]=archive
            packed.extend(archive["chapters"])
        assert packed==[r["chapter"] for r in data["chapters"]]
        for r in data["chapters"]:
            k=r["chapter"];e=expected[k]
            assert k not in chapters and e["volume"]==v
            assert [r["first_candidate_page"],r["last_candidate_page"]]==[e["first_page"],e["last_page"]]
            assert r["source_raster_exact"] and not r["boundary_verified"]
            assert r["pages"]==len(r["page_images"])==e["last_page"]-e["first_page"]+1
            assert [x["scan_page"] for x in r["page_images"]]==list(range(e["first_page"],e["last_page"]+1))
            for page in r["page_images"]:
                key=v,page["scan_page"]
                assert key not in pages or pages[key]==page
                pages[key]=page
            chapters[k]={"volume":v,"first_page":e["first_page"],"last_page":e["last_page"],"pdf_sha256":r["pdf_sha256"],"pdf_bytes":r["pdf_bytes"],"range_status":r["range_status"]}
    assert cohorts=={(v,p) for v in range(1,7) for p in range(1,5)}
    assert set(chapters)==set(expected) and len(chapters)==1189
    base=f"repos/{a.repository}/releases/{a.release_id}"
    release=json.loads(subprocess.check_output(["gh","api",base]))
    assert release["draft"],"Refusing to modify a published release"
    asset_pages=json.loads(subprocess.check_output(["gh","api",base+"/assets?per_page=100","--paginate","--slurp"]))
    remote={r["name"]:r for page in asset_pages for r in page}
    assert set(archives)<=set(remote)
    for name,r in archives.items():
        asset=remote[name]
        assert asset["size"]==r["bytes"] and asset["state"]=="uploaded"
        # Current GitHub API exposes the server-computed asset digest.
        assert asset.get("digest")=="sha256:"+r["sha256"],f"Remote digest mismatch or missing: {name}"
    total_pages=sum(r["last_page"]-r["first_page"]+1 for r in chapters.values())
    result={"schema":1,"run_id":a.run_id,"draft_release_id":a.release_id,"draft_release_url":release["html_url"],"source_index_sha256":index_sha,"chapter_count":len(chapters),"cohorts":len(cohorts),"total_pdf_pages":total_pages,"unique_scan_pages":len(pages),"shared_page_copies":total_pages-len(pages),"archive_count":len(archives),"archive_bytes":sum(x["bytes"] for x in archives.values()),"remote_asset_sha256_verified":True,"all_page_rasters_verified":True,"chapter_boundaries_visually_certified":False,"publication":False,"archives":archives,"chapters":chapters}
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ("archives","chapters")}),flush=True)
if __name__=="__main__":main()
