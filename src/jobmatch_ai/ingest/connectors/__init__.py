"""Job source connectors and the registry of enabled ones."""

from jobmatch_ai.ingest.connectors.arbeitnow import ArbeitnowConnector
from jobmatch_ai.ingest.connectors.base import Connector, FetchResult, RawJob
from jobmatch_ai.ingest.connectors.jobicy import JobicyConnector
from jobmatch_ai.ingest.connectors.remotive import RemotiveConnector

__all__ = ["Connector", "FetchResult", "RawJob", "all_connectors", "enabled_connectors"]


def all_connectors() -> list[Connector]:
    return [RemotiveConnector(), ArbeitnowConnector(), JobicyConnector()]


def enabled_connectors(names: list[str] | None) -> list[Connector]:
    """The connectors JOBMATCH_JOB_SOURCES allows (None: all)."""
    return [c for c in all_connectors() if names is None or c.name in names]
