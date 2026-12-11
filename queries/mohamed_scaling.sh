#!/usr/bin/env bash
# Mohamed - Horizontal Scaling: add node-4 to the live cluster and watch shards rebalance onto it
# Reset afterwards: docker compose --profile scale rm -sf node-4 && docker volume rm dsd-project_node4-data
ES=${ES_URL:-http://localhost:9200}
IDX=${ES_INDEX:-b2b_invoices}
LOG=$(mktemp)
Q='{"size":0,"aggs":{"v":{"terms":{"field":"vendor_id","size":20},"aggs":{"rev":{"sum":{"field":"total_amount"}}}}}}'
bench() { for i in $(seq 30); do curl -s -o /dev/null -w '%{time_total}\n' -H 'Content-Type: application/json' "$ES/$IDX/_search?request_cache=false" -d "$Q"; done | awk '{s+=$1} END {printf "%.1f ms (avg of %d queries)\n", s/NR*1000, NR}'; }
balanced() { [ "$(curl -s "$ES/_cat/health?h=status,node.total,relo,init" | xargs)" = "green 4 0 0" ] && [ "$(curl -s "$ES/_cat/allocation/node-4?h=shards" | xargs)" != 0 ]; }

echo "== BEFORE: shards and data per node (3 nodes)"
curl -s "$ES/_cat/allocation?v&h=node,shards,disk.indices&s=node"

echo "== BEFORE: query latency"
bench

read -rp "Press Enter to add node-4..." || true

echo "== Zero-downtime probe started (a query every 0.5 s in the background)"
( while :; do curl -s -o /dev/null -m 5 -w '%{http_code}\n' "$ES/$IDX/_count"; sleep 0.5; done >"$LOG" ) & PROBE=$!

echo "== SCALE OUT: starting node-4"
docker compose --profile scale up -d node-4

echo "== Rebalancing: status / nodes / shards relocating"
until balanced; do curl -s "$ES/_cat/health?h=status,node.total,relo"; sleep 2; done

echo "== Zero-downtime result"
kill $PROBE
echo "$(grep -c '^200$' "$LOG") / $(wc -l <"$LOG" | xargs) queries succeeded while scaling"

echo "== AFTER: shard placement (p = primary, r = replica)"
curl -s "$ES/_cat/shards/$IDX?v&h=shard,prirep,docs,store,node&s=shard"

echo "== AFTER: shards and data per node (4 nodes)"
curl -s "$ES/_cat/allocation?v&h=node,shards,disk.indices&s=node"

echo "== AFTER: query latency"
bench
