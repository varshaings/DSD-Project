"""Team 6: test one primary owner's failure in the local three-node cluster."""
import json
import subprocess
import sys
import threading
import time
import urllib.request
from http.client import HTTPException
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ES = "http://127.0.0.1:9200"  # Keep node-1 up as coordinator.
NODES = {"node-1", "node-2", "node-3"}
TRANSIENT = (OSError, HTTPException)
QUERY = {
    "track_total_hits": True, "size": 5, "sort": [{"invoice_id": "asc"}],
    "_source": ["invoice_id", "currency", "total_amount"],
    "aggs": {"currencies": {
        "terms": {"field": "currency", "size": 100, "order": {"_key": "asc"}},
        "aggs": {"revenue": {"sum": {"field": "total_amount"}}}
    }}
}


def request(path, body=None, method=None, timeout=5):
    # Single attempt so that retries cannot hide an interrupted search.
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(ES + path, data, {"Content-Type": "application/json"}, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.load(response)


def compose(action, node):
    subprocess.run(["docker", "compose", action, node], cwd=ROOT, check=True, timeout=90)


def wait(label, check, seconds=180):
    deadline = time.monotonic() + seconds
    reason = "condition not met"
    while time.monotonic() < deadline:
        try:
            result = check()
            if result:
                return result
        except TRANSIENT as exc:
            reason = str(exc)
        time.sleep(1)
    raise RuntimeError(f"Timed out waiting for {label}: {reason}")


def placement(missing=None):
    health = request("/_cluster/health")
    nodes = request("/_nodes?filter_path=nodes.*.name")["nodes"]
    names = {n["name"] for n in nodes.values()}
    if names != NODES - {missing} or health["cluster_name"] != "team6-cluster":
        return
    rows = request("/_cat/shards/invoices?format=json&h=shard,prirep,state,node")
    primary, replica = {}, {}
    for row in rows:
        if row["state"] == "STARTED":
            owners = primary if row["prirep"] == "p" else replica
            owners[row["shard"]] = row["node"]
    if set(primary) != {"0", "1", "2"} or not set(primary.values()) <= names:
        return
    if not missing:
        if health["status"] != "green" or health["initializing_shards"] or health["relocating_shards"]:
            return
        if len(rows) != 6 or any(replica.get(s) not in names - {primary[s]} for s in primary):
            return
        if set(primary.values()) | set(replica.values()) != NODES:
            return
    print(f"{health['status']} {sorted(names)} primaries={primary} replicas={replica}")
    return primary, replica


def select_node(primary):
    state = request("/_cluster/state/nodes,metadata?filter_path=nodes.*.name,metadata.cluster_coordination")
    config = state["metadata"]["cluster_coordination"]
    for target in ("node-2", "node-3"):
        survivors = {i for i, n in state["nodes"].items() if n["name"] in NODES - {target}}
        if target in primary.values() and all(
            len(survivors.intersection(config[key])) > len(config[key]) // 2
            for key in ("last_committed_config", "last_accepted_config")
        ):
            print(f"Stopping {target}, remaining voters hold a majority in both configurations.")
            return target
    raise RuntimeError("No safe primary owner to stop while keeping node-1 online")


def search(timeout=5):
    r = request("/invoices/_search?allow_partial_search_results=false&request_cache=false", QUERY, timeout=timeout)
    shards, hits = r["_shards"], r["hits"]
    if (r["timed_out"] or shards["failed"] or shards["successful"] != 3
            or shards["total"] != 3 or hits["total"]["relation"] != "eq"):
        raise RuntimeError(f"Incomplete search: {shards}")
    currencies = r["aggregations"]["currencies"]
    buckets = [(b["key"], b["doc_count"], round(b["revenue"]["value"], 2))
               for b in currencies["buckets"]]
    count = hits["total"]["value"]
    if not count or not buckets or currencies["sum_other_doc_count"]:
        raise RuntimeError("Expected populated invoices and complete currency buckets")
    return count, [h["_source"] for h in hits["hits"]], buckets


def verify(label, baseline=None):
    result = search(timeout=60)
    if baseline and result != baseline:
        raise RuntimeError(f"{label} differs from baseline: {result}")
    count, sample, buckets = result
    print(f"{label}: {count:,} invoices, 3/3 successful, 0 failed, "
          f"IDs={[d['invoice_id'] for d in sample]}, currency/count/revenue={buckets}")
    return result


def refresh():
    shards = request("/invoices/_refresh", method="POST", timeout=60)["_shards"]
    if shards["failed"] or shards["successful"] != 6:
        raise RuntimeError(f"Refresh failed: {shards}")


def writes():
    stats = request("/invoices/_stats/indexing")["_all"]["primaries"]["indexing"]
    if stats["index_current"]:
        raise RuntimeError("Wait for ingestion to finish")
    return stats["index_total"]


def monitor(done, baseline, start, counts):
    while not done.is_set():
        before = time.monotonic()
        try:
            if search() != baseline:
                raise RuntimeError("results changed")
            counts["ok"] += 1
            status = "OK"
        except Exception as exc:
            counts["failed"] += 1
            status = f"FAILED {exc}"
        now = time.monotonic()
        print(f"+{now-start:.2f}s search {status} ({now-before:.2f}s)", flush=True)
        done.wait(0.5)


def main():
    print("Checking three nodes, green health and one separate replica per primary...")
    primary, replica = wait("green invoices with three pairs", placement)
    total = writes()
    refresh()
    baseline = verify("Before")
    time.sleep(2)
    refresh()
    verify("Stable baseline", baseline)
    if writes() != total or placement() != (primary, replica):
        raise RuntimeError("Indexing or shard movement detected. Retry when idle.")
    target = select_node(primary)
    expected = {s: replica[s] for s in primary if primary[s] == target}
    counts = {"ok": 0, "failed": 0}
    done = threading.Event()
    start = time.monotonic()
    worker = threading.Thread(target=monitor, args=(done, baseline, start, counts))
    worker.start()
    try:
        compose("stop", target)
        promoted, _ = wait("two nodes and three active primaries", lambda: placement(target))
        if any(promoted[s] != node for s, node in expected.items()):
            raise RuntimeError(f"Expected promotion of {expected}")
        print(f"+{time.monotonic()-start:.2f}s confirmed promotions {expected}")
        verify("While down", baseline)
    finally:
        restart = time.monotonic()
        try:
            compose("start", target)
            wait("rejoined node and green shard allocation", placement, 300)
            print(f"Recovered in {time.monotonic()-restart:.2f}s from restart request")
            verify("After", baseline)
        finally:
            done.set()
            worker.join()
            print(f"Background searches: {counts} (sampling cannot rule out short gaps)")
    print("PASS: promotion, matching results and recovery verified.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, subprocess.SubprocessError, OSError, HTTPException) as exc:
        sys.exit(f"FAIL: {exc}")
