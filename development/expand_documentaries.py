"""Targeted documentary discovery, preserving the original candidate master."""
import argparse, concurrent.futures, gzip, json, re
from collections import defaultdict
from pathlib import Path
from scan_documentaries import api, detail, rank, normalize
from refine_documentaries import GATES

TARGETS={
"serial-killers":"serial killer|serial murder|serial killing|serial murderer",
"cold-cases":"cold case|unsolved murder|missing person|missing child|disappearance|unsolved mystery|missing people",
"conspiracies-mysteries":"conspiracy theory|conspiracy|cover up|secret society|historical mystery|ufo",
"paranormal":"paranormal|ghost hunting|haunting|supernatural|bigfoot|cryptid|ufology",
"mind-human-behavior":"psychology|human brain|neuroscience|mental health|human behavior|social experiment|consciousness|human nature|psychological experiment",
"health-medicine":"medicine|medical research|human body|human anatomy|disease|medical science|health|surgery",
"science-engineering":"science|engineering|technology|invention|scientific discovery|physics|manufacturing|robotics",
"space-universe":"astronomy|space exploration|outer space|astronaut|nasa|universe|solar system|space travel|astrophysics",
"ancient-history":"archaeology|ancient history|ancient egypt|ancient rome|ancient greece|ancient civilization|egyptology|roman empire|medieval",
"disasters":"natural disaster|disaster|plane crash|shipwreck|earthquake|tsunami|volcano|aviation accident|nuclear disaster|rescue mission",
"adventure-survival":"survival|expedition|mountaineering|rock climbing|exploration|wilderness|adventure",
"business-money":"finance|business|economics|stock market|financial crisis|corporate crime|entrepreneur",
"food-travel":"food|cooking|travel|cuisine|chef|culinary|travelogue",
}
def get_keyword_ids(terms):
    ids={}
    for term in terms.split("|"):
        r=api("search/keyword",query=term,page=1) or {}
        for x in r.get("results",[]):
            if normalize(x["name"])==normalize(term):ids[x["id"]]=x["name"]
    return ids
def collect(kind,ids):
    pool={}
    for sort,pages in (("vote_count.desc",12),("popularity.desc",6)):
        for p in range(1,pages+1):
            r=api("discover/"+kind,with_genres="99",with_keywords="|".join(map(str,ids)),include_adult="false",sort_by=sort,page=p) or {}
            for x in r.get("results",[]):pool[x["id"]]=x
            if p>=r.get("total_pages",0):break
    return pool
def main():
    p=argparse.ArgumentParser();p.add_argument("--source",required=True);p.add_argument("--out",default="expanded");a=p.parse_args()
    with gzip.open(a.source,"rt",encoding="utf-8") as f:old=json.load(f)
    records={x["id"]:x for x in old};known={(x["type"],x["tmdb_id"]) for x in old}
    jobs={};audit={}
    for subject,terms in TARGETS.items():
        ids=get_keyword_ids(terms)
        audit[subject]={"keywords":list(ids.values()),"new_candidates":0}
        if not ids:continue
        for kind in ("movie","tv"):
            actual="movie" if kind=="movie" else "series"
            candidates=collect(kind,ids)
            new=[x for x in candidates.values() if (actual,x["id"]) not in known]
            new.sort(key=lambda x:(-rank(x),x["id"]))
            for x in new[:240]:
                jobs[(kind,x["id"])]=x
            audit[subject]["new_candidates"]+=min(len(new),240)
        print(subject,audit[subject],flush=True)
    def fetch(job):
        (kind,_),x=job
        return detail(kind,x)
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for x in ex.map(fetch,jobs.items()):
            if x and x["id"] not in records:records[x["id"]]=x
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    with gzip.open(out/"documentary-candidates.json.gz","wt",encoding="utf-8") as f:json.dump(list(records.values()),f,ensure_ascii=False)
    report={"original":len(old),"new_requests":len(jobs),"expanded":len(records),"added":len(records)-len(old),"targeted":audit}
    (out/"expansion-audit.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
