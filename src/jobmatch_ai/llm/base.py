"""The small interface every LLM provider implements.

The rest of the app only talks to `LLMClient`, never to Groq or Ollama
directly. That's what lets us:
  - swap providers with one setting (JOBMATCH_LLM_PROVIDER),
  - use a scripted fake in tests, so tests never call a real API.

`typing.Protocol` means "anything with these methods counts" (structural
typing): the fake in tests doesn't need to inherit from anything.
"""

from dataclasses import dataclass
from typing import Any, Protocol

# A chat message in the common {"role": ..., "content": ...} shape.
Message = dict[str, Any]


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0

    def __add__(self, other: "Usage") -> "Usage":
        return Usage(
            self.input_tokens + other.input_tokens, self.output_tokens + other.output_tokens
        )


@dataclass
class LLMResponse:
    content: str
    usage: Usage
    model: str


class LLMError(Exception):
    """The provider failed (network, rate limit, server error) after its own retries."""


class LLMUnavailableError(LLMError):
    """The provider itself can't serve us (bad key, rate limit, outage), so the
    next call would very likely fail too. `retry_after`: seconds the provider asked us to wait."""

    def __init__(self, message: str, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class MalformedOutputError(LLMError):
    """The model wrote something the provider couldn't parse, such as a broken tool call."""


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: str  # JSON text, as the model wrote it. Never trusted before validation.


@dataclass
class ChatTurn:
    """One reply in a conversation with tools: text, or calls of tools, or both."""

    content: str
    tool_calls: list[ToolCall]
    usage: Usage
    model: str


class LLMClient(Protocol):
    model: str

    def complete(
        self,
        messages: list[Message],
        *,
        json_schema: dict[str, Any] | None = None,
        schema_name: str = "response",
    ) -> LLMResponse:
        """Return the model's reply.

        With `json_schema`, the provider is asked to constrain its output to
        that JSON Schema. Callers must still validate the result (see
        structured.py): constrained decoding is not a guarantee on every
        provider or model.
        """
        ...


class ChatClient(LLMClient, Protocol):
    """An LLM that can also call tools (the agent, phase 5)."""

    def chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]],
        *,
        tool_choice: str = "auto",
        max_tokens: int | None = None,
        timeout: float | None = None,
    ) -> ChatTurn:
        """`tools` in the OpenAI format. `tool_choice="none"` asks for a text answer."""
        ...
