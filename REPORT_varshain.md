# Overnight report – Varshain (Distributed Query Aggregation)
Branch: `varshain` · **Nothing committed or pushed** (changes are in the working tree for you to review).

## State right now
- Docker Desktop running; cluster `team6-cluster` **green, 3 nodes, 0 unassigned shards**; Kibana up (http://localhost:5601).
- Index `invoices`: 3 primaries + 3 replicas, **5,000,000 synthetic docs** (1.5 GB incl. replicas, exact count, deduplicated via `_id = invoice_id`).
- Data is SYNTHETIC (`scripts/generate_data.py`), not the Kaggle dataset – the team still has to pick the real one.

## What I built for your part
- `queries/varshain_demo.py` – 7 sections: scatter plan (`_search_shards`), avg price per outlet, per-shard partial
  results merged by hand == cluster answer (127.0256), any-node-as-coordinator, nested analytics (top outlets, percentiles,
  quarterly revenue), profile API per-shard timings, optional 3-shard-vs-1-shard benchmark.
- Kibana dashboard "Team 6 - Distributed Aggregations" (`scripts/kibana_setup.py`): 4 panels. **I could not view it
  visually** – it was created through the API without errors, but open it once and check it renders.
- `scripts/dpy.sh` – runs Python tools inside the Docker network (avoids the Windows port-forward problem).
- README section + troubleshooting.

## Problems hit and how I fixed them
1. Docker Desktop was off/failed to start → launched it, waited for the daemon.
2. Bulk ingest crashed with connection resets at ~50k/315k docs; host port 9200 got stuck (half-open connection in
   Docker's proxy) while 9201/9202 were fine and the nodes were healthy. Fixed with `docker compose up -d --force-recreate node-1`
   (data persisted in the volume). Ingest now also runs in-network.
3. I introduced duplicates (my first `_id` edit silently didn't apply, so re-runs doubled the docs: 550k, then 815k).
   Caught it from shard counts, fixed `ingest.py`, recreated the index, reloaded: exactly 500,000.
4. `scripts/common.py` now retries connection errors; `ingest.py` uses `invoice_id` as `_id` so retries are idempotent.
5. Hit totals were capped at 10,000 in the demo; fixed with `track_total_hits`.

## Findings (be honest in the presentation)
- 3 shards vs 1 shard on one laptop: median 24.6 ms vs 18.8 ms – **3 shards was not faster**. All three "nodes" share the same
  CPU and the data is tiny. The demo shows the scatter-gather *mechanism*; don't claim a speed-up without separate hosts / far more data.
- Docker's VM has only ~3.5 GB; nodes use ~750 MB each + Kibana ~350 MB. I did not scale data up or start node-4 to avoid
  memory pressure. Laptop was never at risk of crashing from my side.
- Reminder (in README): proposal's `--scale elasticsearch=4` and t2/t3.micro don't work as written.

## Uncommitted changes (`git status`)
modified: `README.md`, `scripts/common.py`, `scripts/ingest.py` · new: `queries/varshain_demo.py`, `scripts/dpy.sh`,
`scripts/kibana_setup.py`, this report (`data/invoices.csv` and `.env` stuff are gitignored/unchanged).

## Suggested next steps
1. Look at the Kibana dashboard; 2. decide on the real Kaggle dataset and adapt the mapping; 3. rehearse
`python queries/varshain_demo.py`; 4. commit when you're happy (`git add -A && git commit`).

---
## Follow-up round: the three open items
1. **Data size/Kaggle.** No Kaggle credentials/CLI on this machine and the team hasn't named a dataset, so I can't download one.
   Scaled synthetic data 10x to **5M docs (≈580 MB CSV, 1.5 GB in ES)**. I deliberately did NOT load 3.2 GB: Docker's disk image is on C:
   which had only ~6.8-11 GB free, and 3.2 GB of CSV would need ~9 GB with replicas -> risk of filling the system drive.
   I watched C: free space during the load (stayed >=6 GB). To switch datasets: `scripts/ingest.py file.csv --map src=dst`, adjust the mapping.
2. **Kibana dashboard: it was actually broken** (all 4 panels "Could not find data view"). Fixed (missing `indexRefName`, pie used the wrong
   schema, set Kibana timezone to UTC) and **verified with a real browser screenshot**: `docs/kibana_dashboard.png` (4 panels, 5M docs).
3. **Speed claim, re-measured at 5M docs:** avg-per-outlet: 3 shards 913 ms vs 1 shard 298 ms median (no gain, noisy);
   percentiles+nested terms: **945 ms vs 1714 ms (~1.8x faster with 3 shards)**. Say: "parallelism helps heavy aggregations, limited because
   all nodes share one CPU". The 1-shard copy is force-merged with no replicas, so the comparison favours it a bit; numbers vary run to run.

Other things I hit: Docker's Windows port proxy for 9200/5601 got stuck twice again (fix: `docker compose up -d --force-recreate node-1 kibana`; use `127.0.0.1`
for browsers). Cluster is green, 3 nodes, 0 unassigned shards. Still uncommitted: also new `docs/kibana_dashboard.png`.

---
## Round 3: real Kaggle dataset (Global B2B Invoice and Payments)
- You supplied `data/archive/{train,test}_invoices.csv` (2.5M + 2M rows, 31 columns, 1.35 GB total - *not* 3.2 GB as in the proposal).
- Rebuilt for the real schema: `scripts/create_index.py` (typed mapping, scaled_float money, UTC dates), `scripts/ingest.py`
  (types read from the live mapping, multi-file, `_id=invoice_id`), `queries/varshain_demo.py` (vendor = "outlet", unit_price/total_amount,
  per-currency revenue, percentiles by product category, overdue rate by country, invoices per year), `scripts/kibana_setup.py`.
- **Loaded only train: 2,500,000 docs (1 GB/copy, 2 GB with replicas), cluster green.** Test (2M) NOT loaded: C: had only ~4 GB free and the
  full set with replicas needs ~4 GB more. The synthetic index was deleted. If you need all 4.5M, free C: or move Docker's disk to D: first.
- Demo verified on real data: shard merge (avg unit_price 1252.8542) == cluster answer; all coordinators agree; Kibana dashboard re-verified by
  fresh screenshot `docs/kibana_dashboard.png` (the earlier screenshot was stale once - I caught and removed it).
- Benchmark (real data): avg per vendor 1386 ms (3 shards) vs 905 ms (1 shard) = no gain; percentiles+nested 1439 vs 2115 ms = ~1.5x faster. Same message as before.
- Data note: the values are very uniform (every vendor/category/country looks alike, ~10% overdue everywhere) so results look "boring" - it is synthetic-style data.
- **Warning: drive C: now has ~2 GB free** (Docker disk image grew during load + benchmark and does not shrink). Please free space before loading anything else.
- Host port proxy glitches recurred (Kibana/9200); fix is `docker compose up -d --force-recreate node-1 kibana`.
Still uncommitted.
