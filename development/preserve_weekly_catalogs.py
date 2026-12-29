"""Preserve weekly catalog ordering on scheduled days, while rebuilding discovery rows daily."""
import argparse, datetime as dt, gzip, json
from pathlib import Path
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--refined",type=Path,required=True)
    p.add_argument("--previous",type=Path,required=True)
    p.add_argument("--next",type=Path,required=True)
    p.add_argument("--scheduled",action="store_true")
    a=p.parse_args()
    today=dt.datetime.now(dt.timezone.utc).date()
    week=f"{today.isocalendar().year}-W{today.isocalendar().week:02}"
    path=a.refined/"catalogs.json"
    fresh=json.loads(path.read_text())
    old=json.loads(a.previous.read_text()) if a.previous.exists() else {}
    fixed=[k for k in fresh if k not in {"new-trending","daily-shuffle"}]
    frozen=False
    if a.scheduled and old.get("week")==week and set(old.get("catalogs",{}))==set(fixed):
        with gzip.open(a.refined/"documentary-master-preview.json.gz","rt",encoding="utf-8") as f:ids={x["id"] for x in json.load(f)}
        if all(all(i in ids for i in old["catalogs"][k]) for k in fixed):
            for k in fixed:fresh[k]=old["catalogs"][k]
            frozen=True
    path.write_text(json.dumps(fresh,ensure_ascii=False))
    a.next.parent.mkdir(parents=True,exist_ok=True)
    a.next.write_text(json.dumps({"week":week,"catalogs":{k:fresh[k] for k in fixed}},ensure_ascii=False,separators=(",",":"))+"\n")
    print("Weekly catalog order:", "preserved" if frozen else "rebuilt",week)
if __name__=="__main__":main()
