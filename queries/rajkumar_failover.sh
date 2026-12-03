#!/usr/bin/env bash
# Rajkumar - Replication & Fault Tolerance: stop node-2, prove data is still complete
ES=${ES_URL:-http://localhost:9200}   # query via node-1 (never the node being stopped)
count() { curl -s "$ES/invoices/_count?filter_path=count"; echo; }
echo "== BEFORE"; count; curl -s "$ES/_cluster/health?filter_path=status,number_of_nodes,active_shards,unassigned_shards&pretty"
docker stop node-2
echo "== node-2 DOWN (same count => replicas served the data)"; count
sleep 5; curl -s "$ES/_cluster/health?filter_path=status,number_of_nodes,active_shards,unassigned_shards&pretty"
curl -s "$ES/_cat/shards/invoices?v&h=shard,prirep,state,node&s=shard"
read -rp "Press Enter to restart node-2..."; docker start node-2
