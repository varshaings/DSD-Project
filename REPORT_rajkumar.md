# Rajkumar Hiteshbhai Patel (Raj) - Replication & fault tolerance

## Live demo (Windows PowerShell)

Use Docker Desktop with Linux containers, Compose and Python 3.10+. The local
team6-cluster runs Elasticsearch 8.15.3 over HTTP without authentication.
Run from the project root with ingestion finished and the scaling demo stopped.
Kibana is optional. I used 512 MiB per node for the 3.76 GiB Docker VM.

```powershell
Set-Location D:\Concordia\DSD\Project
$env:ES_HEAP = '512m'
docker compose up -d node-1 node-2 node-3
python queries/rajkumar_failover.py
```

1. Show the green baseline. Each of the three invoice shards has a primary
   and one replica on different nodes. The script refreshes twice and checks
   stable indexing counters, placement and identical results.
2. Watch the script stop node-2 or node-3, chosen by primary ownership and
   voting majority. Show the old replica becoming primary for the same shard.
   Yellow means some replicas are missing. Searches can still use all primaries.
3. Compare the exact hit count, five invoices sorted by keyword invoice_id
   (ID, currency and amount), and counts and revenue per currency to cents.
   Each checkpoint requires three successful shards and zero failed shards.
4. Wait for automatic restart, green health, three nodes and six started
   copies with no relocation. The returning node may hold different shards.
   Read the background search summary as well as the final checkpoint.

### What to say

"Each shard stores part of our invoices. Elasticsearch keeps a second copy
on another node. When one node leaves, the two remaining voters can elect
a master and Elasticsearch promotes the surviving replica. Node-1 can still
query every partition. When the stopped node returns, Elasticsearch restores
the missing copies and rebalances them."

## First load only

Skip this section for the already loaded cluster. On a fresh setup, start
the three nodes above and wait for three members before creating the index.
Use the training file only. Stop if any command fails.

```powershell
$env:ES_URL = 'http://127.0.0.1:9200'
$env:ES_INDEX = 'invoices'
Invoke-RestMethod "$env:ES_URL/_cluster/health?wait_for_nodes=3&timeout=120s"
New-Item -ItemType Directory -Force data/archive
Copy-Item "$HOME\Downloads\archive\train_invoices.csv" data/archive/
python scripts/create_index.py --replicas 0
python scripts/ingest.py data/archive/train_invoices.csv --batch 5000
Invoke-RestMethod "$env:ES_URL/invoices/_settings" -Method Put -ContentType application/json -Body '{"index":{"number_of_replicas":1}}'
```

## Troubleshooting

- Check `docker compose ps -a` and `curl.exe http://127.0.0.1:9200/_cat/shards/invoices?v`.
  If replicas are zero, run the settings command above. Allow copies to finish.
- After scaling, use `docker compose --profile scale stop node-4`. Keep the volumes.
- The script attempts restart even on verification errors. If the terminal
  closes or Docker fails, run `docker compose start node-2 node-3` and check placement.
- Keep other workloads idle. Background probes wait 0.5 seconds between requests
  and use a five-second timeout. They can miss shorter interruptions. The demo
  tests a controlled Compose stop with a surviving coordinator. It does not
  test clients connected to the stopped port or sudden loss of the host.

## Local results

- The training CSV had 750,444,878 bytes, 31 matching columns and 2,500,000 rows.
  Ingestion took 715 seconds. Elasticsearch reported about 1.03 GB of primary
  data and 2.06 GB including replicas. The proposal's 3.2 GB was an estimate.
- An initial preflight timed out before stopping anything. Full checks now
  allow 60 seconds. In the completed run node-2 held primary shard 2. Its
  replica on node-3 became primary, confirmed 6.42 s after initiating stop.
  Health went green -> yellow (two nodes) -> green (three nodes).
- Before, during and after failure, all three shards succeeded with zero failures.
  All 2,500,000 hits, IDs 1, 10, 100, 1000, 10000 and their invoice values matched.
  All six currency buckets matched, including 174,915 CAD invoices totalling
  CAD 5,947,697,768.21.
- Recovery took 160.41 s from the restart request. Of 158 background searches,
  157 succeeded. One timed out at +104.25 s during recovery. The next completed
  at +106.44 s. This run does not establish zero downtime.
