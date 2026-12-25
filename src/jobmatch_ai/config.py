"""Application settings, read from environment variables (and a local .env file).

Docs: https://docs.pydantic.dev/latest/concepts/pydantic_settings/

Every setting has the prefix JOBMATCH_, e.g. JOBMATCH_LOG_LEVEL=DEBUG.
Real environment variables win over values in .env, so production never
depends on a file that might be left lying around.

Secrets can also come from files: with JOBMATCH_SECRETS_DIR=/run/secrets, the file
/run/secrets/jobmatch_jwt_secret holds JOBMATCH_JWT_SECRET (Docker Compose secrets mount them
there). A file isn't shown by `docker inspect` or inherited by child processes, as an
environment variable would be. Order: environment variable, then .env, then the secret file.
"""

import ipaddress
import os
from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from jobmatch_ai.recommendations.weights import DEFAULT_WEIGHTS

# The connectors' names (ingest/connectors) and "demo", the synthetic dataset (demo/seed.py).
KNOWN_SOURCES = ("remotive", "arbeitnow", "jobicy", "demo")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="JOBMATCH_",
        env_file=".env",
        env_file_encoding="utf-8",
        # Ignore unrelated keys in .env (e.g. POSTGRES_PASSWORD used by docker-compose).
        extra="ignore",
    )

    # "local" | "test" | "production": lets code make small environment-specific choices.
    environment: Literal["local", "test", "production"] = "local"

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # SQLAlchemy URL using the psycopg (v3) driver. Used from Phase 1 onwards.
    database_url: str = Field(
        default="postgresql+psycopg://jobmatch:jobmatch@localhost:5432/jobmatch",
    )

    # --- LLM -------------------------------------------------------------------
    # "none" runs everything that doesn't strictly need an LLM (ingestion still
    # works; LLM extraction is skipped). See jobmatch_ai/llm/factory.py.
    llm_provider: Literal["groq", "ollama", "none"] = "groq"
    # SecretStr: printed as '**********' in logs and reprs, so it can't leak by accident.
    groq_api_key: SecretStr | None = None
    # Groq model IDs: https://console.groq.com/docs/models
    # gpt-oss-20b supports strict JSON-schema structured outputs and is the
    # cheapest model that does, which suits high-volume extraction.
    extraction_model: str = "openai/gpt-oss-20b"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1"
    llm_timeout_seconds: float = 60.0
    # The Groq SDK retries 429/5xx itself, waiting as long as Retry-After says.
    # With a per-minute token limit, a few retries ride out the limit instead
    # of failing the call. (The original project's first run used the SDK default of 2.)
    llm_max_retries: int = 5
    # gpt-oss models "think" before answering, and that reasoning counts
    # against the output budget and the rate limit. Extraction is a factual
    # task, so "low" is enough. Set to "" to use the provider's default.
    llm_reasoning_effort: Literal["", "low", "medium", "high"] = "low"

    # --- Embeddings ------------------------------------------------------------
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    # Texts the model embeds at once; FastEmbed's own default is 256. Peak memory grows with it.
    # Measured in the API container on 64 synthetic 2,000-character texts: 64 -> 2,050 MB,
    # 16 -> 679 MB, about 9% slower, vectors equal to within 5e-4
    # (evals/results/embedding_batch_20261223_183128_c76b38f-dirty.md).
    embedding_batch_size: int = Field(default=16, ge=1, le=256)

    # --- Search ----------------------------------------------------------------
    # LLM for reading filters out of a typed query. Empty = extraction_model.
    query_model: str = ""
    # A person is waiting, so give up quickly and let the rule-based parser answer.
    query_timeout_seconds: float = 5.0
    # Cross-encoder for optional reranking (FastEmbed TextCrossEncoder name).
    # Empty disables reranking: requests asking for it get the normal order.
    rerank_model: str = "Xenova/ms-marco-MiniLM-L-6-v2"

    # --- Recommendations ---------------------------------------------------------
    # "weighted": several features. "vector": only the similarity to the profile.
    recommendation_ranking: Literal["vector", "weighted"] = "weighted"
    # JSON, e.g. {"semantic": 0.8, "location": 0.2}. Left out = 0; scaled to add up to 1.
    recommendation_weights: dict[str, float] = DEFAULT_WEIGHTS

    @field_validator("recommendation_weights")
    @classmethod
    def check_weights(cls, weights: dict[str, float]) -> dict[str, float]:
        if unknown := set(weights) - set(DEFAULT_WEIGHTS):
            raise ValueError(f"unknown features: {sorted(unknown)}")
        total = sum(weights.values())
        if min(weights.values(), default=0) < 0 or not 0 < total < float("inf"):
            raise ValueError("weights must not be negative, and one must be above 0")
        return {name: weights.get(name, 0.0) / total for name in DEFAULT_WEIGHTS}

    # --- Career assistant ----------------------------------------------------------
    # The model that chooses tools and writes answers. Empty = extraction_model.
    agent_model: str = ""

    # --- Sign-in -----------------------------------------------------------------
    # Signs the session tokens. Required in production: at least 32 characters, e.g. from
    # `openssl rand -hex 32`. Elsewhere, if empty, a random one is made at each start.
    jwt_secret: SecretStr | None = None
    session_hours: int = Field(default=8, ge=1, le=720)
    # Web pages at these origins may send changes with the session cookie. Others get 403.
    # Port 3100 (web/package.json), not Next's default 3000: Next moves to another port when
    # 3000 is taken, and changes from that unlisted origin would all be refused.
    web_origins: list[str] = ["http://localhost:3100", "http://127.0.0.1:3100"]
    # Addresses of proxies whose X-Forwarded-For header we believe (docs/security.md). Empty:
    # the client's address is the connection's. Never list a proxy that passes on what
    # browsers send, such as Next.js on its own.
    # An entry is an address or a network ("172.30.0.0/24"), for proxies with changing
    # addresses inside a private container network (docker-compose.prod.yml).
    trusted_proxies: list[str] = []

    @field_validator("trusted_proxies")
    @classmethod
    def valid_networks(cls, value: list[str]) -> list[str]:
        for entry in value:
            ipaddress.ip_network(entry, strict=False)  # ValueError names the bad entry
        return value

    # --- Limits (docs/security.md) ---------------------------------------------------
    rate_limits_enabled: bool = True
    # Overrides of ratelimit.DEFAULT_LIMITS as {"name": [count, seconds]}.
    rate_limits: dict[str, tuple[int, int]] = {}
    # Assistant answers one user may have running at the same time, over all conversations.
    max_concurrent_turns: int = Field(default=2, ge=1, le=10)
    # Reading one résumé file; a slow or hostile file is stopped after this.
    resume_parse_seconds: float = Field(default=10.0, gt=0, le=120)

    @field_validator("rate_limits")
    @classmethod
    def positive_limits(cls, value: dict[str, tuple[int, int]]) -> dict[str, tuple[int, int]]:
        for name, (count, seconds) in value.items():
            if count < 1 or not 1 <= seconds <= 7 * 86400:
                raise ValueError(f"rate limit {name}: count >= 1, seconds between 1 and 604800")
        return value

    @model_validator(mode="after")
    def check_production(self) -> Self:
        """The app doesn't start in production without its own signing secret."""
        if self.environment == "production":
            secret = self.jwt_secret.get_secret_value() if self.jwt_secret else ""
            if len(secret) < 32:
                raise ValueError("JOBMATCH_JWT_SECRET must be set, at least 32 characters")
        return self

    # --- Ingestion -------------------------------------------------------------
    # Jobs without an explicit expiry are expired this many days after posting.
    job_max_age_days: int = 60
    # The sources that are synced and whose jobs are shown, e.g. ["demo"] or ["remotive",
    # "jobicy"]. None: all of them. A source left out is neither fetched nor shown in search,
    # recommendations and job pages, even if its jobs are already stored.
    job_sources: list[str] | None = None

    @field_validator("job_sources")
    @classmethod
    def known_sources(cls, value: list[str] | None) -> list[str] | None:
        if value is not None and (unknown := set(value) - set(KNOWN_SOURCES)):
            raise ValueError(f"unknown job sources: {sorted(unknown)}; known: {KNOWN_SOURCES}")
        return value

    # --- Portfolio demonstration (docs/demo-mode.md) -----------------------------------
    # A public, read-only demonstration: only search, job pages and the recorded walkthrough
    # answer; accounts, résumés, the assistant and the LLM are switched off in the API itself.
    demo_mode: bool = False

    # --- Operations (metrics.py, maintenance.py; docs/operations.md, docs/privacy.md) -------
    # How often each API process adds its request and LLM counts to the database. 0: never
    # (the counts stay in memory; for tests).
    metrics_flush_seconds: float = Field(default=60.0, ge=0, le=3600)
    # Retention, in days. 0 keeps the data forever. Applied by `python -m
    # jobmatch_ai.maintenance cleanup` (the worker runs it after each sync with --cleanup).
    retention_query_log_days: int = Field(default=90, ge=0)
    retention_conversation_days: int = Field(default=180, ge=0)
    retention_impression_days: int = Field(default=180, ge=0)
    retention_metrics_days: int = Field(default=90, ge=0)
    retention_ingest_run_days: int = Field(default=365, ge=0)
    # Ended sign-in sessions (expired or signed out) are kept this long, for support questions.
    retention_session_days: int = Field(default=30, ge=0)


@lru_cache
def get_settings() -> Settings:
    """Return the settings, built once per process.

    Wrapped in a function (rather than a module-level global) so tests can
    clear the cache with `get_settings.cache_clear()` after changing env vars.
    """
    return Settings(_secrets_dir=os.environ.get("JOBMATCH_SECRETS_DIR") or None)
