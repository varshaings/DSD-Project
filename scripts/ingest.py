"""Bulk-load Global B2B Invoice & Payments CSVs into Elasticsearch."""
import argparse
import csv
import json
import sys
import time
from common import es, INDEX

p = argparse.ArgumentParser()
p.add_argument("csv")
p.add_argument("--index", default="b2b_invoices" if INDEX == "invoices" else INDEX)
p.add_argument("--batch", type=int, default=5000)
p.add_argument("--split", default=None, help="Optional dataset_split tag (train or test)")
p.add_argument("--routing-field", default=None, help="Optional field for _routing (e.g. vendor_id)")
a = p.parse_args()

INTS = {"invoice_id", "quantity", "is_overdue"}
FLOATS = {
    "unit_price",
    "discount_percent",
    "tax_percent",
    "subtotal",
    "discount_amount",
    "tax_amount",
    "shipping_cost",
    "total_amount",
}


def conv(k, v):
    if v is None or v == "":
        return None
    if k in INTS:
        return int(float(v))
    if k in FLOATS:
        return float(v)
    return v


def flush(buf):
    r = es("POST", f"/{a.index}/_bulk", "".join(buf), ndjson=True, timeout=300)
    if r.get("errors"):
        bad = next(i for i in r["items"] if "error" in i["index"])
        sys.exit(f"bulk error: {bad['index']['error']}")


buf, n, t0 = [], 0, time.time()
with open(a.csv, newline="", encoding="utf-8-sig") as f:
    for row in csv.DictReader(f):
        doc = {k: conv(k, v) for k, v in row.items() if conv(k, v) is not None}
        if a.split:
            doc["dataset_split"] = a.split
        if doc.get("payment_status") == "Paid" and doc.get("payment_date"):
            doc["actual_payment_date"] = doc["payment_date"]

        meta = {"_index": a.index}
        if a.routing_field and doc.get(a.routing_field) is not None:
            meta["routing"] = str(doc[a.routing_field])

        buf.append(json.dumps({"index": meta}) + "\n" + json.dumps(doc) + "\n")
        n += 1
        if len(buf) >= a.batch:
            flush(buf)
            buf = []
            print(f"\r{n:,} docs  {n / (time.time() - t0):,.0f}/s", end="")

if buf:
    flush(buf)

es("PUT", f"/{a.index}/_settings", {"index": {"refresh_interval": "1s"}})
es("POST", f"/{a.index}/_refresh")
print(f"\ndone: {n:,} docs in {time.time() - t0:.0f}s")