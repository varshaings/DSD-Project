#!/usr/bin/env bash
# Varshain - Distributed Query Aggregation (scatter-gather), quick curl version.
# Richer version with explanations: python queries/varshain_demo.py
ES=${ES_URL:-http://127.0.0.1:9200}
q() { curl -s -H 'Content-Type: application/json' "$ES/invoices/_search?pretty" -d "$1"; }
echo "== 1. Avg unit price per vendor (outlet)"
q '{"size":0,"aggs":{"by_vendor":{"terms":{"field":"vendor_name","size":50},"aggs":{"avg_price":{"avg":{"field":"unit_price"}}}}}}'
echo "== 2. Yearly revenue per currency (nested aggregation; currencies are not comparable)"
q '{"size":0,"aggs":{"y":{"date_histogram":{"field":"invoice_date","calendar_interval":"year"},"aggs":{"c":{"terms":{"field":"currency"},"aggs":{"rev":{"sum":{"field":"total_amount"}}}}}}}}'
echo "== 3. Profile: per-shard timings (shows parallel shard execution)"
curl -s -H 'Content-Type: application/json' "$ES/invoices/_search?filter_path=took,_shards,profile.shards.id" -d \
 '{"size":0,"profile":true,"aggs":{"a":{"terms":{"field":"vendor_name"},"aggs":{"p":{"avg":{"field":"unit_price"}}}}}}' | python -m json.tool
