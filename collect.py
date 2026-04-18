"""Collector: pulls the full vessel universe from the open fiskeridir REST API
and writes raw JSONL.gz + run metadata to GCS.

No filtering, no transformation. Downstream parser owns universe admission.

Env:
    GCS_BUCKET      default sondre_brreg_data
    GCS_PREFIX      default fiskeridir
    TARGET_DATE     yyyy-mm-dd, default today
    SCRAPE_DELAY    seconds between API requests (default 0.2)
    RUN_MODE        daily / bootstrap / backfill (default daily)

GCS output:
    gs://{bucket}/{prefix}/raw/{date}/vessels.jsonl.gz
    gs://{bucket}/{prefix}/raw/{date}/meta.json

Tripwire: aborts if total_count < 4000 OR fetched_count != total_count.
"""

import gzip
import io
import json
import os
import sys
import uuid
from datetime import date, datetime, timezone

from google.cloud import storage

from client import FiskeridirClient


GCS_BUCKET = os.environ.get("GCS_BUCKET", "sondre_brreg_data")
GCS_PREFIX = os.environ.get("GCS_PREFIX", "fiskeridir")
TARGET_DATE = os.environ.get("TARGET_DATE", date.today().isoformat())
SCRAPE_DELAY = float(os.environ.get("SCRAPE_DELAY", "0.2"))
RUN_MODE = os.environ.get("RUN_MODE", "daily")

MIN_EXPECTED_VESSELS = 4000


def main():
    started_at = datetime.now(timezone.utc)
    run_id = str(uuid.uuid4())

    print("=" * 60, flush=True)
    print(f"  fiskeridir-collector v2", flush=True)
    print(f"  run_id: {run_id}", flush=True)
    print(f"  date:   {TARGET_DATE}", flush=True)
    print(f"  mode:   {RUN_MODE}", flush=True)
    print(f"  GCS:    gs://{GCS_BUCKET}/{GCS_PREFIX}/raw/{TARGET_DATE}/", flush=True)
    print("=" * 60, flush=True)

    client = FiskeridirClient(delay=SCRAPE_DELAY)

    total = client.total_count()
    print(f"  total_count: {total:,}", flush=True)
    if total < MIN_EXPECTED_VESSELS:
        print(f"  TRIPWIRE: total_count {total} < {MIN_EXPECTED_VESSELS}", flush=True)
        sys.exit(1)

    buf = io.BytesIO()
    fetched = 0
    with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
        for v in client.iter_all():
            gz.write((json.dumps(v, ensure_ascii=False) + "\n").encode("utf-8"))
            fetched += 1
            if fetched % 1000 == 0:
                print(f"    fetched {fetched:,} / {total:,}", flush=True)

    print(f"  fetched_count: {fetched:,}", flush=True)
    print(f"  api_requests:  {client.request_count}", flush=True)

    if fetched != total:
        print(f"  TRIPWIRE: fetched {fetched} != total {total}", flush=True)
        sys.exit(1)

    gcs = storage.Client()
    bucket = gcs.bucket(GCS_BUCKET)

    blob = bucket.blob(f"{GCS_PREFIX}/raw/{TARGET_DATE}/vessels.jsonl.gz")
    buf.seek(0)
    blob.upload_from_file(buf, content_type="application/gzip")
    blob.reload()

    finished_at = datetime.now(timezone.utc)
    meta = {
        "run_id": run_id,
        "run_mode": RUN_MODE,
        "collection_date": TARGET_DATE,
        "started_at": started_at.isoformat(),
        "finished_at": finished_at.isoformat(),
        "total_count": total,
        "fetched_count": fetched,
        "api_requests": client.request_count,
        "scrape_delay": SCRAPE_DELAY,
        "source_endpoint": "https://api.fiskeridir.no/vessel-api/api/v1/vessels",
        "raw_size_bytes": blob.size,
    }
    bucket.blob(f"{GCS_PREFIX}/raw/{TARGET_DATE}/meta.json").upload_from_string(
        json.dumps(meta, indent=2), content_type="application/json"
    )

    print(f"  raw size: {blob.size:,} bytes", flush=True)
    print(f"  runtime: {(finished_at - started_at).total_seconds():.1f}s", flush=True)


if __name__ == "__main__":
    main()
