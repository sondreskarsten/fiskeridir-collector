# fiskeridir-collector

Daily collector for the Norwegian fishing vessel registry (Fartøyregisteret) published by Fiskeridirektoratet. Pulls every registered fishing vessel in Norway via their open REST API and writes the raw response as immutable timestamped files to GCS.

## What is this data?

Norway requires every vessel used for commercial fishing to register in the Fartøyregisteret. This registry is the authoritative source for **who owns what boat**. It contains approximately 4,665 active vessels at any time.

Each vessel record contains: the owner's organisasjonsnummer (orgnr), the vessel's registration mark (e.g. "M-0005-AV"), its radio call sign (used for AIS identification), and physical characteristics (length, gross tonnage, engine power, build year). The call sign is the bridge between **vessel identity** and **corporate identity** — without it, AIS positions are just anonymous dots on a map.

When a company sells a vessel, the registry updates the orgnr field. When a vessel is rebuilt, the length and engine power change. When a vessel is scrapped or deregistered, it disappears from the next pull. These changes are not visible from financial statements — they happen between reporting dates and can signal material changes in a fishing company's operational capacity.

## Why does a credit analyst care?

Fishing vessels are **the primary operating asset** for fishing companies. A trawler worth 50-500M NOK is typically debt-financed with the vessel itself as collateral. The analyst's questions are:

- **Has my client bought or sold vessels since the last annual review?** A sale reduces operating capacity and collateral value. A purchase increases leverage. Neither shows up in finstat until 6-18 months later.
- **Has the vessel been rebuilt or re-engined?** A major rebuild (visible as `rebuild_year` or `engine_build_year` changing) signals capital investment. This should correlate with CAPEX in the next financial statement.
- **Has a vessel been transferred to a related company?** Common in fleet restructuring — the vessel moves from one group entity to another. Shows as `disappeared` on the old orgnr and `new` on the new one, on the same day, with the same `vessel_id`.
- **Is the registered fleet consistent with what the company claims?** If the loan agreement says "3 trawlers" but the registry shows 2, that's a covenant question.

## Data source

- **API**: `https://api.fiskeridir.no/vessel-registry/api/v1/vessels` (open, no auth, JSON)
- **Pagination**: offset-based, 100 vessels per page, ~47 pages for full pull
- **Refresh**: Fiskeridirektoratet updates daily (business days)
- **Rate limit**: no published limit, we use 0.2s delay between requests
- **Tripwire**: collector aborts if total_count < 4,000 (catches API outages before writing bad data)

## GCS output

```
gs://sondre_brreg_data/fiskeridir/raw/{date}/
├── vessels.jsonl.gz    one JSON object per vessel, gzip-compressed
└── meta.json           run metadata (run_id, total_count, fetched_count, started_at, elapsed_s)
```

Each line in `vessels.jsonl.gz` is the raw API response for one vessel, unmodified. The downstream parser (fiskeridir-parser) reads from here.

## Cloud Run

- **Job**: `fiskeridir-collector`
- **Region**: `europe-north1`
- **Schedule**: 06:30 Oslo daily (via Cloud Scheduler in `europe-west1`)
- **Runtime**: ~2 min for full pull (4,665 vessels × 0.2s delay = ~15 min worst case, but pagination reduces actual calls to ~47)

## Downstream

→ fiskeridir-parser (reads `raw/{date}/vessels.jsonl.gz`, produces admitted snapshot + 12-col changelog)
