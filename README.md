# fiskeridir-collector

Daily collector for the Norwegian Fiskeridirektoratet vessel registry (Fartøyregisteret).

## Source

Open REST API at `https://api.fiskeridir.no/vessel-api/api/v1/vessels`.
No authentication required. NLOD license. Currently ~4,905 active fishing vessels.

Pagination via `?page=N&per_page=30` (server caps page size at 30 regardless of `limit`).
Total count returned in `x-totalcount` response header.

## What it does

1. Reads `x-totalcount` from a probe request
2. Tripwires if count drops below `MIN_EXPECTED_VESSELS=4000`
3. Paginates through all pages and streams JSON to a single gzipped JSONL
4. Writes raw + run metadata to GCS

## GCS layout

```
gs://sondre_brreg_data/fiskeridir/raw/{date}/
  vessels.jsonl.gz
  meta.json
```

## Owner identity in raw data

`owner.id` is masked server-side for PERSON entityType (returns `***********`). Only COMPANY orgnr is unmasked. This is the API behaviour, not a privacy filter we add.

## Schedule

`30 7 * * *` Europe/Oslo via `fiskeridir-collector-daily` Cloud Scheduler.
