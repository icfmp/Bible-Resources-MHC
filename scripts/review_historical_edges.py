#!/usr/bin/env python3
"""Second-pass scan locator for the explicitly unresolved chapter ranges.

Use complete chapter token anchors in a bounded neighboring-page corridor,
not a fabricated chapter number or an assumed printing equivalence.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import locate_historical_chapters as loc
import chapter_markdown as cm

ROOT=cm.ROOT
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--volume",type=int,required=True)
    p.add_argument("--work",type=Path,required=True)
    p.add_argument("--receipt",type=Path,required=True)
    a=p.parse_args()
    a.work.mkdir(parents=True,exist_ok=True)
    pin,parts=loc.get_pages(a.volume,a.work)
    baseline=json.loads((ROOT/"witnesses/chapter-candidates"/f"volume-{a.volume}.json").read_text())
    assert baseline["source_sha256"]==pin["source_sha256"]
    path,sha,_=cm.PINS["en/classic"]
    chapters=cm.chapters(cm.load(ROOT/path,sha))
    records=baseline["chapters"]
    evidence=[]
    for i,r in enumerate(records):
        if r["status"]=="provisional_interval":continue
        k=r["chapter"]
        before=next((x for x in reversed(records[:i]) if x["status"]=="provisional_interval"),None)
        after=next((x for x in records[i+1:] if x["status"]=="provisional_interval"),None)
        lo=before["end_anchor"]["page"] if before else 1
        hi=after["start_anchor"]["page"] if after else len(parts)
        assert 1<=lo<=hi<=len(parts)
        tokens=loc.words("".join(chapters[k].itertext()))
        # Match only grams unique within the complete source chapter; identify
        # exact in-order word ranges, including cases with relocated prefaces.
        lookup=defaultdict(list)
        for pos,g in loc.grams(tokens):lookup[g].append(pos)
        unique={g:v[0] for g,v in lookup.items() if len(v)==1}
        pages=[]
        for n in range(lo,hi+1):
            t=loc.words(parts[n-1])
            matches=[unique[g] for _,g in loc.grams(t) if g in unique]
            ordered=sorted(set(matches))
            indep=[]
            for pos in ordered:
                if not indep or pos>=indep[-1]+loc.N:indep.append(pos)
            headings=[]
            for line in parts[n-1].splitlines():
                line=" ".join(line.split())
                if re.fullmatch(r"(CHAP(?:TER)?\.?|PSALM)\s+[IVXLCDM0-9]+[.\s]*",line,re.I):
                    headings.append(line)
            if ordered or headings:
                pages.append({"page":n,"independent_exact_7grams":len(indep),"source_first_token":ordered[0] if ordered else None,"source_last_token":ordered[-1]+loc.N if ordered else None,"printed_heading_ocr":headings})
        strong=[x for x in pages if x["independent_exact_7grams"]>=3]
        row={"chapter":k,"previous_anchor":before["chapter"] if before else None,"next_anchor":after["chapter"] if after else None,"corridor":[lo,hi],"source_words":len(tokens),"prior_status":r["status"],"page_evidence":pages,"boundary_verified":False}
        if strong:
            row["matched_pages"]=[strong[0]["page"],strong[-1]["page"]]
            # Preserve the entire bracket between neighboring evidence.
            # When the first source words are printed elsewhere, do not claim
            # that these pages contain those source-only prefatory words.
            row["first_matched_source_token"]=min(x["source_first_token"] for x in strong)
            row["last_matched_source_token"]=max(x["source_last_token"] for x in strong)
        evidence.append(row)
        print(json.dumps({k:v for k,v in row.items() if k!="page_evidence"}),flush=True)
        print("PAGE_EVIDENCE",k,json.dumps(pages),flush=True)
    result={"schema":1,"volume":a.volume,"source_sha256":pin["source_sha256"],"comparison_osis_sha256":sha,"dossiers":evidence,"boundary_verified":False}
    a.receipt.parent.mkdir(parents=True,exist_ok=True)
    a.receipt.write_text(json.dumps(result,indent=2)+"\n")

if __name__=="__main__":main()
