"""Groq implementation of LLMClient.

Docs:
  Quickstart / chat: https://console.groq.com/docs/quickstart
  Structured outputs: https://console.groq.com/docs/structured-outputs
  Models:            https://console.groq.com/docs/models

  Tool use:          https://console.groq.com/docs/tool-use

Retries: the official SDK already retries connection errors, 429s and 5xx
responses with exponential backoff (`max_retries`). We don't add a second
retry layer on top, which would multiply the attempts. The agent sets
max_retries=0 and retries itself, because the SDK may wait up to a minute.
"""

import json
import re
from typing import Any

import groq

from jobmatch_ai.llm.base import (
    ChatTurn,
    LLMError,
    LLMResponse,
    LLMUnavailableError,
    MalformedOutputError,
    Message,
    ToolCall,
    Usage,
)


class GroqClient:
    def __init__(
        self,
        api_key: str,
        model: str,
        timeout: float = 60.0,
        max_retries: int = 5,
        reasoning_effort: str = "",
    ) -> None:
        self.model = model
        self.reasoning_effort = reasoning_effort
        self._client = groq.Groq(api_key=api_key, timeout=timeout, max_retries=max_retries)

    def complete(
        self,
        messages: list[Message],
        *,
        json_schema: dict[str, Any] | None = None,
        schema_name: str = "response",
    ) -> LLMResponse:
        kwargs: dict[str, Any] = {}
        if self.reasoning_effort:
            kwargs["reasoning_effort"] = self.reasoning_effort
        if json_schema is not None:
            # strict=True: the model's output is constrained to the schema.
            # Requires every property to be listed in "required" and
            # additionalProperties=false (see structured.strict_json_schema).
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": schema_name, "schema": json_schema, "strict": True},
            }
        try:
            response = self._client.chat.completions.create(
                model=self.model,
                messages=messages,  # type: ignore[arg-type]
                temperature=0,  # extraction should be repeatable, not creative
                **kwargs,
            )
        except groq.BadRequestError as exc:  # about this input, e.g. json_validate_failed
            raise LLMError(f"groq rejected the request: {exc}") from exc
        except groq.APIError as exc:
            raise LLMUnavailableError(f"groq request failed: {exc}") from exc

        usage = Usage()
        if response.usage is not None:
            usage = Usage(response.usage.prompt_tokens, response.usage.completion_tokens)
        return LLMResponse(
            content=response.choices[0].message.content or "",
            usage=usage,
            model=response.model,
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
        kwargs: dict[str, Any] = {}
        if self.reasoning_effort:
            kwargs["reasoning_effort"] = self.reasoning_effort
        if max_tokens is not None:
            kwargs["max_completion_tokens"] = max_tokens
        if timeout is not None:
            kwargs["timeout"] = timeout
        try:
            # Plain dicts match the SDK's TypedDicts at runtime; mypy can't pick an overload.
            response = self._client.chat.completions.create(  # type: ignore[call-overload]
                model=self.model,
                messages=messages,
                tools=tools,
                tool_choice=tool_choice,
                parallel_tool_calls=False,  # one call at a time keeps the loop easy to follow
                temperature=0,
                **kwargs,
            )
        except groq.BadRequestError as exc:
            salvaged = salvage_tool_call(exc.body, tools)
            if salvaged is not None:
                return ChatTurn("", [salvaged], Usage(), self.model)
            if _error_code(exc.body) in ("tool_use_failed", "output_parse_failed"):
                raise MalformedOutputError(f"groq couldn't parse the output: {exc}") from exc
            raise LLMError(f"groq rejected the request: {exc}") from exc
        except groq.APIStatusError as exc:
            raise LLMUnavailableError(
                f"groq request failed: {exc}", _retry_after(exc.response.headers)
            ) from exc
        except groq.APIError as exc:  # timeouts and connection errors
            raise LLMUnavailableError(f"groq request failed: {exc}") from exc

        message = response.choices[0].message
        calls = [
            ToolCall(id=call.id, name=call.function.name, arguments=call.function.arguments)
            for call in (message.tool_calls or [])
        ]
        usage = Usage()
        if response.usage is not None:
            usage = Usage(response.usage.prompt_tokens, response.usage.completion_tokens)
        return ChatTurn(message.content or "", calls, usage, response.model)


def _retry_after(headers: Any) -> float | None:
    try:
        return float(headers.get("retry-after"))
    except (TypeError, ValueError):
        return None


def _error_code(body: object) -> str | None:
    error = body.get("error", body) if isinstance(body, dict) else None
    return error.get("code") if isinstance(error, dict) else None


_CHANNEL_TAG = re.compile(r"<\|.*$")


def salvage_tool_call(body: object, tools: list[dict[str, Any]]) -> ToolCall | None:
    """Recover a tool call that gpt-oss wrote with a stray tag in its name.

    The original project's evaluation found the model calling "respond<|channel|>commentary".
    Groq rejects that (code tool_use_failed) but returns the generation. If the name without
    the tag is one of the offered tools, that is the call the model meant. Its arguments are
    validated like any other, so nothing unchecked gets through.
    """
    error = body.get("error", body) if isinstance(body, dict) else None
    if not isinstance(error, dict) or error.get("code") != "tool_use_failed":
        return None
    try:
        generation = json.loads(error.get("failed_generation") or "")
        if isinstance(generation, list):
            generation = generation[0]
        name = _CHANNEL_TAG.sub("", str(generation["name"])).strip()
        arguments = generation.get("arguments", generation.get("parameters", {}))
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        return None
    if name not in {tool["function"]["name"] for tool in tools} or not isinstance(arguments, dict):
        return None
    return ToolCall(id="salvaged-call", name=name, arguments=json.dumps(arguments))
