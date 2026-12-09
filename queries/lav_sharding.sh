#!/usr/bin/env bash
# Lav - Data Sharding: inspect primary/replica shard placement across nodes
ES=${ES_URL:-http://localhost:9200}
IDX=${ES_INDEX:-b2b_invoices}

echo "== Index settings (primary shards / replicas)"
curl -s "$ES/$IDX/_settings?filter_path=*.settings.index.number_of_*&pretty"

echo "== Shard placement"
curl -s "$ES/_cat/shards/$IDX?v&h=index,shard,prirep,state,docs,store,node&s=shard,prirep"

echo "== Per-node disk / shard counts"
curl -s "$ES/_cat/allocation?v"