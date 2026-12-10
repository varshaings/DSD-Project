"""Create the 'invoices' data view + aggregation visualizations + dashboard in Kibana (idempotent).
  scripts/dpy.sh scripts/kibana_setup.py      (KIBANA_URL defaults to http://kibana:5601)"""
import json, os, urllib.request, urllib.error, uuid
K = os.environ.get("KIBANA_URL", "http://kibana:5601")

def call(method, path, body=None):
    req = urllib.request.Request(K + path, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"kbn-xsrf": "true", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e: raise SystemExit(f"{method} {path}: {e.code} {e.read().decode()[:400]}")

call("POST", "/api/kibana/settings", {"changes": {"dateFormat:tz": "UTC"}})   # avoid local-timezone bucket shifts
DV = "team6-invoices-dv"
try: call("DELETE", f"/api/data_views/data_view/team6-invoices-dv")
except SystemExit: pass
call("POST", f"/api/data_views/data_view", {"override": True, "data_view": {
    "id": DV, "title": "invoices", "name": "invoices", "timeFieldName": "invoice_date"}})

def vis(vid, title, vtype, params, aggs):
    state = {"title": title, "type": vtype, "params": params, "aggs": aggs}
    call("POST", f"/api/saved_objects/visualization/{vid}?overwrite=true", {"attributes": {
        "title": title, "visState": json.dumps(state), "uiStateJSON": "{}", "description": "",
        "kibanaSavedObjectMeta": {"searchSourceJSON": json.dumps({"query": {"query": "", "language": "kuery"}, "filter": [],
                                                                   "indexRefName": "kibanaSavedObjectMeta.searchSourceJSON.index"})}},
        "references": [{"name": "kibanaSavedObjectMeta.searchSourceJSON.index", "type": "index-pattern", "id": DV}]})
    return vid

def agg(i, type_, schema, params, enabled=True): return {"id": str(i), "enabled": enabled, "type": type_, "schema": schema, "params": params}
terms = lambda i, f, n, order="3", sch="bucket", d="desc": agg(i, "terms", sch, {"field": f, "size": n, "order": d, "orderBy": order, "otherBucket": False, "missingBucket": False})

v1 = vis("team6-avg-by-outlet", "Avg price per vendor (outlet)", "table",
    {"perPage": 10, "showMetricsAtAllLevels": False, "showPartialRows": False, "showTotal": False, "totalFunc": "sum", "percentageCol": ""},
    [agg(1, "count", "metric", {}), terms(2, "vendor_name", 40, "_key", d="asc"), agg(3, "avg", "metric", {"field": "unit_price"})])
v2 = vis("team6-revenue-by-category", "Total amount by product category", "pie",
    {"type": "pie", "addTooltip": True, "addLegend": True, "legendPosition": "right", "isDonut": True,
     "labels": {"show": False, "values": True, "last_level": True, "truncate": 100}},
    [agg(1, "sum", "metric", {"field": "total_amount"}), terms(2, "product_category", 10, "1", "segment")])
v3 = vis("team6-revenue-over-time", "Invoiced total_amount per month", "histogram",
    {"type": "histogram", "addTooltip": True, "addLegend": False, "legendPosition": "right", "addTimeMarker": False,
     "grid": {"categoryLines": False}, "categoryAxes": [{"id": "CategoryAxis-1", "type": "category", "position": "bottom", "show": True,
        "scale": {"type": "linear"}, "labels": {"show": True, "truncate": 100}, "title": {}}],
     "valueAxes": [{"id": "ValueAxis-1", "name": "LeftAxis-1", "type": "value", "position": "left", "show": True,
        "scale": {"type": "linear", "mode": "normal"}, "labels": {"show": True, "rotate": 0, "filter": False, "truncate": 100}, "title": {"text": "total_amount"}}],
     "seriesParams": [{"show": True, "type": "histogram", "mode": "stacked", "data": {"label": "total_amount", "id": "1"},
        "valueAxis": "ValueAxis-1", "drawLinesBetweenPoints": True, "showCircles": True}]},
    [agg(1, "sum", "metric", {"field": "total_amount"}),
     agg(2, "date_histogram", "segment", {"field": "invoice_date", "useNormalizedEsInterval": True, "interval": "M", "drop_partials": False, "min_doc_count": 1, "extended_bounds": {}})])
v4 = vis("team6-payment-avg-discount", "Avg invoice total by payment status", "table",
    {"perPage": 10, "showMetricsAtAllLevels": False, "showPartialRows": False, "showTotal": False, "totalFunc": "sum", "percentageCol": ""},
    [agg(1, "count", "metric", {}), terms(2, "payment_status", 10, "1"), agg(3, "avg", "metric", {"field": "total_amount"})])

panels, refs = [], []
for i, (vid, x, y, w, h) in enumerate([(v1, 0, 0, 24, 18), (v2, 24, 0, 24, 18), (v3, 0, 18, 32, 15), (v4, 32, 18, 16, 15)]):
    panels.append({"version": "8.15.3", "type": "visualization", "gridData": {"x": x, "y": y, "w": w, "h": h, "i": str(i)},
                   "panelIndex": str(i), "embeddableConfig": {}, "panelRefName": f"panel_{i}"})
    refs.append({"name": f"panel_{i}", "type": "visualization", "id": vid})
call("POST", "/api/saved_objects/dashboard/team6-aggregations?overwrite=true", {"attributes": {
    "title": "Team 6 - Distributed Aggregations", "description": "Scatter-gather aggregation demo",
    "panelsJSON": json.dumps(panels), "optionsJSON": json.dumps({"useMargins": True, "hidePanelTitles": False}),
    "timeRestore": True, "timeFrom": "2018-12-01T00:00:00.000Z", "timeTo": "2024-01-31T00:00:00.000Z",
    "kibanaSavedObjectMeta": {"searchSourceJSON": json.dumps({"query": {"query": "", "language": "kuery"}, "filter": []})}},
    "references": refs})
print("OK -> http://localhost:5601/app/dashboards#/view/team6-aggregations")
