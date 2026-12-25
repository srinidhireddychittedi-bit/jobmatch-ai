"""Build the configured LLM client and embedder from settings."""

import logging

from jobmatch_ai.config import Settings
from jobmatch_ai.llm.base import ChatClient
from jobmatch_ai.llm.embeddings import Embedder, FastEmbedEmbedder
from jobmatch_ai.llm.groq_client import GroqClient
from jobmatch_ai.llm.metered import MeteredClient
from jobmatch_ai.llm.ollama_client import OllamaClient
from jobmatch_ai.search.rerank import FastEmbedReranker, Reranker

logger = logging.getLogger(__name__)


def make_llm(
    settings: Settings,
    model: str | None = None,
    *,
    timeout: float | None = None,
    max_retries: int | None = None,
    purpose: str = "other",
) -> ChatClient | None:
    """Return an LLM client, or None if no LLM is configured.

    Returning None (instead of raising) lets callers degrade gracefully:
    ingestion still stores jobs without LLM extraction. Every client is wrapped so its calls
    are counted under `purpose` (llm/metered.py). The public demonstration never has one,
    whatever the provider settings say.
    """
    if settings.demo_mode:
        return None
    client = _make_client(settings, model, timeout, max_retries)
    return None if client is None else MeteredClient(client, purpose)


def _make_client(
    settings: Settings, model: str | None, timeout: float | None, max_retries: int | None
) -> ChatClient | None:
    if settings.llm_provider == "groq":
        key = settings.groq_api_key.get_secret_value().strip() if settings.groq_api_key else ""
        if not key:
            logger.warning("JOBMATCH_GROQ_API_KEY is not set; LLM features are disabled")
            return None
        return GroqClient(
            api_key=key,
            model=model or settings.extraction_model,
            timeout=settings.llm_timeout_seconds if timeout is None else timeout,
            max_retries=settings.llm_max_retries if max_retries is None else max_retries,
            reasoning_effort=settings.llm_reasoning_effort,
        )
    if settings.llm_provider == "ollama":
        return OllamaClient(
            settings.ollama_base_url,
            model or settings.ollama_model,
            settings.llm_timeout_seconds if timeout is None else timeout,
        )
    return None


def make_reranker(settings: Settings) -> Reranker | None:
    return FastEmbedReranker(settings.rerank_model) if settings.rerank_model else None


def make_embedder(settings: Settings) -> Embedder:
    return FastEmbedEmbedder(settings.embedding_model, batch_size=settings.embedding_batch_size)
