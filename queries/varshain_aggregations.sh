#!/usr/bin/env bash
# Varshain - Distributed Search & Scatter-Gather Aggregations for b2b_invoices
set -euo pipefail

ES=${ES_URL:-http://localhost:9200}
IDX=${ES_INDEX:-b2b_invoices}

run_agg() {
  local title="$1"
  local body="$2"
  echo "============================================================"
  echo "$title"
  echo "============================================================"
  curl -sS -X POST "$ES/$IDX/_search?pretty&filter_path=took,_shards,aggregations" \
    -H 'Content-Type: application/json' \
    -d "$body"
}

run_agg "1. Cluster-Wide Revenue & Pricing Summary" '{
  "size": 0,
  "aggs": {
    "total_revenue": { "sum": { "field": "total_amount" } },
    "avg_invoice_value": { "avg": { "field": "total_amount" } },
    "avg_unit_price": { "avg": { "field": "unit_price" } },
    "avg_discount_pct": { "avg": { "field": "discount_percent" } }
  }
}'

run_agg "2. Revenue by Currency & Payment Status" '{
  "size": 0,
  "aggs": {
    "by_currency": {
      "terms": { "field": "currency", "size": 10 },
      "aggs": {
        "currency_revenue": { "sum": { "field": "total_amount" } },
        "by_payment_status": {
          "terms": { "field": "payment_status", "size": 10 },
          "aggs": {
            "status_revenue": { "sum": { "field": "total_amount" } }
          }
        }
      }
    }
  }
}'

run_agg "3. Top Vendors & Overdue Exposure" '{
  "size": 0,
  "aggs": {
    "top_vendors": {
      "terms": { "field": "vendor_id", "size": 10, "order": { "vendor_revenue": "desc" } },
      "aggs": {
        "vendor_revenue": { "sum": { "field": "total_amount" } },
        "avg_unit_price": { "avg": { "field": "unit_price" } }
      }
    },
    "overdue_invoices": {
      "filter": { "term": { "is_overdue": 1 } },
      "aggs": {
        "overdue_revenue": { "sum": { "field": "total_amount" } }
      }
    }
  }
}'

run_agg "4. Yearly Revenue Trend (Date Histogram)" '{
  "size": 0,
  "aggs": {
    "revenue_by_year": {
      "date_histogram": {
        "field": "invoice_date",
        "calendar_interval": "year",
        "format": "yyyy"
      },
      "aggs": {
        "yearly_revenue": { "sum": { "field": "total_amount" } }
      }
    }
  }
}'

run_agg "5. Train vs. Test Split Comparison" '{
  "size": 0,
  "aggs": {
    "by_split": {
      "terms": { "field": "dataset_split", "size": 5 },
      "aggs": {
        "total_revenue": { "sum": { "field": "total_amount" } },
        "avg_revenue": { "avg": { "field": "total_amount" } },
        "avg_discount_pct": { "avg": { "field": "discount_percent" } }
      }
    }
  }
}'

run_agg "6. Top Countries & Top Product Categories" '{
  "size": 0,
  "aggs": {
    "top_countries": {
      "terms": { "field": "customer_country", "size": 10, "order": { "country_revenue": "desc" } },
      "aggs": {
        "country_revenue": { "sum": { "field": "total_amount" } },
        "top_categories": {
          "terms": { "field": "product_category", "size": 5 },
          "aggs": {
            "category_revenue": { "sum": { "field": "total_amount" } }
          }
        }
      }
    }
  }
}'

run_agg "7. Overdue Exposure by Payment Method & Status" '{
  "size": 0,
  "query": {
    "term": { "is_overdue": 1 }
  },
  "aggs": {
    "overdue_total_amount": { "sum": { "field": "total_amount" } },
    "by_payment_method": {
      "terms": { "field": "payment_method", "size": 10 },
      "aggs": {
        "method_overdue_sum": { "sum": { "field": "total_amount" } }
      }
    },
    "by_payment_status": {
      "terms": { "field": "payment_status", "size": 10 }
    }
  }
}'

run_agg "8. Financial Components & Extended Stats" '{
  "size": 0,
  "aggs": {
    "total_amount_stats": { "extended_stats": { "field": "total_amount" } },
    "total_subtotal": { "sum": { "field": "subtotal" } },
    "total_discount_given": { "sum": { "field": "discount_amount" } },
    "total_tax_collected": { "sum": { "field": "tax_amount" } },
    "total_shipping_cost": { "sum": { "field": "shipping_cost" } },
    "total_units_sold": { "sum": { "field": "quantity" } }
  }
}'

run_agg "9. Invoice Value Tiers (Range Aggregation)" '{
  "size": 0,
  "aggs": {
    "invoice_value_tiers": {
      "range": {
        "field": "total_amount",
        "ranges": [
          { "key": "Under 1k", "to": 1000 },
          { "key": "1k - 5k", "from": 1000, "to": 5000 },
          { "key": "5k - 25k", "from": 5000, "to": 25000 },
          { "key": "25k+", "from": 25000 }
        ]
      },
      "aggs": {
        "tier_revenue": { "sum": { "field": "total_amount" } }
      }
    }
  }
}'

run_agg "10. Order Channels & Top Sales Reps" '{
  "size": 0,
  "aggs": {
    "by_order_channel": {
      "terms": { "field": "order_channel", "size": 10 },
      "aggs": {
        "channel_revenue": { "sum": { "field": "total_amount" } },
        "avg_order_value": { "avg": { "field": "total_amount" } }
      }
    },
    "top_sales_reps": {
      "terms": { "field": "sales_rep", "size": 10, "order": { "rep_revenue": "desc" } },
      "aggs": {
        "rep_revenue": { "sum": { "field": "total_amount" } }
      }
    }
  }
}'

run_agg "11. Monthly Non-Cancelled Revenue (2020-2025)" '{
  "size": 0,
  "query": {
    "bool": {
      "must_not": [
        { "term": { "payment_status": "Cancelled" } }
      ],
      "filter": [
        {
          "range": {
            "invoice_date": {
              "gte": "2020-01-01",
              "lte": "2025-12-31"
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "monthly_revenue": {
      "date_histogram": {
        "field": "invoice_date",
        "calendar_interval": "month"
      },
      "aggs": {
        "month_sum": { "sum": { "field": "total_amount" } },
        "month_count": { "value_count": { "field": "invoice_id" } }
      }
    }
  }
}'

run_agg "12. Month-over-Month Revenue Growth" '{
  "size": 0,
  "query": {
    "bool": {
      "must_not": [{ "term": { "payment_status": "Cancelled" } }]
    }
  },
  "aggs": {
    "monthly_sales": {
      "date_histogram": {
        "field": "invoice_date",
        "calendar_interval": "month",
        "min_doc_count": 1
      },
      "aggs": {
        "monthly_revenue": {
          "sum": { "field": "total_amount" }
        },
        "mom_dollar_change": {
          "derivative": {
            "buckets_path": "monthly_revenue"
          }
        },
        "quarterly_lag_diff": {
          "serial_diff": {
            "buckets_path": "monthly_revenue",
            "lag": 3
          }
        }
      }
    }
  }
}'
run_agg "13. Smoothed Trend: 3-Month Moving Average" '{
  "size": 0,
  "aggs": {
    "monthly_trend": {
      "date_histogram": {
        "field": "invoice_date",
        "calendar_interval": "month"
      },
      "aggs": {
        "total_rev": {
          "sum": { "field": "total_amount" }
        },
        "moving_avg_3m": {
          "moving_fn": {
            "buckets_path": "total_rev",
            "window": 3,
            "script": "MovingFunctions.unweightedAvg(values)"
          }
        }
      }
    }
  }
}'
run_agg "14. Approximate Tail Latency & Order Size Percentiles" '{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": { "field": "product_category", "size": 10 },
      "aggs": {
        "amount_percentiles": {
          "percentiles": {
            "field": "total_amount",
            "percents": [50, 75, 90, 95, 99]
          }
        },
        "amount_ranks": {
          "percentile_ranks": {
            "field": "total_amount",
            "values": [1000, 10000]
          }
        }
      }
    }
  }
}'
run_agg "15. Bucket Selector & Sorting: High-Value Overdue Vendors" '{
  "size": 0,
  "aggs": {
    "vendors": {
      "terms": {
        "field": "vendor_id",
        "size": 50
      },
      "aggs": {
        "total_billed": {
          "sum": { "field": "total_amount" }
        },
        "overdue_only": {
          "filter": { "term": { "is_overdue": 1 } },
          "aggs": {
            "overdue_billed": { "sum": { "field": "total_amount" } }
          }
        },
        "overdue_ratio": {
          "bucket_script": {
            "buckets_path": {
              "overdue": "overdue_only>overdue_billed",
              "total": "total_billed"
            },
            "script": "params.total > 0 ? (params.overdue / params.total) * 100 : 0"
          }
        },
        "filter_major_overdue": {
          "bucket_selector": {
            "buckets_path": {
              "overdue": "overdue_only>overdue_billed"
            },
            "script": "params.overdue > 500000"
          }
        },
        "top_5_riskiest": {
          "bucket_sort": {
            "sort": [{ "overdue_ratio": { "order": "desc" } }],
            "size": 5
          }
        }
      }
    }
  }
}'

