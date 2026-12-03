"""Bulk-load a CSV into Elasticsearch.
  python scripts/ingest.py data/invoices.csv [--batch 5000] [--map src_col=target_col ...]
Use --map to rename Kaggle columns to the index fields."""
import argparse, csv, json, sys, time
from common import es, INDEX

p = argparse.ArgumentParser()
p.add_argument("csv")
p.add_argument("--batch", type=int, default=5000)
p.add_argument("--map", nargs="*", default=[], help="src=dst column renames")
a = p.parse_args()
rename = dict(m.split("=", 1) for m in a.map)
INTS = {"quantity"}; FLOATS = {"unit_price", "sales_price", "discount"}

def conv(k, v):
    if v == "": return None
    if k in INTS: return int(float(v))
    if k in FLOATS: return float(v)
    return v

def flush(buf):
    r = es("POST", f"/{INDEX}/_bulk", "".join(buf), ndjson=True, timeout=300)
    if r.get("errors"):
        bad = next(i for i in r["items"] if "error" in i["index"])
        sys.exit(f"bulk error: {bad['index']['error']}")

buf, n, t0 = [], 0, time.time()
with open(a.csv, newline="", encoding="utf-8-sig") as f:
    for row in csv.DictReader(f):
        doc = {rename.get(k, k): conv(rename.get(k, k), v) for k, v in row.items()}
        doc = {k: v for k, v in doc.items() if v is not None}
        buf.append('{"index":{}}\n' + json.dumps(doc) + "\n")
        n += 1
        if len(buf) >= a.batch:
            flush(buf); buf = []
            print(f"\r{n:,} docs  {n/(time.time()-t0):,.0f}/s", end="")
if buf: flush(buf)
es("PUT", f"/{INDEX}/_settings", {"index": {"refresh_interval": "1s"}})
es("POST", f"/{INDEX}/_refresh")
print(f"\ndone: {n:,} docs in {time.time()-t0:.0f}s")
