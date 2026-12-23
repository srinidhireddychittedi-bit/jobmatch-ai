"""Counts every call to the LLM provider (metrics.py), without changing what the call does.

make_llm wraps each client it builds in a MeteredClient. One call here is one request to the
provider: "error" means the provider gave no answer (after the client's own retries). An
answer that later fails validation (structured.py) is an "ok" call whose tokens were spent.
"""

import time
from typing import Any

from jobmatch_ai.llm.base import ChatClient, ChatTurn, LLMResponse, Message
from jobmatch_ai.llm.pricing import estimate_cost_usd
from jobmatch_ai.metrics import RECORDER, Recorder


class MeteredClient:
    def __init__(self, inner: ChatClient, purpose: str, recorder: Recorder = RECORDER) -> None:
        self.inner = inner
        self.purpose = purpose
        self.recorder = recorder
        self.model = inner.model

    def _record(self, start: float, model: str, response: LLMResponse | ChatTurn | None) -> None:
        latency_ms = (time.perf_counter() - start) * 1000
        if response is None:
            self.recorder.llm_call(self.purpose, model, False, 0, 0, latency_ms, 0.0)
            return
        usage = response.usage
        self.recorder.llm_call(
            self.purpose, model, True, usage.input_tokens, usage.output_tokens, latency_ms,
            estimate_cost_usd(response.model or model, usage),
        )  # fmt: skip

    def complete(
        self,
        messages: list[Message],
        *,
        json_schema: dict[str, Any] | None = None,
        schema_name: str = "response",
    ) -> LLMResponse:
        start = time.perf_counter()
        try:
            response = self.inner.complete(
                messages, json_schema=json_schema, schema_name=schema_name
            )
        except Exception:
            self._record(start, self.model, None)
            raise
        self._record(start, self.model, response)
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
        start = time.perf_counter()
        try:
            turn = self.inner.chat(
                messages, tools, tool_choice=tool_choice, max_tokens=max_tokens, timeout=timeout
            )
        except Exception:
            self._record(start, self.model, None)
            raise
        self._record(start, self.model, turn)
        return turn
