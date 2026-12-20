"""Ollama (local models) implementation of LLMClient, via its native HTTP API.

Docs: https://github.com/ollama/ollama/blob/main/docs/api.md#generate-a-chat-completion
The `format` field accepts a JSON Schema to constrain the output.

Plain httpx instead of another SDK: it's one POST request.
"""

from typing import Any

import httpx

from jobmatch_ai.llm.base import LLMError, LLMResponse, LLMUnavailableError, Message, Usage


class OllamaClient:
    def __init__(self, base_url: str, model: str, timeout: float = 120.0) -> None:
        self.model = model
        self._client = httpx.Client(base_url=base_url, timeout=timeout)

    def complete(
        self,
        messages: list[Message],
        *,
        json_schema: dict[str, Any] | None = None,
        schema_name: str = "response",
    ) -> LLMResponse:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": 0},
        }
        if json_schema is not None:
            body["format"] = json_schema
        try:
            response = self._client.post("/api/chat", json=body)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise LLMUnavailableError(f"ollama request failed: {exc}") from exc

        try:
            data = response.json()
            content = data["message"]["content"]
        except (ValueError, KeyError, TypeError) as exc:
            raise LLMError(f"unexpected ollama response: {response.text[:200]!r}") from exc
        return LLMResponse(
            content=content,
            # Ollama reports token counts as prompt_eval_count / eval_count.
            usage=Usage(data.get("prompt_eval_count", 0), data.get("eval_count", 0)),
            model=data.get("model", self.model),
        )
