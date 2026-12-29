"""Add explicitly verified editorial requests, without broad reality-TV admission."""
import argparse,gzip,json
from pathlib import Path
from scan_documentaries import api,detail,normalize
SEEDS={"tt10081386":"Very Scary People","tt4301160":"Black Bird"}
def main():
    p=argparse.ArgumentParser();p.add_argument("--source",required=True);p.add_argument("--out",required=True);a=p.parse_args()
    with gzip.open(a.source,"rt",encoding="utf-8") as f:data=json.load(f)
    byid={x["id"]:x for x in data}
    for imdb,title in SEEDS.items():
        if imdb in byid:continue
        found=api("find/"+imdb,external_source="imdb_id") or {}
        options=[r for r in found.get("tv_results",[]) if normalize(r.get("name",""))==normalize(title)]
        if not options:
            found=api("search/tv",query=title) or {}
            options=[r for r in found.get("results",[]) if normalize(r.get("name",""))==normalize(title)]
        for item in options:
            row=detail("tv",item,editorial_imdb=imdb)
            if row:
                byid[imdb]=row;break
        if imdb not in byid:raise RuntimeError("Verified requested title could not be resolved: "+title)
        print("Verified requested title:",title,imdb,byid[imdb]["vote_average"],byid[imdb]["vote_count"])
    out=Path(a.out);out.parent.mkdir(parents=True,exist_ok=True)
    with gzip.open(out,"wt",encoding="utf-8") as f:json.dump(list(byid.values()),f,ensure_ascii=False)
if __name__=="__main__":main()
