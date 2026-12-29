"""Build and validate Documentary Depot TEST (catalog-only)."""
import argparse, gzip, json, re, shutil
from pathlib import Path
from refine_documentaries import ROWS, PRIMARY, visible

LAYOUT=[("new-trending","New & Trending"),("daily-shuffle","Daily Shuffle"),("must-watch","Must Watch"),("documentary-movies","Documentary Movies")]+[(k,n) for k,n,_ in ROWS]
POSTER="https://btttr.cc/poster-a/imdb/poster-default/{id}.jpg?tag=none&rs=IM"
PAGE=100

def write(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")

def build(source,out):
    with gzip.open(source/"documentary-master-preview.json.gz","rt",encoding="utf-8") as f:master=json.load(f)
    byid={x["id"]:x for x in master}
    assert len(byid)==len(master)
    catalogs=json.loads((source/"catalogs.json").read_text())
    assert list(catalogs)==[k for k,_ in LAYOUT]
    root=out/"test"
    manifest={"id":"com.kevin.documentarydepot.test","version":"0.4.0","name":"Documentary Depot TEST","description":"Curated documentary catalogs (test only). No streaming links. This product uses the TMDB API but is not endorsed or certified by TMDB.","resources":["catalog"],"types":["movie","series","all"],"idPrefixes":["tt"],"catalogs":[]}
    # Match existing mixed-type BingeCat catalogs; each item retains its actual type.
    # If the Nuvio client fails to display mixed catalogs, revise after client test.
    artwork=Path("ChatGPT Image Sep 8, 2026, 07_35_58 PM.png")
    if artwork.is_file():
        root.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(artwork,root/"logo.png")
        manifest["logo"]="https://kmortz24-star.github.io/Documentary-Central/test/logo.png"
    audit={}
    for slug,name in LAYOUT:
        kind="movie" if slug=="documentary-movies" else "all"
        ids=catalogs[slug]
        assert len(ids)==len(set(ids)) and ids
        metas=[]
        for i in ids:
            x=byid[i]; assert re.fullmatch(r"tt\d+",i) and x["type"] in ("movie","series")
            assert kind=="all" or x["type"]==kind
            m={"id":i,"type":x["type"],"name":x["title"],"poster":POSTER.format(id=i),"posterShape":"poster","genres":["Documentary"]}
            if x.get("date"):m["releaseInfo"]=x["date"][:4]
            metas.append(m)
        manifest["catalogs"].append({"type":kind,"id":slug,"name":name,"extra":[{"name":"skip","isRequired":False}]})
        base=root/"catalog"/kind
        write(base/(slug+".json"),{"metas":metas[:PAGE]})
        for skip in range(0,((len(metas)+99)//100+1)*100,50):
            write(base/slug/("skip="+str(skip)+".json"),{"metas":metas[skip:skip+PAGE]})
        actual=json.loads((base/(slug+".json")).read_text())["metas"]
        for skip in range(PAGE,len(metas),PAGE):
            actual+=json.loads((base/slug/("skip="+str(skip)+".json")).read_text())["metas"]
        assert actual==metas
        audit[name]={"count":len(metas),"movies":sum(m["type"]=="movie" for m in metas),"series":sum(m["type"]=="series" for m in metas),"primary":sum(any(k in PRIMARY and visible(byid[m["id"]],k) for k in byid[m["id"]]["subjects"]) for m in metas),"first_five":[m["name"] for m in metas[:5]]}
    assert len(manifest["catalogs"])==21
    assert audit["Daily Shuffle"]["count"]==audit["Must Watch"]["count"]==200
    assert audit["Must Watch"]["primary"]>=160 and audit["Daily Shuffle"]["primary"]>=140
    assert audit["New & Trending"]["count"]<=70
    assert audit["Documentary Movies"]["series"]==0
    write(root/"manifest.json",manifest)
    write(root/"audit.json",{"catalogs":audit,"master":len(master),"client_mixed_type_untested":True})
    write(root/"credits.json",{"TMDB":"This product uses the TMDB API but is not endorsed or certified by TMDB.","TMDB_url":"https://www.themoviedb.org/","note":"Editorial discovery catalogs only. No media or streams."})
    (out/".nojekyll").touch()
    (out/"index.html").write_text('<!doctype html><meta charset="utf-8"><title>Documentary Depot TEST</title><h1>Documentary Depot TEST</h1><p><a href="test/manifest.json">Test manifest</a> · <a href="test/audit.json">Catalog audit</a> · <a href="test/credits.json">Credits</a></p><p>This product uses the TMDB API but is not endorsed or certified by TMDB.</p>',encoding="utf-8")
    print(json.dumps(audit,ensure_ascii=False,indent=2))
    print("PASS: 21 nonempty catalogs, valid IDs, content types, duplicate checks and pagination reconstruction. Client compatibility unverified.")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--source",type=Path,required=True);p.add_argument("--out",type=Path,default=Path("site"));a=p.parse_args();build(a.source,a.out)
