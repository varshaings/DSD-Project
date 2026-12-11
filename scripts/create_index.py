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

KW = {"type": "keyword"}
MONEY = {"type": "scaled_float", "scaling_factor": 100}
# Schema of the Kaggle "Global B2B Invoice and Payments" dataset (train_invoices.csv / test_invoices.csv)
mapping = {
  "settings": {
    "number_of_shards": a.shards,
    "number_of_replicas": a.replicas,
    "refresh_interval": "30s",
  },
  "mappings": {"properties": {
    "invoice_id": KW, "invoice_number": KW,
    "invoice_date": {"type": "date", "format": "yyyy-MM-dd"},
    "due_date": {"type": "date", "format": "yyyy-MM-dd"},
    "payment_date": {"type": "date", "format": "yyyy-MM-dd"},
    "customer_id": KW,
    "customer_name": {"type": "text", "fields": {"raw": KW}},
    "customer_email": {"type": "keyword", "index": False, "doc_values": False},
    "customer_city": KW, "customer_state": KW, "customer_country": KW,
    "vendor_id": KW, "vendor_name": KW,
    "product_id": KW, "product_category": KW, "product_name": KW,
    "quantity": {"type": "integer"},
    "unit_price": MONEY, "subtotal": MONEY, "discount_amount": MONEY, "tax_amount": MONEY,
    "shipping_cost": MONEY, "total_amount": MONEY,
    "discount_percent": {"type": "float"}, "tax_percent": {"type": "float"},
    "currency": KW, "payment_method": KW, "payment_status": KW,
    "order_channel": KW, "sales_rep": KW,
    "is_overdue": {"type": "byte"},
  }},
}
print(es("PUT", f"/{INDEX}", mapping))
