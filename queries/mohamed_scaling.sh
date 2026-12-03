#!/usr/bin/env bash
# Mohamed - Horizontal Scaling: add node-4, watch shards rebalance
ES=${ES_URL:-http://localhost:9200}
echo "== BEFORE"; curl -s "$ES/_cat/nodes?v&h=name,ip,node.role,master"; curl -s "$ES/_cat/allocation?v"
docker compose --profile scale up -d node-4
echo "waiting for node-4 to join..."
until curl -s "$ES/_cat/nodes?h=name" | grep -q node-4; do sleep 3; done
for i in 1 2 3 4 5 6; do curl -s "$ES/_cat/health?h=status,relo,init,unassign"; sleep 5; done
echo "== AFTER"; curl -s "$ES/_cat/nodes?v&h=name,ip,node.role,master"; curl -s "$ES/_cat/shards/invoices?v&h=shard,prirep,state,node&s=shard"
