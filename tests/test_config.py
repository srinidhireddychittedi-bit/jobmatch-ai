"""Tests for settings loading and validation."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from jobmatch_ai.config import Settings
from jobmatch_ai.ingest.sync import EMBED_COMMIT_EVERY


def test_environment_variable_overrides_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JOBMATCH_LOG_LEVEL", "DEBUG")

    assert Settings().log_level == "DEBUG"


def test_invalid_log_level_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JOBMATCH_LOG_LEVEL", "LOUD")

    with pytest.raises(ValidationError, match="log_level"):
        Settings()


def test_secrets_can_come_from_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Docker Compose mounts secrets as files in /run/secrets; they never appear in
    `docker inspect` or the environment of child processes."""
    from jobmatch_ai.config import get_settings

    (tmp_path / "jobmatch_jwt_secret").write_text("s" * 40 + "\n")
    (tmp_path / "jobmatch_database_url").write_text("postgresql+psycopg://u:p@db:5432/x")
    monkeypatch.setenv("JOBMATCH_SECRETS_DIR", str(tmp_path))
    monkeypatch.delenv("JOBMATCH_DATABASE_URL", raising=False)
    get_settings.cache_clear()
    try:
        settings = get_settings()
        assert settings.jwt_secret is not None
        assert settings.jwt_secret.get_secret_value() == "s" * 40
        assert settings.database_url == "postgresql+psycopg://u:p@db:5432/x"
        assert "s" * 40 not in repr(settings)
    finally:
        get_settings.cache_clear()


def test_an_environment_variable_wins_over_a_secret_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "jobmatch_log_level").write_text("ERROR")
    monkeypatch.setenv("JOBMATCH_LOG_LEVEL", "DEBUG")

    assert Settings(_env_file=None, _secrets_dir=tmp_path).log_level == "DEBUG"


def test_production_refuses_a_missing_or_short_signing_secret() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        Settings(_env_file=None, environment="production", jwt_secret="short")
    assert Settings(_env_file=None, environment="production", jwt_secret="x" * 32)


def test_the_embedding_batch_size_is_the_one_whose_search_results_were_checked() -> None:
    # A new batch size, chunk size or model needs a new run of
    # experiments/embedding_batch_retrieval.py (docs/fix-plan-7c.md, item 7).
    settings = Settings(_env_file=None)
    newest = max(Path("evals/results").glob("embedding_batch_retrieval_*.json"))
    checked = json.loads(newest.read_text())
    assert f"b{settings.embedding_batch_size}" in checked["comparisons"]
    assert checked["configuration"]["chunk"] == EMBED_COMMIT_EVERY
    assert checked["configuration"]["model"] == settings.embedding_model
