"""Arbeitnow: jobs mostly in Germany and Europe, many remote.

API docs: https://www.arbeitnow.com/blog/job-board-api
Terms (from the API's meta.terms, checked 2026-12-05): free public API,
"please do not abuse", link back to the site, commercial use needs an
agreement. The feed is updated hourly; 300 jobs per page.
"""

import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from jobmatch_ai.ingest.connectors.base import (
    Connector,
    FetchResult,
    RawJob,
    map_employment_type,
    parse_items,
)
from jobmatch_ai.ingest.http import get_json

# Arbeitnow mixes experience levels into job_types ("Entry", "Mid", "Experienced").
_LEVELS = {"entry": "junior", "junior": "junior", "mid": "mid", "senior": "senior"}


class ArbeitnowConnector(Connector):
    name = "arbeitnow"
    base_url = "https://www.arbeitnow.com"
    terms_url = "https://www.arbeitnow.com/blog/job-board-api"
    attribution = "Job listing from Arbeitnow (arbeitnow.com)"
    min_sync_interval = timedelta(hours=3)

    api_url = "https://www.arbeitnow.com/api/job-board-api"

    def __init__(
        self,
        max_pages: int = 3,
        pause_seconds: float = 1.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        # Newest jobs come first, so a few pages cover everything new since the
        # last sync. The cap keeps one sync from crawling the whole archive.
        self.max_pages = max_pages
        self.pause_seconds = pause_seconds  # be gentle between page requests
        self._sleep = sleep

    def fetch(self, client: httpx.Client) -> FetchResult:
        jobs: list[RawJob] = []
        skipped = 0
        for page in range(1, self.max_pages + 1):
            data = get_json(client, self.api_url, params={"page": page})
            page_jobs, page_skipped = parse_items(data["data"], self.parse)
            jobs += page_jobs
            skipped += page_skipped
            if not data.get("links", {}).get("next"):
                # Last page reached. A skipped posting still exists, so it isn't "missing".
                return FetchResult(jobs, complete=skipped == 0, skipped=skipped)
            self._sleep(self.pause_seconds)
        return FetchResult(jobs, complete=False, skipped=skipped)  # stopped at the page cap

    @staticmethod
    def parse(item: dict[str, Any]) -> RawJob:
        job_types = [str(t) for t in item.get("job_types") or []]
        seniority = next((_LEVELS[t.lower()] for t in job_types if t.lower() in _LEVELS), None)
        return RawJob(
            external_id=item["slug"],
            title=item["title"].strip(),
            company_name=item["company_name"].strip(),
            description_html=item.get("description") or "",
            url=item["url"],
            location=item.get("location") or None,
            posted_at=datetime.fromtimestamp(item["created_at"], tz=UTC),
            # `remote: true` is explicit; `false` doesn't tell onsite from hybrid,
            # so we leave it unknown and let extraction decide.
            remote_type="remote" if item.get("remote") else None,
            employment_type=map_employment_type(job_types),
            seniority=seniority,
            tags=list(item.get("tags") or []),
        )
