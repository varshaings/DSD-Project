# COMP-6231 Team 6 – Distributed Search Engine (Elasticsearch)

3-node Elasticsearch cluster + Kibana on Docker Compose, demonstrating sharding, horizontal scaling,
replication/fault tolerance, and distributed (scatter-gather) aggregation on multi-outlet invoice data.

## Quick start
```bash
docker compose up -d                 # node-1..3 + Kibana (first start pulls ~1.5 GB of images)
curl localhost:9200/_cluster/health?pretty   # expect green, 3 nodes
python scripts/create_index.py       # 3 primary shards + 1 replica
python scripts/generate_data.py --rows 200000      # synthetic stand-in data
python scripts/ingest.py data/invoices.csv
```
Kibana: http://localhost:5601 · ES: node-1 `:9200`, node-2 `:9201`, node-3 `:9202`, node-4 `:9203`.

Swap in the real Kaggle CSV: `python scripts/ingest.py data/real.csv --map "Store=outlet_name" "Price=sales_price"`
(adjust `scripts/create_index.py` mappings to the dataset's fields, then `--recreate`).

## Demo scripts (one per member) – `queries/`
| Member | Feature | Script |
|---|---|---|
| Lav | Data sharding | `lav_sharding.sh` |
| Mohamed El Mehdi | Horizontal scaling | `mohamed_scaling.sh` |
| Rajkumar | Replication & fault tolerance | `rajkumar_failover.sh` |
| Varshain | Distributed query aggregation | `varshain_aggregations.sh` |

Run with Git Bash/WSL. Reset: `docker compose --profile scale down -v`.

## Deviations from the proposal (decide as a team)
1. **`docker-compose up --scale elasticsearch=4` won't work** here: scaled replicas can't share fixed
   `container_name`s, ports, or data volumes, and `docker stop node-2` requires named containers.
   Instead node-4 is a profile: `docker compose --profile scale up -d node-4`.
2. **t2/t3.micro (1 GB RAM) cannot run this cluster.** 3 nodes + Kibana need ~4 GB (use t3.medium, or
   run locally and lower `ES_HEAP` in `.env`). Free tier is only viable for a 1-node smoke test.
3. Security is disabled (demo only). Elasticsearch needs `vm.max_map_count>=262144` on Linux EC2
   (`sudo sysctl -w vm.max_map_count=262144`); Docker Desktop on Windows handles this itself.
4. Dataset isn't chosen yet; "3.2 GB" should be confirmed. Generator is only a placeholder.
