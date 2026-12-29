"""Documentary Depot: initial candidate and subject-ranking review (not production)."""
import argparse, concurrent.futures, datetime as dt, gzip, json, math, os, re, time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from urllib.error import HTTPError, URLError

TODAY=dt.date.today()
ROWS=[
("serial-killers","Serial Killers","serial killer|serial murder|serial killings|serial murderer"),
("cold-cases","Unsolved, Missing & Cold Cases","cold case|unsolved|missing person|disappearance|missing child|missing woman|missing man|unidentified body"),
("cults-scams-crime","Cults, Scams & Crime","true crime|crime|criminal|murder|homicide|kidnapping|cult|fraud|scam|con artist|heist|prison|organized crime|drug cartel|wrongful conviction|criminal justice|corruption"),
("conspiracies-mysteries","Conspiracies & Mysteries","conspiracy|cover-up|cover up|mystery|mysteries|unexplained phenomenon|secret society|government secrets|ufo|uap"),
("paranormal","Paranormal & Unexplained","paranormal|supernatural|haunted|ghost|haunting|cryptid|ufology|ufo|uap|alien encounter|bigfoot"),
("mind-human-behavior","Mind & Human Behavior","psychology|human behavior|human behaviour|neuroscience|mental health|brain|memory|cognition|consciousness|addiction|social experiment|personality|human mind"),
("science-engineering","Science & Engineering","science|scientific|engineering|technology|invention|physics|chemistry|mathematics|robotics|artificial intelligence|computer science|how it s made|manufacturing|architecture"),
("space-universe","Space & the Universe","astronomy|universe|space exploration|outer space|solar system|astronaut|nasa|cosmos|black hole|spacecraft|galaxy|planetary science|astrophysics"),
("nature-wildlife","Nature & Wildlife","wildlife|nature|animal|animals|natural history|ocean life|marine life|ecosystem|biodiversity|conservation|wilderness|birds|insect|forest|animal behavior"),
("ancient-history","Ancient History & Archaeology","ancient history|archaeology|archeology|ancient egypt|ancient rome|ancient greece|ancient civilization|prehistoric|pyramid|ancient world|medieval|historical artifact"),
("modern-history-war","Modern History & War","world war|military history|war|battle|holocaust|cold war|vietnam war|historical event|modern history|revolution|civil rights|historical archive"),
("disasters","Disasters & Catastrophes","disaster|catastrophe|earthquake|tsunami|volcanic eruption|hurricane|plane crash|aviation accident|shipwreck|nuclear accident|industrial accident|wildfire|flood|survival disaster"),
("biography","Biography","biography|biographical|life story|portrait of|autobiography|memoir"),
("adventure-survival","Adventure & Survival","expedition|adventure|mountaineering|climbing|survival|exploration|explorer|trekking|extreme sports|polar expedition"),
("society-culture","Society & Culture","society|culture|social issues|community|human rights|immigration|religion|social inequality|poverty|subculture|identity|education|racial discrimination"),
("health-medicine","Health & Medicine","medicine|medical|health|disease|hospital|surgery|doctor|public health|pandemic|epidemic|nutrition|cancer|healthcare"),
("sports","Sports","sport|sports|athlete|football|basketball|baseball|soccer|boxing|olympics|tennis|motor racing|wrestling|cycling|sports team"),
("music-entertainment","Music & Entertainment","music|musician|band|singer|concert|rock band|hip hop|filmmaking|film industry|comedy|performing arts|actor|theatre|entertainment"),
("food-travel","Food & Travel","food|cooking|culinary|chef|restaurant|travel|tourism|gastronomy|cuisine|road trip"),
("business-money","Business & Money","business|finance|economics|stock market|financial crisis|entrepreneur|corporation|capitalism|banking|wall street|economic history")]
PRIMARY={r[0] for r in ROWS[:12]}
def api(path, **params):
    params["api_key"]=os.environ["TMDB_API_KEY"]
    for i in range(5):
        try:
            with urlopen("https://api.themoviedb.org/3/"+path+"?"+urlencode(params), timeout=30) as r:
                return json.load(r)
        except HTTPError as e:
            if e.code==404: return None
            if e.code not in (429,500,502,503,504): raise RuntimeError(f"TMDB HTTP {e.code} at {path}") from None
            time.sleep(min(30,2**i))
        except (URLError,TimeoutError):
            time.sleep(2**i)
    raise RuntimeError(f"TMDB retries exhausted: {path}")

def discover(kind):
    datefield="primary_release_date" if kind=="movie" else "first_air_date"
    yearfield="primary_release_year" if kind=="movie" else "first_air_date_year"
    result={}
    def collect(params, pages):
        for page in range(1,pages+1):
            data=api("discover/"+kind,with_genres="99",include_adult="false",page=page,**params)
            if not data: break
            for item in data.get("results",[]):
                result[item["id"]]=item
            if page>=data.get("total_pages",0): break
    # Overall established titles, annual coverage, and recent releases with no vote minimum.
    collect({"sort_by":"vote_count.desc"},35)
    for year in range(1900,TODAY.year+1):
        pages=4 if year>=1990 else 1
        collect({yearfield:year,"sort_by":"vote_count.desc","vote_count.gte":5},pages)
    collect({datefield+".gte":str(TODAY-dt.timedelta(days=112)),datefield+".lte":str(TODAY),"sort_by":"popularity.desc"},15)
    return result

def confidence(v,n):
    return (v*n+6.5*40)/(n+40)
def rank(x):
    n=x.get("vote_count",0)
    # Public metadata proxies only, not measured credibility or critical reception.
    return round(0.76*confidence(x.get("vote_average",0),n)+0.16*min(10,2*math.log10(n+1))+0.08*min(10,2*math.log10(x.get("popularity",0)+1)),5)
def normalize(s):
    return " "+re.sub(r"[^a-z0-9]+"," ",str(s).lower()).strip()+" "
def matches(phrase,text):
    return normalize(phrase) in text
def classify(x):
    title=normalize(x["title"])
    overview=normalize(x.get("overview",""))
    keywords=normalize(" | ".join(x.get("keywords",[])))
    scores={}
    for key,label,terms in ROWS:
        evidence=[]
        fit=0
        for term in terms.split("|"):
            points=(4 if matches(term,keywords) else 0)+(3 if matches(term,title) else 0)+(1 if matches(term,overview) else 0)
            if points:
                fit+=points
                evidence.append(term)
        # Single generic synopsis mentions are not strong enough for inclusion.
        if fit>=3: scores[key]={"fit":fit,"evidence":evidence}
    return scores

def detail(kind,item,editorial_imdb=None):
    d=api(f"{kind}/{item['id']}",append_to_response="external_ids,keywords")
    if not d: return None
    genres={g["id"] for g in d.get("genres",[])}
    if d.get("adult") or genres.intersection({10763,10767}): return None
    if not editorial_imdb and (99 not in genres or 10764 in genres): return None
    imdb=(d.get("external_ids") or {}).get("imdb_id") or d.get("imdb_id")
    if not imdb or not re.fullmatch(r"tt\d+",imdb): return None
    if editorial_imdb and imdb!=editorial_imdb:return None
    title=d.get("title") or d.get("name")
    if not title: return None
    keys=d.get("keywords",{})
    date=d.get("release_date") or d.get("first_air_date") or ""
    x=dict(id=imdb,tmdb_id=d["id"],type="movie" if kind=="movie" else "series",title=title,date=date,overview=d.get("overview",""),poster=d.get("poster_path"),language=d.get("original_language"),vote_average=d.get("vote_average",0),vote_count=d.get("vote_count",0),popularity=d.get("popularity",0),keywords=[k["name"] for k in (keys.get("keywords") or keys.get("results") or [])],last_air_date=d.get("last_air_date"),next_episode=d.get("next_episode_to_air"),episodes=d.get("number_of_episodes"))
    x["score"]=rank(x)
    x["subjects"]=classify(x)
    return x

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out",default="review")
    p.add_argument("--limit-per-type",type=int,default=3500)
    args=p.parse_args()
    if not os.environ.get("TMDB_API_KEY"): raise SystemExit("Set TMDB_API_KEY in Documentary-Central repository Actions secrets. The Anime Warehouse secret is repository-specific.")
    out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    results={}
    audit={"date":str(TODAY),"stage":"candidate review only","source":"TMDB","discovery":{}}
    for kind in ("movie","tv"):
        raw=discover(kind)
        # Retain recent pool separately so low-vote current releases survive.
        datefield="release_date" if kind=="movie" else "first_air_date"
        recent=sorted([v for v in raw.values() if v.get(datefield,"")>=str(TODAY-dt.timedelta(days=112))],key=lambda x:-x.get("popularity",0))[:400]
        chosen={v["id"]:v for v in recent}
        for v in sorted(raw.values(),key=lambda x:(-rank(x),-x.get("vote_count",0),x["id"])):
            if len(chosen)>=args.limit_per_type: break
            chosen.setdefault(v["id"],v)
        print(kind,"discovered",len(raw),"selected",len(chosen),flush=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            for row in ex.map(lambda x:detail(kind,x),chosen.values()):
                if row and (row["id"] not in results or row["score"]>results[row["id"]]["score"]):
                    results[row["id"]]=row
        audit["discovery"][kind]={"discovered":len(raw),"selected":len(chosen)}
    master=sorted(results.values(),key=lambda x:(-x["score"],x["id"]))
    assert master and any(x["type"]=="movie" for x in master) and any(x["type"]=="series" for x in master)
    with gzip.open(out/"documentary-candidates.json.gz","wt",encoding="utf-8") as f: json.dump(master,f,ensure_ascii=False)
    audit["unique_imdb_ids"]=len(master)
    audit["subject_counts"]={}
    review={}
    for key,label,_ in ROWS:
        ranked=sorted([x for x in master if key in x["subjects"]],key=lambda x:(-(x["score"]+min(0.7,x["subjects"][key]["fit"]*0.045)),x["id"]))
        audit["subject_counts"][label]=len(ranked)
        review[label]=[{k:x[k] for k in ("id","title","type","date","vote_average","vote_count","score","subjects")} for x in ranked[:50]]
    audit["unclassified"]=sum(not x["subjects"] for x in master)
    (out/"subject-review.json").write_text(json.dumps(review,indent=2,ensure_ascii=False))
    (out/"audit.json").write_text(json.dumps(audit,indent=2))
    print(json.dumps(audit,indent=2))
if __name__=="__main__": main()
