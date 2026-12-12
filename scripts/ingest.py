"""Bulk-load one or more CSV files (such as partitioned files in Data/) into Elasticsearch.
  python scripts/ingest.py Data/*.csv [--batch 1500] [--map src_col=target_col ...]
Use --map to rename CSV columns to the index fields."""
import argparse, csv, glob, json, sys, time
from common import es, INDEX

p = argparse.ArgumentParser()
p.add_argument("csv", nargs="+", help="CSV file paths or glob patterns (e.g., Data/*.csv)")
p.add_argument("--batch", type=int, default=1500)
p.add_argument("--map", nargs="*", default=[], help="src=dst column renames")
a = p.parse_args()

rename = dict(m.split("=", 1) for m in a.map)
# Field types come from the live index mapping so ingest matches create_index.py.
_props = es("GET", f"/{INDEX}/_mapping")[INDEX]["mappings"]["properties"]
INTS = {k for k, v in _props.items() if v.get("type") in ("integer", "long", "short", "byte")}
FLOATS = {k for k, v in _props.items() if v.get("type") in ("float", "double", "scaled_float", "half_float")}


def expand_paths(patterns: list[str]) -> list[str]:
    files: list[str] = []
    for pat in patterns:
        matches = sorted(glob.glob(pat))
        if matches:
            files.extend(matches)
        else:
            files.append(pat)
    return files


def conv(k: str, v: str):
    if v == "":
        return None
    if k in INTS:
        return int(float(v))
    if k in FLOATS:
        return float(v)
    return v


def flush(buf: list[str]) -> None:
    r = es("POST", f"/{INDEX}/_bulk", "".join(buf), ndjson=True, timeout=300)
    if r.get("errors"):
        bad = next(i for i in r["items"] if "error" in i["index"])
        sys.exit(f"bulk error: {bad['index']['error']}")


csv_files = expand_paths(a.csv)
if not csv_files:
    sys.exit("No CSV files found to ingest.")

buf, n, t0 = [], 0, time.time()
for path in csv_files:
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            doc = {rename.get(k, k): conv(rename.get(k, k), v) for k, v in row.items()}
            doc = {k: v for k, v in doc.items() if v is not None}
            meta = {"index": {"_id": doc["invoice_id"]}} if "invoice_id" in doc else {"index": {}}
            buf.append(json.dumps(meta) + "\n" + json.dumps(doc) + "\n")
            n += 1
            if len(buf) >= a.batch:
                flush(buf)
                buf = []
                print(f"\r{n:,} docs  {n/(time.time()-t0):,.0f}/s", end="")

if buf:
    flush(buf)

es("PUT", f"/{INDEX}/_settings", {"index": {"refresh_interval": "1s"}})
es("POST", f"/{INDEX}/_refresh")
print(f"\ndone: {n:,} docs from {len(csv_files)} file(s) in {time.time()-t0:.0f}s")