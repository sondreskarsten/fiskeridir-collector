# fiskeridir-collector

Daily collector for the Norwegian Fiskeridirektoratet vessel registry (Fartøyregisteret).

## Source

Open REST API at `https://api.fiskeridir.no/vessel-api/api/v1/vessels`. No authentication. Server paginates 30 per page. Total count in `x-totalcount` header.

## Behaviour

1. Probe total count.
2. Tripwire abort if total < 4000.
3. Paginate all pages, stream JSON lines to gzipped buffer.
4. Tripwire abort if fetched != total.
5. Upload raw JSONL.gz + run metadata to GCS.

No filtering, no transformation. Universe admission is the parser's concern.

## GCS layout

```
gs://sondre_brreg_data/fiskeridir/raw/{date}/
  vessels.jsonl.gz
  meta.json
```

## Schedule

`30 7 * * *` Europe/Oslo.
