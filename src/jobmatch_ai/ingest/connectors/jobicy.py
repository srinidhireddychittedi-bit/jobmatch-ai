"""Jobicy: remote jobs, with structured salary and seniority for some postings.

API docs: https://github.com/Jobicy/remote-jobs-api
Terms (from the API's friendlyNotice and docs, checked 2026-12-20): credit
Jobicy with a direct link to the source; application buttons must go to
the original job URL; sync at most hourly and not at minute 00. No approval needed.
"""

import time
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

import httpx

from jobmatch_ai.ingest.connectors.base import (
    Connector,
    FetchResult,
    RawJob,
    annualize,
    map_employment_type,
    parse_items,
)
from jobmatch_ai.ingest.http import get_json

# jobLevel values seen in the feed -> ours. "Any" and unknown values -> None.
# "Director" is left out: Jobicy also gives it to customer success and event managers
# (48 of 96 postings on 2026-12-20). A real director is recognised by the title.
_LEVELS = {
    "internship": "intern",
    "entry-level": "junior",
    "junior": "junior",
    "midweight": "mid",
    "mid-level": "mid",
    "senior": "senior",
    "lead": "lead",
}


class JobicyConnector(Connector):
    name = "jobicy"
    base_url = "https://jobicy.com"
    terms_url = "https://github.com/Jobicy/remote-jobs-api"
    attribution = "Job listing from Jobicy (jobicy.com)"
    min_sync_interval = timedelta(hours=1)

    api_url = "https://jobicy.com/api/jobs"

    def __init__(
        self,
        max_pages: int = 3,
        pause_seconds: float = 1.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.max_pages = max_pages
        self.pause_seconds = pause_seconds
        self._sleep = sleep

    def fetch(self, client: httpx.Client) -> FetchResult:
        jobs: list[RawJob] = []
        skipped = 0
        params: dict[str, Any] = {"count": 100}
        for _ in range(self.max_pages):
            data = get_json(client, self.api_url, params=params)
            page_jobs, page_skipped = parse_items(data["jobs"], self.parse)
            jobs += page_jobs
            skipped += page_skipped
            # Cursor pagination: the response says where the next page starts.
            if not data.get("hasMore") or not data.get("nextCursor"):
                break
            params = {"count": 100, "cursor": data["nextCursor"]}
            self._sleep(self.pause_seconds)
        # Never complete, even on the last page: the feed only covers the last seven
        # days, and Jobicy's docs say a job that left it may still be open. These
        # jobs expire by their expiry date instead.
        return FetchResult(jobs, complete=False, skipped=skipped)

    @staticmethod
    def parse(item: dict[str, Any]) -> RawJob:
        # "Entry-Level, Junior" -> first recognised level.
        levels = [part.strip().lower() for part in (item.get("jobLevel") or "").split(",")]
        seniority = next((_LEVELS[level] for level in levels if level in _LEVELS), None)
        period = item.get("salaryPeriod")
        expiry = item.get("expiryDate")
        return RawJob(
            external_id=str(item["id"]),
            title=item["jobTitle"].strip(),
            company_name=item["companyName"].strip(),
            description_html=item.get("jobDescription") or "",
            url=item["url"],
            location=item.get("jobGeo") or None,
            posted_at=datetime.fromisoformat(item["pubDate"]),  # includes "+00:00"
            expires_at=datetime.fromisoformat(expiry) if expiry else None,
            remote_type="remote",  # Jobicy lists remote jobs only
            employment_type=map_employment_type(item.get("jobType") or []),
            seniority=seniority,
            # Salary keys are only present when the employer published a salary.
            salary_min=annualize(item.get("salaryMin"), period),
            salary_max=annualize(item.get("salaryMax"), period),
            currency=item.get("salaryCurrency") or None,
            tags=list(item.get("jobIndustry") or []),
        )
