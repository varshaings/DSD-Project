"""Shared helpers (stdlib only, no pip install needed)."""
import json, os, time, urllib.request, urllib.error

ES = os.environ.get("ES_URL", "http://localhost:9200")
INDEX = os.environ.get("ES_INDEX", "invoices")

def es(method, path, body=None, ndjson=False, timeout=120):
    data = None
    headers = {"Content-Type": "application/x-ndjson" if ndjson else "application/json"}
    if body is not None:
        data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
    req = urllib.request.Request(ES + path, data=data, method=method, headers=headers)
    for attempt in range(5):   # Docker Desktop on Windows sometimes resets idle connections
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            raise SystemExit(f"{method} {path} -> {e.code}: {e.read().decode()[:500]}")
        except (ConnectionError, urllib.error.URLError, TimeoutError):
            if attempt == 4: raise
            time.sleep(2 ** attempt)
