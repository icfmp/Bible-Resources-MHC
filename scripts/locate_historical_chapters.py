#!/usr/bin/env python3
"""Locate printed MHC chapters with source-text anchors in pinned scan OCR.

This is a navigation aid, not a certified collation or PDF boundary review.
No source/scan prose is retained; only page intervals and confidence evidence.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess
import unicodedata

import chapter_markdown as cm
import inspect_historical_scans as scans

ROOT = cm.ROOT
VOLUMES = [
    "Gen Exod Lev Num Deut",
    "Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Neh Esth",
    "Job Ps Prov Eccl Song",
    "Isa Jer Lam Ezek Dan Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag Zech Mal",
    "Matt Mark Luke John",
    "Acts Rom 1Cor 2Cor Gal Eph Phil Col 1Thess 2Thess 1Tim 2Tim Titus Phlm Heb Jas 1Pet 2Pet 1John 2John 3John Jude Rev",
]
N = 7
WINDOW = 260

def words(s):
    s = unicodedata.normalize("NFKD", s.lower())
    s = re.sub(r"(?<=\w)[\-\u00ad]\s*\n\s*(?=\w)", "", s)
    s = re.sub(r"['’]", "", s)
    return re.findall(r"[a-z0-9]+",s)

def grams(tokens):
    return ((i, tuple(tokens[i:i+N])) for i in range(len(tokens)-N+1))

def get_pages(v, work):
    pin=json.loads((ROOT/"witnesses/SCAN_RECEIPT.json").read_text())["volumes"][v-1]
    path=work/f"volume-{v}.djvu"
    with scans.request(pin["source_url"]) as response,path.open("xb") as f:
        while chunk:=response.read(1<<20): f.write(chunk)
    assert path.stat().st_size==pin["source_bytes"] and scans.digest(path,"sha256")==pin["source_sha256"]
    pages=int(subprocess.check_output(["djvused",str(path),"-e","n"],text=True).strip())
    assert pages==pin["pages"]
    parts=subprocess.check_output(["djvutxt",str(path)]).decode("utf-8").split("\f")
    if len(parts)==pages+1 and not parts[-1].strip():parts.pop()
    if len(parts)!=pages:
        parts=[subprocess.check_output(["djvutxt",f"--page={n}",str(path)],text=True) for n in range(1,pages+1)]
    return pin,parts

def choose(boundary, hits, size):
    bypage=hits.get(boundary,{})
    # Require source positions spanning at least 21 words. Score exact,
    # nonoverlapping 7-grams, not repeated occurrences of a common phrase.
    scores=[]
    for page, offsets in bypage.items():
        ordered=sorted(offsets)
        distinct=[]
        for x in ordered:
            if not distinct or x>=distinct[-1]+N:distinct.append(x)
        if len(distinct)<3:continue
        edge=min(ordered) if boundary[1]=="start" else size-(max(ordered)+N)
        scores.append((page,len(distinct),edge,len(ordered)))
    if not scores:return {"status":"unlocated"}
    scores.sort(key=lambda x:(-x[1],x[2],x[0]))
    best=scores[0]
    # Adjacent pages can share a boundary window; far-away comparable
    # candidates imply ambiguity and must not silently be resolved.
    competing=[s for s in scores[1:] if abs(s[0]-best[0])>1 and s[1]>=best[1]*.70]
    if competing:return {"status":"ambiguous","candidate_pages":[best[0]]+[x[0] for x in competing[:5]]}
    nearby=[s for s in scores if abs(s[0]-best[0])<=1 and s[1]>=3]
    if boundary[1]=="start":best=min(nearby,key=lambda x:(x[2],x[0]))
    else:best=min(nearby,key=lambda x:(x[2],-x[0]))
    return {"status":"located","page":best[0],"independent_exact_7grams":best[1],"unmatched_edge_words":best[2],"all_exact_positions":best[3]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--volume",type=int,choices=range(1,7),required=True)
    p.add_argument("--work",type=Path,required=True)
    p.add_argument("--receipt",type=Path,required=True)
    a=p.parse_args()
    a.work.mkdir(parents=True,exist_ok=True)
    pin,parts=get_pages(a.volume,a.work)
    path,sha,_=cm.PINS["en/classic"]
    chapters=cm.chapters(cm.load(ROOT/path,sha))
    keys=[k for k in chapters if k.split(".")[0] in VOLUMES[a.volume-1].split()]
    # Only first and last text windows; source wording is not used to
    # transcribe or change the scanned historical edition.
    lookup=defaultdict(list)
    sizes={}
    for k in keys:
        tokens=words("".join(chapters[k].itertext()))
        for side,window in [("start",tokens[:WINDOW]),("end",tokens[-WINDOW:])]:
            sizes[k,side]=len(window)
            for i,g in grams(window):lookup[g].append((k,side,i))
    unique={g:v[0] for g,v in lookup.items() if len(v)==1}
    hits=defaultdict(lambda:defaultdict(set))
    for page,body in enumerate(parts,1):
        for _,g in grams(words(body)):
            if g in unique:
                k,side,i=unique[g]
                hits[k,side][page].add(i)
    records=[]
    for k in keys:
        start=choose((k,"start"),hits,sizes[k,"start"])
        end=choose((k,"end"),hits,sizes[k,"end"])
        record={"chapter":k,"start_anchor":start,"end_anchor":end,"status":"review_required","verified_boundary":False}
        if start["status"]==end["status"]=="located" and start["page"]<=end["page"]:
            # Always allow the entire neighboring physical page when the
            # text edge is not precisely matched. No cropping or inferred
            # exact page transitions. Large gaps and ordering are reviewable.
            first=max(1,start["page"]-int(start["unmatched_edge_words"]>0))
            last=min(len(parts),end["page"]+int(end["unmatched_edge_words"]>0))
            record.update(first_candidate_page=first,last_candidate_page=last,status="provisional_interval")
            if start["unmatched_edge_words"]>100 or end["unmatched_edge_words"]>100:
                record["status"]="weak_edge_review_required"
        records.append(record)
    for left,right in zip(records,records[1:]):
        if "first_candidate_page" in left and "first_candidate_page" in right:
            if left["first_candidate_page"]>right["first_candidate_page"] or left["last_candidate_page"]>right["last_candidate_page"]:
                left["status"]=right["status"]="order_review_required"
    result={"schema":1,"volume":a.volume,"source_sha256":pin["source_sha256"],"comparison_osis_sha256":sha,"pages":len(parts),"chapter_count":len(records),"status_counts":dict(Counter(r["status"] for r in records)),"chapter_intervals_verified":False,"chapters":records}
    a.receipt.parent.mkdir(parents=True,exist_ok=True)
    a.receipt.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k!="chapters"}),flush=True)

if __name__=="__main__":main()
