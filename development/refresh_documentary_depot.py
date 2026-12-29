"""Incremental Documentary Depot refresh; preserve original and editorial master records."""
import argparse, concurrent.futures, datetime as dt, gzip, json, os
from pathlib import Path
from scan_documentaries import api, detail, rank
from seed_requested_titles import SEEDS

def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--state",type=Path,required=True)
    p.add_argument("--audit",type=Path,required=True)
    p.add_argument("--previous-audit",type=Path)
    a=p.parse_args()
    today=dt.datetime.now(dt.timezone.utc).date()
    week=f"{today.isocalendar().year}-W{today.isocalendar().week:02}"
    with gzip.open(a.source,"rt",encoding="utf-8") as f:raw=json.load(f)
    master={x["id"]:x for x in raw}
    assert len(master)==len(raw) and len(master)>=7000 and all(k in master for k in SEEDS)
    before=len(master)
    previous=json.loads(a.previous_audit.read_text()) if a.previous_audit and a.previous_audit.exists() else {}
    old=sorted(master.values(),key=lambda x:(x["type"],x["tmdb_id"]))
    cursor=int(previous.get("next_cursor",0))%len(old)
    chosen={}
    def schedule(kind,tmdb_id,imdb=None):
        chosen[(kind,tmdb_id)]=imdb
    # Advance the rolling cursor each successful daily refresh, not every code push.
    already=previous.get("date")==str(today)
    if not already:
        for i in range(min(120,len(old))):
            x=old[(cursor+i)%len(old)]
            schedule("movie" if x["type"]=="movie" else "tv",x["tmdb_id"],x["id"])
        cursor=(cursor+min(120,len(old)))%len(old)
    known={("movie" if x["type"]=="movie" else "tv",x["tmdb_id"]):x for x in master.values()}
    discovered={}
    cutoff=str(today-dt.timedelta(days=84))
    def collect(kind,params,pages):
        for page in range(1,pages+1):
            d=api("discover/"+kind,with_genres="99",include_adult="false",page=page,**params)
            if not d:break
            for x in d.get("results",[]):
                discovered[(kind,x["id"])]=x
            if page>=d.get("total_pages",0):break
    for kind in ("movie","tv"):
        field="primary_release_date" if kind=="movie" else "first_air_date"
        collect(kind,{field+".gte":cutoff,field+".lte":str(today),"sort_by":"popularity.desc"},8)
    # Include returning series, even when their original premiere was years ago.
    collect("tv",{"air_date.gte":cutoff,"air_date.lte":str(today),"sort_by":"popularity.desc"},8)
    recent=sorted(discovered.items(),key=lambda kv:(-kv[1].get("popularity",0),kv[0]))
    if not already:
        for key,x in [kv for kv in recent if kv[0] in known][:80]:
            schedule(*key,known[key]["id"])
    candidates=[kv for kv in recent if kv[0] not in known][:100]
    # Weekly discovery of established titles missed by the initial scan.
    weekly=previous.get("discovery_week")!=week
    if weekly:
        for kind in ("movie","tv"):
            collect(kind,{"sort_by":"vote_count.desc","vote_count.gte":25},12)
        seen={k for k,_ in candidates}
        established=sorted(((k,x) for k,x in discovered.items() if k not in known and k not in seen and x.get("vote_count",0)>=25 and x.get("vote_average",0)>=6.5),key=lambda kv:(-rank(kv[1]),kv[0]))
        candidates+=established[:60]
    for key,x in candidates:schedule(*key)
    def fetch(item):
        (kind,tmdb_id),imdb=item
        # Only explicitly approved exceptions may bypass the documentary genre gate.
        row=detail(kind,{"id":tmdb_id},editorial_imdb=imdb if imdb in SEEDS else None)
        if row and imdb and row["id"]!=imdb:
            raise RuntimeError("IMDb identity changed for "+imdb)
        return imdb,row
    added=updated=retained=0
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for imdb,row in pool.map(fetch,chosen.items()):
            if not row:
                retained+=int(imdb is not None)
                continue
            ident=row["id"]
            if ident not in master:
                if not row.get("poster") or not row.get("overview"):continue
                n=row.get("vote_count",0);v=row.get("vote_average",0)
                if n>=5 and v<6:continue
                added+=1
            else:updated+=1
            master[ident]=row
    assert len(master)>=before and all(k in master for k in SEEDS)
    a.state.parent.mkdir(parents=True,exist_ok=True)
    with gzip.open(a.state,"wt",encoding="utf-8") as f:json.dump(sorted(master.values(),key=lambda x:x["id"]),f,ensure_ascii=False,separators=(",",":"))
    audit={"date":str(today),"discovery_week":week,"next_cursor":cursor,"master_before":before,"master_after":len(master),"requested":len(chosen),"updated":updated,"added":added,"retained_on_missing_metadata":retained,"already_refreshed_today":already}
    write(a.audit,audit);print(json.dumps(audit,indent=2))
if __name__=="__main__":main()
