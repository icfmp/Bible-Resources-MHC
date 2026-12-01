#!/usr/bin/env python3
"""Generate full-page research PDFs from pinned DJVU scans and explicit page ranges.

Candidate ranges are NOT certified chapter boundaries. Preserve the source
resolution; lossless PNG embedding; verify every embedded page raster.
Only the receipt is retained by CI, not a new scan publication.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import pymupdf
from PIL import Image

import inspect_historical_scans as scans

ROOT=Path(__file__).resolve().parents[1]
def sha(p):
    return scans.digest(p,"sha256")
def make_pdf(scan, pages, out):
    hashes=[]
    with tempfile.TemporaryDirectory() as t, pymupdf.open() as pdf:
        t=Path(t)
        for n in pages:
            ppm=t/"page.ppm"
            subprocess.run(["ddjvu","-format=ppm","-1",f"-page={n}",str(scan),str(ppm)],check=True,timeout=60)
            with Image.open(ppm) as im:
                im=im.convert("RGB")
                width,height=im.size
                source_pixels=hashlib.sha256(im.tobytes()).hexdigest()
                buf=io.BytesIO()
                im.save(buf,format="PNG")
            # Image dimensions are kept unchanged. PDF display dimensions use
            # 300 dpi; original physical page numbering stays in the receipt.
            page=pdf.new_page(width=width*72/300,height=height*72/300)
            page.insert_image(page.rect,stream=buf.getvalue(),keep_proportion=False)
            hashes.append({"scan_page":n,"width":width,"height":height,"rgb_sha256":source_pixels})
            ppm.unlink()
        pdf.save(out,garbage=4,deflate=True)
    with pymupdf.open(out) as pdf:
        assert len(pdf)==len(hashes)
        for p,r in zip(pdf,hashes):
            images=p.get_images(full=True)
            assert len(images)==1
            pix=pymupdf.Pixmap(pdf,images[0][0])
            assert (pix.width,pix.height,pix.n)==(r["width"],r["height"],3)
            assert hashlib.sha256(pix.samples).hexdigest()==r["rgb_sha256"]
            # Also check that rendering covers the whole page and has no
            # blank margins or clipping. Exact decoded image check above
            # is stronger than a downsampled rendered-pixel comparison.
            image=p.get_image_rects(images[0][0])
            assert len(image)==1 and max(abs(x-y) for x,y in zip(image[0],p.rect))<0.01
            assert p.get_pixmap(matrix=pymupdf.Matrix(1,1)).width>0
    return hashes

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--volume",type=int,required=True)
    parser.add_argument("--work",type=Path,required=True)
    parser.add_argument("--receipt",type=Path,required=True)
    selection=parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--chapter",action="append")
    selection.add_argument("--all",action="store_true")
    parser.add_argument("--allow-provisional",action="store_true",help="Required: these are research ranges, not visually certified boundaries.")
    a=parser.parse_args()
    a.work.mkdir(parents=True,exist_ok=True)
    pins=json.loads((ROOT/"witnesses/SCAN_RECEIPT.json").read_text())["volumes"]
    pin=next(v for v in pins if v["volume"]==a.volume)
    index=json.loads((ROOT/"witnesses/chapter-index/INDEX.json").read_text())
    if not a.allow_provisional:
        parser.error("Use --allow-provisional to acknowledge unverified chapter boundaries.")
    records={r["chapter"]:r for r in index["chapters"] if r["volume"]==a.volume}
    selection=list(records) if a.all else a.chapter
    scan=a.work/f"volume-{a.volume}.djvu"
    if not scan.exists():
        with scans.request(pin["source_url"]) as resp,scan.open("xb") as f:
            while chunk:=resp.read(1<<20):f.write(chunk)
    assert sha(scan)==pin["source_sha256"]
    results=[]
    for key in selection:
        r=records[key]
        first,last=r["first_page"],r["last_page"]
        assert 1<=first<=last<=pin["pages"]
        out=a.work/(key+".pdf")
        hashes=make_pdf(scan,range(first,last+1),out)
        results.append({"chapter":key,"first_candidate_page":first,"last_candidate_page":last,"pages":len(hashes),"page_images":hashes,"pdf_sha256":sha(out),"pdf_bytes":out.stat().st_size,"source_raster_exact":True,"boundary_verified":False,"range_status":r["status"]})
    shared={}
    for result in results:
        for page in result["page_images"]:
            n=page["scan_page"]
            if n in shared:assert shared[n]==page["rgb_sha256"]
            shared[n]=page["rgb_sha256"]
    report={"volume":a.volume,"source_sha256":pin["source_sha256"],"chapters":results,"total_pdf_pages":sum(r["pages"] for r in results),"unique_scan_pages":len(shared),"shared_page_copies":sum(r["pages"] for r in results)-len(shared),"boundary_verified":False,"scan_bytes_published":False}
    a.receipt.parent.mkdir(parents=True,exist_ok=True)
    a.receipt.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k!="chapters"}),flush=True)

if __name__=="__main__":main()
