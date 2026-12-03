#!/usr/bin/env bash
# Varshain - Distributed Query Aggregation (scatter-gather)
ES=${ES_URL:-http://localhost:9200}
q() { curl -s -H 'Content-Type: application/json' "$ES/invoices/_search?pretty" -d "$1"; }
echo "== 1. Avg sales price per outlet"
q '{"size":0,"aggs":{"by_outlet":{"terms":{"field":"outlet_id","size":50},"aggs":{"avg_price":{"avg":{"field":"sales_price"}}}}}}'
echo "== 2. Monthly revenue per category (nested aggregation)"
q '{"size":0,"aggs":{"m":{"date_histogram":{"field":"invoice_date","calendar_interval":"month"},"aggs":{"c":{"terms":{"field":"category"},"aggs":{"rev":{"sum":{"field":"sales_price"}}}}}}}}'
echo "== 3. Profile: per-shard timings (shows parallel shard execution)"
curl -s -H 'Content-Type: application/json' "$ES/invoices/_search?filter_path=took,_shards,profile.shards.id" -d \
 '{"size":0,"profile":true,"aggs":{"a":{"terms":{"field":"outlet_id"},"aggs":{"p":{"avg":{"field":"sales_price"}}}}}}' | python -m json.tool
