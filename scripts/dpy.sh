#!/usr/bin/env bash
# Run a project Python script inside the Docker network (bypasses flaky Windows localhost port-forwarding).
#   scripts/dpy.sh scripts/ingest.py data/invoices.csv
export MSYS_NO_PATHCONV=1
exec docker run --rm --network dsd-project_esnet -e ES_URL=http://node-1:9200 \
  -v "$(pwd -W 2>/dev/null || pwd):/work" -w /work python:3.12-slim python "$@"
