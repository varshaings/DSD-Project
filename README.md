# COMP-6231 Team 6 – Distributed Search Engine (Elasticsearch)

3-node Elasticsearch cluster + Kibana on Docker Compose, demonstrating sharding, horizontal scaling,
replication/fault tolerance, and distributed (scatter-gather) aggregation on multi-outlet invoice data.

## Quick start
```bash
docker compose up -d                 # node-1..3 + Kibana (first start pulls ~1.5 GB of images)
curl localhost:9200/_cluster/health?pretty   # expect green, 3 nodes
python scripts/create_index.py --replicas 0       # 3 primary shards (replicas added after the load, see below)
python scripts/ingest.py data/archive/train_invoices.csv    # ~25 min for 2.5M docs
curl -XPUT localhost:9200/invoices/_settings -H 'Content-Type: application/json' -d '{"index":{"number_of_replicas":1}}'
```
Dataset: Kaggle *Global B2B Invoice and Payments* (`tharishreddy22/global-b2b-invoice-and-payments-dataset`), unzip into
`data/archive/` (`train_invoices.csv` 2.5M rows, `test_invoices.csv` 2M rows, 31 columns). Only **train** is loaded:
~420 B/doc on disk, 2.5M docs = 1 GB per copy; loading test too needs ~4 GB total with replicas.
Kibana: http://localhost:5601 · ES: node-1 `:9200`, node-2 `:9201`, node-3 `:9202`, node-4 `:9203`.

To use a different CSV: adjust the mappings in `scripts/create_index.py`, run it with `--recreate`, then `scripts/ingest.py file.csv` (`--map src=dst` renames columns).

## Demo scripts (one per member) – `queries/`
| Member | Feature | Script |
|---|---|---|
| Lav | Data sharding | `lav_sharding.sh` |
| Mohamed El Mehdi | Horizontal scaling | `mohamed_scaling.sh` |
| Rajkumar | Replication & fault tolerance | `rajkumar_failover.sh` |
| Varshain | Distributed query aggregation | `varshain_aggregations.sh` |

Run with Git Bash/WSL.

### Rajkumar's part - replication and fault tolerance
With ingestion finished, one replica and the three default nodes running, use
`python queries/rajkumar_failover.py` from PowerShell. This stops one primary owner, checks
promotion and search results through node-1, then restarts the node and checks recovery.
See [Windows setup and live demo](REPORT_rajkumar.md).

### Varshain's part - distributed aggregation
```bash
python queries/varshain_demo.py              # plan, avg, shards, coord, nested, stats (bench is opt-in)
python queries/varshain_demo.py bench        # 3 shards vs 1 shard timing (reindexes 500k docs, ~1 min)
scripts/dpy.sh scripts/kibana_setup.py       # (re)create Kibana data view + dashboard "Team 6 - Distributed Aggregations"
```
Talking points: (1) `_search_shards` shows the fan-out, (2) per-shard `(sum,count)` merge equals the cluster
answer, (3) any node can coordinate, (4) profile API shows shards run concurrently.
Benchmark on the real data (2.5M invoices, 3 shards vs a force-merged 1-shard copy, all nodes on one laptop):
avg per vendor: 1386 ms (3 shards) vs 905 ms (1 shard) - no gain; percentiles + nested terms: 1439 ms vs 2115 ms
(~1.5x faster with 3 shards). Parallelism helps only CPU-heavy aggregations, and gains are capped because the
"nodes" share one CPU. Numbers vary run to run. Dashboard screenshot: `docs/kibana_dashboard.png`.
"outlet" in the proposal = `vendor_name` here; amounts are in mixed currencies, so cross-currency totals are only illustrative.

### Windows / Docker Desktop troubleshooting
If `localhost:9200` hangs but the nodes are healthy, Docker's port proxy is stuck:
`docker compose up -d --force-recreate node-1`. To bypass host ports entirely run Python tools inside the
network: `scripts/dpy.sh scripts/ingest.py data/invoices.csv` (also `create_index.py`, `varshain_demo.py`).
Docker Desktop's VM has ~3.5 GB; keep `ES_HEAP=512m` or the laptop/VM will swap.
Kibana in a browser: use `http://127.0.0.1:5601` (more reliable than `localhost` on Windows).
Disk: Docker's disk image lives on C: and never shrinks. The loaded index (2 GB with replicas) plus benchmark left only
~2 GB free on C:. Don't load more without freeing space or moving Docker's disk location to another drive.
Large loads are faster with `create_index.py --replicas 0 --recreate`, then set replicas to 1 afterwards. Reset: `docker compose --profile scale down -v`.

## Deviations from the proposal (decide as a team)
1. **`docker-compose up --scale elasticsearch=4` won't work** here: scaled replicas can't share fixed
   `container_name`s, ports, or data volumes, and `docker stop node-2` requires named containers.
   Instead node-4 is a profile: `docker compose --profile scale up -d node-4`.
2. **t2/t3.micro (1 GB RAM) cannot run this cluster.** 3 nodes + Kibana need ~4 GB (use t3.medium, or
   run locally and lower `ES_HEAP` in `.env`). Free tier is only viable for a 1-node smoke test.
3. Security is disabled (demo only). Elasticsearch needs `vm.max_map_count>=262144` on Linux EC2
   (`sudo sysctl -w vm.max_map_count=262144`); Docker Desktop on Windows handles this itself.
4. Dataset isn't chosen yet; "3.2 GB" should be confirmed. Generator is only a placeholder.

### If Docker's engine dies / returns "500 Internal Server Error" / "no route to host"
The Docker VM was freezing from memory pressure (3 ES nodes + Kibana in ~3.5 GB). Fixed by creating
`%USERPROFILE%\.wslconfig` with `[wsl2] memory=3584MB`, `swap=6GB`, `swapFile=D:\\wsl_swap\\swap.vhdx`, then
`wsl --shutdown` and reopening Docker Desktop. After a reboot wait ~3 min for the cluster to turn green before running the demo.
