"""Create the b2b_invoices index with mappings for the Global B2B Invoice & Payments Dataset."""
import argparse
from common import es, INDEX

p = argparse.ArgumentParser()
p.add_argument("--index", default="b2b_invoices" if INDEX == "invoices" else INDEX)
p.add_argument("--shards", type=int, default=3)
p.add_argument("--replicas", type=int, default=1)
p.add_argument("--recreate", action="store_true")
a = p.parse_args()

if a.recreate:
    try:
        es("DELETE", f"/{a.index}")
    except SystemExit:
        pass

mapping = {
    "settings": {
        "number_of_shards": a.shards,
        "number_of_replicas": a.replicas,
        "refresh_interval": "30s",
    },
    "mappings": {
        "properties": {
            "invoice_id": {"type": "long"},
            "invoice_number": {"type": "keyword"},
            "invoice_date": {"type": "date"},
            "due_date": {"type": "date"},
            "customer_id": {"type": "keyword"},
            "customer_name": {"type": "text", "fields": {"raw": {"type": "keyword"}}},
            "customer_email": {"type": "keyword"},
            "customer_city": {"type": "keyword"},
            "customer_state": {"type": "keyword"},
            "customer_country": {"type": "keyword"},
            "vendor_id": {"type": "keyword"},
            "vendor_name": {"type": "keyword"},
            "product_id": {"type": "keyword"},
            "product_category": {"type": "keyword"},
            "product_name": {"type": "text", "fields": {"raw": {"type": "keyword"}}},
            "quantity": {"type": "integer"},
            "unit_price": {"type": "scaled_float", "scaling_factor": 100},
            "discount_percent": {"type": "double"},
            "tax_percent": {"type": "double"},
            "subtotal": {"type": "scaled_float", "scaling_factor": 100},
            "discount_amount": {"type": "scaled_float", "scaling_factor": 100},
            "tax_amount": {"type": "scaled_float", "scaling_factor": 100},
            "shipping_cost": {"type": "scaled_float", "scaling_factor": 100},
            "total_amount": {"type": "scaled_float", "scaling_factor": 100},
            "currency": {"type": "keyword"},
            "payment_method": {"type": "keyword"},
            "payment_status": {"type": "keyword"},
            "payment_date": {"type": "date"},
            "actual_payment_date": {"type": "date"},
            "order_channel": {"type": "keyword"},
            "sales_rep": {"type": "keyword"},
            "is_overdue": {"type": "integer"},
            "dataset_split": {"type": "keyword"},
        }
    },
}

print(es("PUT", f"/{a.index}", mapping))