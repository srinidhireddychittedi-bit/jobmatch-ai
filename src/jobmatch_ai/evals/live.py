"""Measure calls to the real LLM provider. Never used by the automated tests or CI."""

import re
import time
from typing import Any

import groq
import httpx

from jobmatch_ai.config import get_settings
from jobmatch_ai.ingest.extraction import input_hash
from jobmatch_ai.llm.base import ChatTurn, LLMResponse, Message
from jobmatch_ai.llm.groq_client import GroqClient

LIMIT_HEADERS = "x-ratelimit-"


def redact(message: str) -> str:
    """Provider errors can name the account; keep that out of saved files."""
    return re.sub(r"(org|gsk)_\w+", r"\1_[hidden]", message)


class RecordingLLM:
    """A GroqClient that also records every HTTP attempt, its time and the limit headers."""

    def __init__(self, timeout: float, max_retries: int, model: str | None = None) -> None:
        settings = get_settings()
        if settings.groq_api_key is None:
            raise SystemExit("JOBMATCH_GROQ_API_KEY is not set")
        key = settings.groq_api_key.get_secret_value().strip()
        self.http: list[dict[str, Any]] = []
        self.calls: list[dict[str, Any]] = []
        self._inner = GroqClient(
            key,
            model or settings.extraction_model,
            timeout,
            max_retries,
            settings.llm_reasoning_effort,
        )
        self.model = self._inner.model
        self._inner._client = groq.Groq(
            api_key=key,
            timeout=timeout,
            max_retries=max_retries,
            http_client=httpx.Client(event_hooks={"response": [self._record]}),
        )

    def _record(self, response: httpx.Response) -> None:
        headers = {
            name: value
            for name, value in response.headers.items()
            if name.startswith(LIMIT_HEADERS) or name == "retry-after"
        }
        self.http.append({"status": response.status_code, **headers})

    @property
    def requests_left(self) -> int | None:
        """Requests left today, according to the provider's last answer."""
        left = self.http[-1].get(f"{LIMIT_HEADERS}remaining-requests") if self.http else None
        return int(left) if left is not None else None

    def complete(
        self,
        messages: list[Message],
        *,
        json_schema: dict[str, Any] | None = None,
        schema_name: str = "response",
    ) -> LLMResponse:
        started = time.perf_counter()
        call: dict[str, Any] = {"error": None}
        self.calls.append(call)
        try:
            response = self._inner.complete(
                messages, json_schema=json_schema, schema_name=schema_name
            )
        except Exception as exc:
            call["error"] = redact(f"{type(exc).__name__}: {exc}")
            raise
        finally:
            call["seconds"] = round(time.perf_counter() - started, 3)
        call["input_tokens"] = response.usage.input_tokens
        call["output_tokens"] = response.usage.output_tokens
        call["messages_hash"] = input_hash(messages)
        return response

    def chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]],
        *,
        tool_choice: str = "auto",
        max_tokens: int | None = None,
        timeout: float | None = None,
    ) -> ChatTurn:
        started = time.perf_counter()
        call: dict[str, Any] = {"error": None, "tool_choice": tool_choice}
        self.calls.append(call)
        try:
            turn = self._inner.chat(
                messages, tools, tool_choice=tool_choice, max_tokens=max_tokens, timeout=timeout
            )
        except Exception as exc:
            call["error"] = redact(f"{type(exc).__name__}: {exc}")
            raise
        finally:
            call["seconds"] = round(time.perf_counter() - started, 3)
        call["input_tokens"] = turn.usage.input_tokens
        call["output_tokens"] = turn.usage.output_tokens
        call["tool_calls"] = [c.name for c in turn.tool_calls]
        return turn
