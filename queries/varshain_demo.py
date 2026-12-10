"""Varshain - Distributed Query Aggregation (scatter-gather) demo on the Kaggle
"Global B2B Invoice and Payments" dataset (index: invoices).

  scripts/dpy.sh queries/varshain_demo.py            # run everything inside Docker (most reliable on Windows)
  python queries/varshain_demo.py [section ...]      # sections: plan avg shards coord nested stats bench
Mapping to the proposal: "outlet" = vendor (vendor_name), "sales price" = unit_price / total_amount.
NB: invoices are in mixed currencies (INR/USD/EUR/...), so money is also reported per currency.
"""
import os, sys, time, statistics
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import common
from common import es, INDEX

OUTLET, PRICE, TOTAL = "vendor_name", "unit_price", "total_amount"

def hdr(t): print(f"\n{'='*78}\n{t}\n{'='*78}")
def search(body, params="", host=None):
    old = common.ES
    if host: common.ES = host
    try: return es("POST", f"/{INDEX}/_search{params}", body)
    finally: common.ES = old

AVG = {"size": 0, "track_total_hits": True, "aggs": {"by_outlet": {"terms": {"field": OUTLET, "size": 100},
       "aggs": {"avg_price": {"avg": {"field": PRICE}}, "avg_total": {"avg": {"field": TOTAL}}}}}}

def plan():
    hdr("1. SCATTER PLAN - which shard copies will execute the query, and on which node")
    r = es("GET", f"/{INDEX}/_search_shards")
    nodes = {k: v["name"] for k, v in r["nodes"].items()}
    for grp in r["shards"]:
        s = grp[0]   # the copy the coordinator picked for this shard
        print(f"  shard {s['shard']} -> {nodes[s['node']]:7} ({'primary' if s['primary'] else 'replica'})"
              f"   [{len(grp)} copies available]")
    print("  => the coordinating node fans the request out to one copy of EVERY shard, in parallel.")

def avg():
    hdr("2. AVG PRICE PER OUTLET (vendor) across the whole index (gather result)")
    r = search(AVG)
    bs = r["aggregations"]["by_outlet"]["buckets"]
    print(f"  total docs: {r['hits']['total']['value']:,}   took: {r['took']} ms   shards: {r['_shards']}")
    print(f"  {'vendor':26}{'invoices':>10}{'avg unit_price':>16}{'avg total_amount':>18}")
    for b in bs[:10]:
        print(f"  {b['key']:26}{b['doc_count']:>10,}{b['avg_price']['value']:>16.2f}{b['avg_total']['value']:>18.2f}")
    print(f"  ... (top 10 of {len(bs)} vendors)")

def shards():
    hdr("3. PROOF OF PARTIAL RESULTS - each shard aggregates only its own data; merge == global")
    body = {"size": 0, "aggs": {"s": {"sum": {"field": PRICE}}, "c": {"value_count": {"field": PRICE}}}}
    tot_s = tot_c = 0
    nshards = len(es("GET", f"/{INDEX}/_search_shards")["shards"])
    for i in range(nshards):
        r = search(body, f"?preference=_shards:{i}")
        s, c = r["aggregations"]["s"]["value"], r["aggregations"]["c"]["value"]
        tot_s += s; tot_c += c
        print(f"  shard {i}: count={c:>10,.0f}  sum={s:>16,.2f}  local avg={s/c:.4f}")
    g = search({"size": 0, "aggs": {"a": {"avg": {"field": PRICE}}}})["aggregations"]["a"]["value"]
    print(f"  merged by hand : avg = {tot_s:,.2f} / {tot_c:,.0f} = {tot_s/tot_c:.4f}")
    print(f"  cluster answer : avg = {g:.4f}   (match: {abs(g - tot_s/tot_c) < 0.01})")
    print("  note: shards return (sum,count), NOT averages - averaging the averages would be wrong.")

def coord():
    hdr("4. ANY NODE CAN BE THE COORDINATOR - same query sent to each node, identical answer")
    host = os.environ.get("ES_HOSTS", "node-1:9200,node-2:9200,node-3:9200") if os.environ.get("ES_URL", "").startswith("http://node") \
        else "127.0.0.1:9200,127.0.0.1:9201,127.0.0.1:9202"
    for h in host.split(","):
        r = search(AVG, "", host=f"http://{h}")
        top = r["aggregations"]["by_outlet"]["buckets"][0]
        print(f"  coordinator {h:15} took={r['took']:>4} ms  {top['key']} avg unit_price={top['avg_price']['value']:.4f}  docs={r['hits']['total']['value']:,}")

def nested():
    hdr("5. COMPLEX ANALYTICS - revenue, price percentiles, overdue rates (one request each)")
    body = {"size": 0, "aggs": {
      "by_currency": {"terms": {"field": "currency"}, "aggs": {"revenue": {"sum": {"field": TOTAL}}, "avg_invoice": {"avg": {"field": TOTAL}}}},
      "top_vendors": {"terms": {"field": OUTLET, "size": 5, "order": {"rev": "desc"}}, "aggs": {"rev": {"sum": {"field": TOTAL}}}},
      "by_category": {"terms": {"field": "product_category", "size": 20}, "aggs": {
          "avg_total": {"avg": {"field": TOTAL}},
          "pct": {"percentiles": {"field": TOTAL, "percents": [50, 95, 99]}}}},
      "by_status": {"terms": {"field": "payment_status"}, "aggs": {"avg_total": {"avg": {"field": TOTAL}}}},
      "overdue_by_country": {"terms": {"field": "customer_country", "size": 6, "order": {"rate": "desc"}},
                             "aggs": {"rate": {"avg": {"field": "is_overdue"}}}},
      "yearly": {"date_histogram": {"field": "invoice_date", "calendar_interval": "year"},
                 "aggs": {"inv": {"value_count": {"field": "invoice_id"}}}}}}
    r = search(body); a = r["aggregations"]
    print(f"  took {r['took']} ms")
    print("  Revenue by currency (not comparable across currencies):")
    for b in a["by_currency"]["buckets"]: print(f"    {b['key']}  invoices={b['doc_count']:>9,}  revenue={b['revenue']['value']:>18,.2f}  avg={b['avg_invoice']['value']:>10,.2f}")
    print("  Top 5 vendors by total_amount:"); [print(f"    {b['key']:24}{b['rev']['value']:>18,.2f}") for b in a["top_vendors"]["buckets"]]
    print("  Per product category (avg, p50/p95/p99 of total_amount):")
    for b in a["by_category"]["buckets"]:
        p = b["pct"]["values"]; print(f"    {b['key']:16} avg={b['avg_total']['value']:10.2f}  p50={p['50.0']:10.2f} p95={p['95.0']:10.2f} p99={p['99.0']:10.2f}")
    print("  Payment status:"); [print(f"    {b['key']:10}{b['doc_count']:>10,}  avg total={b['avg_total']['value']:,.2f}") for b in a["by_status"]["buckets"]]
    print("  Highest overdue rate by customer country:"); [print(f"    {b['key']:12}{b['rate']['value']*100:6.2f}%") for b in a["overdue_by_country"]["buckets"]]
    print("  Invoices per year:"); [print(f"    {b['key_as_string'][:4]}  {b['inv']['value']:>9,}") for b in a["yearly"]["buckets"]]

def stats():
    hdr("6. PROFILE API - per-shard execution time of the same aggregation (runs in parallel)")
    r = search({**AVG, "profile": True})
    print(f"  total took: {r['took']} ms (wall clock; shards ran concurrently)")
    for p in r["profile"]["shards"]:
        agg_ns = sum(a["time_in_nanos"] for a in p["aggregations"])
        print(f"  {p['id']}  aggregation time = {agg_ns/1e6:7.2f} ms")
    print("  wall clock ~ slowest shard + merge, not the sum of shards.")

def bench():
    hdr("7. BENCHMARK - same aggregations, 3 shards vs 1 shard (reindexes everything, several minutes)")
    try: es("DELETE", "/invoices_1shard")
    except SystemExit: pass
    m = es("GET", f"/{INDEX}")[INDEX]["mappings"]
    es("PUT", "/invoices_1shard", {"settings": {"number_of_shards": 1, "number_of_replicas": 0}, "mappings": m})
    es("POST", "/_reindex?wait_for_completion=true", {"source": {"index": INDEX}, "dest": {"index": "invoices_1shard"}}, timeout=3600)
    es("POST", "/invoices_1shard/_forcemerge?max_num_segments=1", timeout=3600)
    es("POST", "/invoices_1shard/_refresh")
    HEAVY = {"size": 0, "aggs": {"c": {"terms": {"field": "product_category"}, "aggs": {
             "pct": {"percentiles": {"field": TOTAL, "percents": [50, 95, 99]}},
             "o": {"terms": {"field": OUTLET, "size": 40}, "aggs": {"rev": {"sum": {"field": TOTAL}}}}}}}}
    def run(ix, body, n=15):
        ts = []
        for _ in range(n):
            t = time.perf_counter()
            es("POST", f"/{ix}/_search?request_cache=false", body)
            ts.append((time.perf_counter() - t) * 1000)
        return statistics.median(ts), min(ts)
    for name, body in (("avg per vendor", AVG), ("percentiles+nested", HEAVY)):
        print(f"  query: {name}")
        for ix in (INDEX, "invoices_1shard"):
            med, mn = run(ix, body)
            print(f"    {ix:16} median={med:8.1f} ms  min={mn:8.1f} ms")
    print(f"  docs: {es('GET', '/' + INDEX + '/_count')['count']:,}")
    es("DELETE", "/invoices_1shard")

ALL = [("plan", plan), ("avg", avg), ("shards", shards), ("coord", coord), ("nested", nested), ("stats", stats), ("bench", bench)]
if __name__ == "__main__":
    want = sys.argv[1:] or [n for n, _ in ALL if n != "bench"]
    for n, f in ALL:
        if n in want: f()
