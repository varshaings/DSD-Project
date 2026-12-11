"""Bulk-load a CSV into Elasticsearch.
  python scripts/ingest.py data/invoices.csv [--batch 5000] [--map src_col=target_col ...]
Use --map to rename Kaggle columns to the index fields."""
import argparse, csv, json, sys, time
from common import es, INDEX

p = argparse.ArgumentParser()
p.add_argument("csv", nargs="+")
p.add_argument("--batch", type=int, default=5000)
p.add_argument("--map", nargs="*", default=[], help="src=dst column renames")
a = p.parse_args()
rename = dict(m.split("=", 1) for m in a.map)
# Field types come from the live index mapping, so ingest adapts to whatever create_index.py defined.
_props = es("GET", f"/{INDEX}/_mapping")[INDEX]["mappings"]["properties"]
INTS = {k for k, v in _props.items() if v.get("type") in ("integer", "long", "short", "byte")}
FLOATS = {k for k, v in _props.items() if v.get("type") in ("float", "double", "scaled_float", "half_float")}

def conv(k, v):
    if v == "": return None
    if k in INTS: return int(float(v))
    if k in FLOATS: return float(v)
    return v

def flush(buf):
    r = es("POST", f"/{INDEX}/_bulk", "".join(buf), ndjson=True, timeout=300)  # retried in es(); idempotent via _id
    if r.get("errors"):
        bad = next(i for i in r["items"] if "error" in i["index"])
        sys.exit(f"bulk error: {bad['index']['error']}")

buf, n, t0 = [], 0, time.time()
for path in a.csv:
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            doc = {rename.get(k, k): conv(rename.get(k, k), v) for k, v in row.items()}
            doc = {k: v for k, v in doc.items() if v is not None}
            meta = {"index": {"_id": doc["invoice_id"]}} if "invoice_id" in doc else {"index": {}}
            buf.append(json.dumps(meta) + "\n" + json.dumps(doc) + "\n")
            n += 1
            if len(buf) >= a.batch:
                flush(buf); buf = []
                print(f"\r{n:,} docs  {n/(time.time()-t0):,.0f}/s", end="")
if buf: flush(buf)
es("PUT", f"/{INDEX}/_settings", {"index": {"refresh_interval": "1s"}})
es("POST", f"/{INDEX}/_refresh")
print(f"\ndone: {n:,} docs in {time.time()-t0:.0f}s")
