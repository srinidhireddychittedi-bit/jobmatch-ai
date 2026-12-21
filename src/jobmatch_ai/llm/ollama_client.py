"""Ollama (local models) implementation of LLMClient, via its native HTTP API.

Docs: https://github.com/ollama/ollama/blob/main/docs/api.md#generate-a-chat-completion
The `format` field accepts a JSON Schema to constrain the output.
Tool calling: https://docs.ollama.com/capabilities/tool-calling

Plain httpx instead of another SDK: it's one POST request.
"""

import json
from typing import Any

import httpx

from jobmatch_ai.llm.base import (
    ChatTurn,
    LLMError,
    LLMResponse,
    LLMUnavailableError,
    Message,
    ToolCall,
    Usage,
)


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

    def chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]],
        *,
        tool_choice: str = "auto",
        max_tokens: int | None = None,
        timeout: float | None = None,
    ) -> ChatTurn:
        """Ollama differs from the OpenAI format in three ways: arguments are an object, not
        JSON text; calls have no ids; a tool result names its tool in `tool_name`. Ollama has
        no `tool_choice`, so "none" simply offers no tools."""
        outgoing = []
        for message in messages:
            if message.get("tool_calls"):
                sent = [
                    {"function": {"name": c["function"]["name"],
                                  "arguments": json.loads(c["function"]["arguments"] or "{}")}}
                    for c in message["tool_calls"]
                ]  # fmt: skip
                message = {**message, "tool_calls": sent}
            if message.get("role") == "tool":
                message = {"role": "tool", "tool_name": message.get("name"),
                           "content": message["content"]}  # fmt: skip
            outgoing.append(message)
        options: dict[str, Any] = {"temperature": 0}
        if max_tokens is not None:
            options["num_predict"] = max_tokens
        body = {
            "model": self.model,
            "messages": outgoing,
            "tools": tools if tool_choice != "none" else [],
            "stream": False,
            "options": options,
        }
        try:
            response = self._client.post("/api/chat", json=body, timeout=timeout)
            response.raise_for_status()
            data = response.json()
            reply = data["message"]
            calls = [
                ToolCall(
                    id=f"call_{i}",
                    name=str(c["function"]["name"]),
                    arguments=json.dumps(c["function"].get("arguments") or {}),
                )
                for i, c in enumerate(reply.get("tool_calls") or [])
            ]
        except httpx.HTTPError as exc:
            raise LLMUnavailableError(f"ollama request failed: {exc}") from exc
        except (ValueError, KeyError, TypeError) as exc:
            raise LLMError(f"unexpected ollama response: {response.text[:200]!r}") from exc
        return ChatTurn(
            reply.get("content") or "",
            calls,
            Usage(data.get("prompt_eval_count", 0), data.get("eval_count", 0)),
            data.get("model", self.model),
        )
