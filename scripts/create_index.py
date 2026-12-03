"""Create the invoices index: 3 primary shards x 1 replica (spread over 3 nodes)."""
import argparse
from common import es, INDEX

p = argparse.ArgumentParser()
p.add_argument("--shards", type=int, default=3)
p.add_argument("--replicas", type=int, default=1)
p.add_argument("--recreate", action="store_true")
a = p.parse_args()

if a.recreate:
    try: es("DELETE", f"/{INDEX}")
    except SystemExit: pass

mapping = {
  "settings": {
    "number_of_shards": a.shards,
    "number_of_replicas": a.replicas,
    "refresh_interval": "30s",
  },
  "mappings": {"properties": {
    "invoice_id":     {"type": "keyword"},
    "invoice_date":   {"type": "date"},
    "outlet_id":      {"type": "keyword"},
    "outlet_name":    {"type": "keyword"},
    "city":           {"type": "keyword"},
    "product_id":     {"type": "keyword"},
    "product_name":   {"type": "text", "fields": {"raw": {"type": "keyword"}}},
    "category":       {"type": "keyword"},
    "quantity":       {"type": "integer"},
    "unit_price":     {"type": "scaled_float", "scaling_factor": 100},
    "sales_price":    {"type": "scaled_float", "scaling_factor": 100},
    "discount":       {"type": "scaled_float", "scaling_factor": 100},
    "payment_method": {"type": "keyword"},
  }},
}
print(es("PUT", f"/{INDEX}", mapping))
