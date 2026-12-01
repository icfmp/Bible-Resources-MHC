#!/usr/bin/env python3
"""Archive original public issue bodies and comments; preserve canonical URLs.
The archive is historical evidence, not a second active issue tracker.
"""
import json
from pathlib import Path
import subprocess
OLD="icfmp/Bible-Resources"
IDS=[12,285,287,288,289,290,295,606]
MIRRORS={606:2}
SHARED={12}
def api(path,paginate=False):
    args=["gh","api",path]
    if paginate:args+=["--paginate","--slurp"]
    return json.loads(subprocess.check_output(args))
def fields(row,keys):
    return {k:row.get(k) for k in keys}
out=Path("archive/issues")
out.mkdir(parents=True,exist_ok=True)
index=[]
for n in IDS:
    source=api(f"repos/{OLD}/issues/{n}")
    if source.get("number")!=n or "pull_request" in source:
        raise ValueError(f"Unexpected issue {n}")
    pages=api(f"repos/{OLD}/issues/{n}/comments?per_page=100",True)
    comments=[x for page in pages for x in page]
    if len(comments)!=source["comments"]:
        raise ValueError(f"Comment count changed while archiving {n}")
    issue=fields(source,("number","title","body","html_url","state","state_reason","created_at","updated_at","closed_at"))
    issue["author"]=source["user"]["login"]
    issue["labels"]=[x["name"] for x in source["labels"]]
    issue["comments"]=[dict(fields(x,("id","html_url","body","created_at","updated_at")),author=x["user"]["login"]) for x in comments]
    if n in MIRRORS:issue["successor"]=f"https://github.com/icfmp/Bible-Resources-MHC/issues/{MIRRORS[n]}"
    issue["shared_central_tooling"]=n in SHARED
    (out/f"{n}.json").write_text(json.dumps(issue,ensure_ascii=False,indent=2)+"\n")
    index.append({"number":n,"title":source["title"],"state":source["state"],"url":source["html_url"],"comments":len(comments),"successor":issue.get("successor"),"shared_central_tooling":n in SHARED})
(out/"INDEX.json").write_text(json.dumps(index,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({"issues":len(index),"comments":sum(x["comments"] for x in index),"open":[x["number"] for x in index if x["state"]=="open"]}))
