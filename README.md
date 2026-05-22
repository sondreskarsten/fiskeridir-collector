# fiskeridir-collector

Daily snapshot of every registered fishing vessel in Norway from Fiskeridirektoratet's open REST API. Writes raw JSONL to GCS. No transformation — downstream parser owns schema.

## Source

Fiskeridirektoratet maintains the Fartøyregisteret (vessel registry): every vessel licensed for commercial fishing in Norwegian waters. The API at `api.fiskeridir.no/vessel-registry/api/v1/vessels` returns JSON, paginated at 100/page, no auth. ~4,665 vessels total. Updated on business days.

## What one row is

One JSON object = one vessel. The vessel is the physical hull identified by `vessel_id` (Fiskeridir internal integer, stable across ownership transfers). The owner is an `organisasjonsnummer` (9-digit Norwegian company ID). When a vessel is sold, the hull keeps its `vessel_id` but the orgnr changes.

## Key fields in the raw JSON

```
id                          int     → vessel_id after flatten
registrationMark            str     "M-0005-AV" (fylke-nummer-kommune)
radioCallSign               str     "LGWH" — the AIS bridge key
name                        str     vessel name
length                      float   meters, greatest length
grossTonnage                float   GT (1969 or other convention)
buildYear                   int
enginePower                 int     kW
municipalityCode            str     4-digit kommune
owners[].organization.id    int     → maps to orgnr via /organizations endpoint
owners[].organization.organizationNumber  str  orgnr (9 digits)
owners[].ownershipPercentage  float  usually 100.0
```

**Gotcha**: the `owners` array can contain multiple entries. ~3% of vessels have 2+ owners in the API. The parser keeps only the primary (highest ownership percentage). Multi-owner vessels are logged as drops.

**Gotcha**: `grossTonnage` uses two different measurement conventions (1969 and "other"). The `tonnageMeasurement` field tells you which. The parser normalizes to a single `tonnage_gt` + `tonnage_type` pair.

## GCS output

```
gs://sondre_brreg_data/fiskeridir/raw/{date}/
├── vessels.jsonl.gz    one JSON per line, gzip
└── meta.json           {run_id, total_count, fetched_count, started_at, elapsed_s}
```

Raw files are immutable. Same date = same content (deterministic at the API).

## Tripwire

Aborts if `total_count < 4,000`. This catches API outages before writing an empty or partial snapshot that downstream would interpret as mass vessel deregistration.

## Schedule

Cloud Run Job `fiskeridir-collector`, 06:30 Oslo daily. ~2 min runtime.

## Downstream

→ `fiskeridir-parser`: reads `raw/{date}/vessels.jsonl.gz`, flattens, admits, diffs → snapshot + 12-col changelog
