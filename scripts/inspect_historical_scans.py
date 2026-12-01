#!/usr/bin/env python3
"""Acquire the exact six public-domain scan files and inspect existing text layers.
No new OCR; no chapter ranges guessed from uncertain text; no scan redistribution.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import urllib.parse
import urllib.request

COMMONS="https://commons.wikimedia.org/w/api.php"
TITLE="An Exposition of the Old and New Testament (1828) vol {}.djvu"
EXPECTED_PAGES=[756,930,896,1194,974,946]
HEADER="BibleResources-MHC/1.0 (https://github.com/icfmp/Bible-Resources-MHC)"
def request(url):
    return urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":HEADER}),timeout=120)
def digest(path,method):
    with open(path,"rb") as f:return hashlib.file_digest(f,method).hexdigest()
def get_metadata(volume):
    params={"action":"query","format":"json","formatversion":"2","titles":"File:"+TITLE.format(volume),"prop":"imageinfo","iiprop":"url|size|sha1|mime|extmetadata","iiextmetadatafilter":"LicenseShortName|LicenseUrl|UsageTerms|Artist|Credit"}
    with request(COMMONS+"?"+urllib.parse.urlencode(params)) as f: data=json.load(f)
    page=data["query"]["pages"][0]
    if page.get("missing") or len(page.get("imageinfo",[]))!=1:raise ValueError("Missing or ambiguous source scan")
    info=page["imageinfo"][0]
    if info.get("mime")!="image/vnd.djvu" or not info["url"].startswith("https://upload.wikimedia.org/"):raise ValueError("Unexpected scan media")
    return info
def inspect(volume,root):
    info=get_metadata(volume)
    path=root/f"volume-{volume}.djvu"
    with request(info["url"]) as response,path.open("xb") as f:
        while chunk:=response.read(1<<20): f.write(chunk)
    if path.stat().st_size!=info["size"] or digest(path,"sha1")!=info["sha1"]:raise ValueError("Scan integrity mismatch")
    pages=int(subprocess.check_output(["djvused",str(path),"-e","n"],text=True).strip())
    if pages!=EXPECTED_PAGES[volume-1]:raise ValueError(f"Volume {volume}: unexpected scan count {pages}")
    raw=subprocess.check_output(["djvutxt",str(path)])
    text=raw.decode("utf-8",errors="strict")
    parts=text.split("\f")
    if len(parts)==pages+1 and not parts[-1].strip():parts.pop()
    # If the global text stream omits page breaks, get exact individual pages.
    if len(parts)!=pages:
        parts=[subprocess.check_output(["djvutxt",f"--page={n}",str(path)],text=True) for n in range(1,pages+1)]
    # Only metadata and candidate heading anchors are retained. The OCR layer is
    # not a certified transcription. No body text is copied to the repository.
    anchors=[]
    for number,body in enumerate(parts,1):
        for line in body.splitlines():
            label=" ".join(line.strip().split())
            m=re.fullmatch(r"(CHAP(?:TER)?\.?|PSALM)\s+([IVXLCDM]+|\d+)[\.\s]*",label,re.I)
            if m:
                anchors.append({"page":number,"label":label})
    result={"volume":volume,"source_title":TITLE.format(volume),"source_url":info["url"],"source_sha1":info["sha1"],"source_sha256":digest(path,"sha256"),"source_bytes":path.stat().st_size,"pages":pages,"license_metadata":{k:v.get("value") for k,v in info.get("extmetadata",{}).items() if k in ("LicenseShortName","LicenseUrl","UsageTerms")},"pages_with_embedded_text":sum(bool(x.strip()) for x in parts),"candidate_heading_anchors":anchors,"chapter_intervals_verified":False,"pdf_excerpts_generated":False}
    return result
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--volume",type=int,choices=range(1,7),required=True)
    p.add_argument("--work",type=Path,required=True)
    p.add_argument("--receipt",type=Path,required=True)
    args=p.parse_args()
    args.work.mkdir(parents=True,exist_ok=True)
    result=inspect(args.volume,args.work)
    args.receipt.parent.mkdir(parents=True,exist_ok=True)
    args.receipt.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k!="candidate_heading_anchors"}))
    print("Candidate headings:",len(result["candidate_heading_anchors"]))
if __name__=="__main__":main()
