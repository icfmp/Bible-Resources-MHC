#!/usr/bin/env python3
"""Create clearly labelled lightweight full-page editorial PDFs from archived DjVu.
Original native-resolution PDFs and scans remain immutable. No cropping, OCR or
text changes. JPEG derivatives are not substitutes for exact raster evidence.
"""
import argparse,hashlib,io,json,math,os,subprocess,tempfile
from pathlib import Path
import pymupdf
from PIL import Image,ImageChops,ImageStat
from retrieve_historical_witness import download,sha

ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--volume",type=int,required=True)
    p.add_argument("--chapter",action="append")
    p.add_argument("--work",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    idx=ROOT/"witnesses/chapter-index/INDEX.json"
    index=json.loads(idx.read_text())
    source=json.loads((ROOT/"witnesses/ORIGINAL_ARCHIVE_RECEIPT.json").read_text())
    native=json.loads((ROOT/"witnesses/pdf-collection/COLLECTION_RECEIPT.json").read_text())
    assert source["remote_digests_verified"] and native["all_page_rasters_verified"]
    pin=next(r for r in source["sources"] if r["volume"]==a.volume)
    records=[r for r in index["chapters"] if r["volume"]==a.volume and (not a.chapter or r["chapter"] in a.chapter)]
    if not records or (a.chapter and set(a.chapter)!={r["chapter"] for r in records}):raise ValueError("Invalid selection")
    a.work.mkdir(parents=True,exist_ok=True)
    a.out.mkdir(parents=True,exist_ok=True)
    scan=a.work/pin["name"]
    download("icfmp/Bible-Resources-MHC",source["draft_release_id"],pin["name"],pin["sha256"],scan)
    pages={}
    # Encode each physical page once, ensuring shared pages stay identical.
    for n in sorted({n for r in records for n in range(r["first_page"],r["last_page"]+1)}):
        ppm=a.work/"page.ppm"
        subprocess.run(["ddjvu","-format=ppm","-1",f"-page={n}",str(scan),str(ppm)],check=True,timeout=60)
        with Image.open(ppm) as im:
            im=im.convert("RGB");w,h=im.size
            target=(max(1,round(w*220/300)),max(1,round(h*220/300)))
            resized=im.resize(target,Image.Resampling.LANCZOS)
            # Escalate quality when a page is difficult to encode. Never crop.
            for q in (85,92,97,100):
                buf=io.BytesIO()
                resized.save(buf,format="JPEG",quality=q,subsampling=0,optimize=True)
                encoded=buf.getvalue()
                with Image.open(io.BytesIO(encoded)) as decoded:
                    diff=ImageChops.difference(resized,decoded.convert("RGB"))
                    mse=sum(x*x for x in ImageStat.Stat(diff).rms)/3
                psnr=99 if mse==0 else 10*math.log10(255**2/mse)
                if psnr>=35:break
            else:
                buf=io.BytesIO();resized.save(buf,format="PNG",optimize=True)
                encoded=buf.getvalue();psnr=99;q=None
            file=a.work/f"page-{n}.img";file.write_bytes(encoded)
            pages[n]={"scan_page":n,"native_width":w,"native_height":h,"width":target[0],"height":target[1],"encoded_sha256":sha(file),"jpeg_quality":q,"psnr_against_resized_rgb_db":round(psnr,3)}
        ppm.unlink()
    chapters={}
    for r in records:
        key=r["chapter"];out=a.out/(key+".pdf")
        ns=range(r["first_page"],r["last_page"]+1)
        with pymupdf.open() as doc:
            for n in ns:
                e=pages[n]
                page=doc.new_page(width=e["native_width"]*72/300,height=e["native_height"]*72/300)
                page.insert_image(page.rect,stream=(a.work/f"page-{n}.img").read_bytes(),keep_proportion=False)
            doc.set_metadata({"title":f"MHC {key} — editorial reading derivative","subject":"Full-page 220-dpi reading derivative; original exact scans and PDFs separately retained"})
            doc.save(out,garbage=4,deflate=True)
        with pymupdf.open(out) as doc:
            assert len(doc)==len(ns)
            for page,n in zip(doc,ns,strict=True):
                e=pages[n];images=page.get_images(full=True)
                assert len(images)==1
                rects=page.get_image_rects(images[0][0])
                assert len(rects)==1 and max(abs(x-y) for x,y in zip(rects[0],page.rect))<0.01
                pix=pymupdf.Pixmap(doc,images[0][0])
                assert (pix.width,pix.height,pix.n)==(e["width"],e["height"],3)
                with Image.open(a.work/f"page-{n}.img") as enc:
                    # JPEG decoder rounding can differ; check full rendered
                    # page and compare decoded image with bounded tolerance.
                    expected=enc.convert("RGB")
                    actual=Image.frombytes("RGB",(pix.width,pix.height),pix.samples)
                    diff=ImageChops.difference(expected,actual)
                    assert max(ImageStat.Stat(diff).rms)<=2.0
                assert page.get_pixmap(matrix=pymupdf.Matrix(1,1)).width>0
        chapters[key]={"name":out.name,"sha256":sha(out),"bytes":out.stat().st_size,"volume":a.volume,"first_page":r["first_page"],"last_page":r["last_page"],"pages":len(ns),"native_pdf_sha256":native["chapters"][key]["pdf_sha256"],"native_pdf_bytes":native["chapters"][key]["pdf_bytes"],"range_status":r["status"]}
    manifest={"schema":1,"volume":a.volume,"source_sha256":pin["sha256"],"index_sha256":sha(idx),"derivative":True,"nominal_dpi":220,"codec":"RGB JPEG adaptive quality >=85 or lossless PNG fallback","minimum_psnr_db":35,"full_page_and_decoded_image_checks_passed":True,"boundary_visually_certified":False,"chapters":chapters,"source_pages":pages,"chapter_count":len(chapters),"total_pdf_pages":sum(r["pages"] for r in chapters.values()),"bytes":sum(r["bytes"] for r in chapters.values()),"native_bytes":sum(r["native_pdf_bytes"] for r in chapters.values())}
    (a.out/"READING_RECEIPT.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(json.dumps({k:v for k,v in manifest.items() if k not in ("chapters","source_pages")}),flush=True)
if __name__=="__main__":main()
