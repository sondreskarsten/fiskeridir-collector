"""Client for Fiskeridirektoratet vessel-api.

Open REST API, no auth. Paginates 30 vessels per page (server-enforced).
Total count returned in x-totalcount header on any page response.
"""

import time
import requests


BASE = "https://api.fiskeridir.no/vessel-api/api/v1"


class FiskeridirClient:

    def __init__(self, delay=0.2, max_retries=5):
        self.delay = delay
        self.max_retries = max_retries
        self.request_count = 0
        self._session = requests.Session()
        self._session.headers.update({
            "User-Agent": "fiskeridir-collector/2.0 (sondre@skarsten.no)",
            "Accept": "application/json",
        })

    def _get(self, path, params=None):
        for attempt in range(self.max_retries):
            r = self._session.get(f"{BASE}{path}", params=params, timeout=30)
            self.request_count += 1
            if r.status_code == 200:
                time.sleep(self.delay)
                return r
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep((attempt + 1) * 2)
                continue
            r.raise_for_status()
        r.raise_for_status()

    def total_count(self):
        r = self._get("/vessels", params={"page": 1, "per_page": 30})
        return int(r.headers.get("x-totalcount", "0"))

    def fetch_page(self, page):
        r = self._get("/vessels", params={"page": page, "per_page": 30})
        return r.json()

    def iter_all(self):
        page = 1
        while True:
            batch = self.fetch_page(page)
            if not batch:
                return
            for v in batch:
                yield v
            if len(batch) < 30:
                return
            page += 1
