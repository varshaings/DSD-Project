#!/usr/bin/env bash
# Mohamed - Horizontal Scaling
# Adds node-4 to the LIVE cluster, watches Elasticsearch rebalance shards onto it,
# proves there is no downtime (queries keep running the whole time), and compares
# query latency before and after.
#
#   bash queries/mohamed_scaling.sh
#   Reset afterwards:  docker compose --profile scale rm -sf node-4 && docker volume rm dsd-project_node4-data
set -u
ES=${ES_URL:-http://localhost:9200}     # node-1 = entry point / coordinating node
IDX=${ES_INDEX:-b2b_invoices}
RUNS=${BENCH_RUNS:-30}                  # how many times the benchmark query runs
cd "$(dirname "$0")/.."                 # so docker compose finds docker-compose.yml

# Benchmark query: total revenue per vendor (every shard must scan all its documents)
Q='{"size":0,"aggs":{"by_vendor":{"terms":{"field":"vendor_id","size":20},"aggs":{"rev":{"sum":{"field":"total_amount"}}}}}}'

# Run Q $RUNS times (result cache off) and print the average latency in ms
bench() {
  for i in 1 2 3; do   # warm-up, not counted
    curl -s -o /dev/null -X POST "$ES/$IDX/_search?request_cache=false" -H 'Content-Type: application/json' -d "$Q"
  done
  for i in $(seq 1 "$RUNS"); do
    curl -s -o /dev/null -w '%{time_total}\n' -X POST "$ES/$IDX/_search?request_cache=false" \
      -H 'Content-Type: application/json' -d "$Q"
  done | awk '{s+=$1} END {printf "%.1f", s/NR*1000}'
}

# Snapshot of the cluster: nodes, and how many shards / how much data each one holds
show() {
  curl -s "$ES/_cat/nodes?v&h=name,heap.percent,node.role,master&s=name"; echo
  curl -s "$ES/_cat/allocation?v&h=node,shards,disk.indices&s=node"
}

if ! curl -s -m 5 "$ES" >/dev/null; then echo "Cluster not reachable at $ES - run: docker compose up -d"; exit 1; fi
if curl -s "$ES/_cat/nodes?h=name" | grep -q node-4; then
  echo "node-4 is already in the cluster. Reset first:"
  echo "  docker compose --profile scale rm -sf node-4 && docker volume rm dsd-project_node4-data"
  exit 1
fi

echo "================ 1. BEFORE: 3 nodes ================"
show
echo; echo "Benchmark ($RUNS queries)..."
BEFORE=$(bench); echo "  avg latency: $BEFORE ms"

echo; read -rp "Press Enter to add node-4 to the running cluster..." || true

# Zero-downtime probe: count documents every 0.5 s in the background while we scale
PROBE_LOG=$(mktemp)
( while :; do curl -s -o /dev/null -m 5 -w '%{http_code}\n' "$ES/$IDX/_count" >>"$PROBE_LOG"; sleep 0.5; done ) &
PROBE=$!
trap 'kill $PROBE 2>/dev/null; rm -f "$PROBE_LOG"' EXIT

echo; echo "================ 2. SCALE OUT: starting node-4 ================"
docker compose --profile scale up -d node-4

echo; echo "================ 3. node-4 joins, shards move onto it ================"
echo "  time      status nodes relocating initializing node-4-shards"
for i in $(seq 1 150); do                       # up to ~5 minutes
  read -r st n relo init <<<"$(curl -s "$ES/_cat/health?h=status,node.total,relo,init")"
  n4=$(curl -s "$ES/_cat/allocation/node-4?h=shards" | tr -d ' ')
  printf "  %s  %-6s %-5s %-10s %-12s %s\n" "$(date +%T)" "${st:-?}" "${n:-?}" "${relo:-?}" "${init:-?}" "${n4:-0}"
  [ "${n:-}" = 4 ] && [ "${st:-}" = green ] && [ "${relo:-}" = 0 ] && [ "${init:-}" = 0 ] && [ "${n4:-0}" -gt 0 ] 2>/dev/null && break
  sleep 2
done

kill $PROBE 2>/dev/null; wait $PROBE 2>/dev/null
TOTAL=$(wc -l <"$PROBE_LOG" | tr -d ' ')
OK=$(grep -c '^200$' "$PROBE_LOG")
echo; echo "Zero-downtime check: $OK / $TOTAL queries succeeded while node-4 joined ($((TOTAL-OK)) failed)"

echo; echo "================ 4. AFTER: 4 nodes ================"
show
echo; echo "Shard map (p = primary, r = replica):"
curl -s "$ES/_cat/shards/$IDX?v&h=shard,prirep,state,docs,store,node&s=shard,prirep"
echo; echo "Benchmark ($RUNS queries)..."
AFTER=$(bench); echo "  avg latency: $AFTER ms"

echo; echo "================ SUMMARY ================"
echo "  latency with 3 nodes: $BEFORE ms"
echo "  latency with 4 nodes: $AFTER ms"
echo "  queries during scaling: $OK / $TOTAL OK"
