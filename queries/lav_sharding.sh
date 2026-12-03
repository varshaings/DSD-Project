#!/usr/bin/env bash
# Lav - Data Sharding: show the index split across 3 nodes
ES=${ES_URL:-http://localhost:9200}
echo "== Index settings (primary shards / replicas)"; curl -s "$ES/invoices/_settings?filter_path=*.settings.index.number_of_*&pretty"
echo "== Shard placement"; curl -s "$ES/_cat/shards/invoices?v&h=index,shard,prirep,state,docs,store,node&s=shard,prirep"
echo "== Per-node disk / shard counts"; curl -s "$ES/_cat/allocation?v"
