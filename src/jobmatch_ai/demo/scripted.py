"""Stand-ins for the LLM in the recorded walkthrough. Nothing here contacts a provider.

ScriptedModel plays a fixed script, so the walkthrough shows what the application does with a
model's decisions (tool calls, grounding, the write guard) without claiming anything about what
a real model would decide. Every reply it produces is labelled with the model name
"scripted-demo". DownModel fails every call, as a provider outage would.
"""

import json
from collections.abc import Callable, Sequence
from typing import Any

from jobmatch_ai.llm.base import (
    ChatTurn,
    LLMResponse,
    LLMUnavailableError,
    Message,
    ToolCall,
    Usage,
)

MODEL = "scripted-demo"
# A script item: text (the answer), (tool, arguments) (a tool call), a dict (a JSON answer to a
# structured request), or a function of the messages so far that returns one of those.
Item = str | tuple[str, dict[str, Any]] | dict[str, Any] | Callable[[list[Message]], Any]


class ScriptedModel:
    model = MODEL

    def __init__(self, script: Sequence[Item]) -> None:
        self.script = list(script)
        self.requests: list[list[Message]] = []  # what the application sent, for the record

    def _next(self, messages: list[Message]) -> Any:
        self.requests.append([dict(m) for m in messages])
        if not self.script:
            raise LLMUnavailableError("the script has ended")
        item = self.script.pop(0)
        return item(messages) if callable(item) else item

    def chat(self, messages: list[Message], tools: list[dict[str, Any]], **_: Any) -> ChatTurn:
        item = self._next(messages)
        if isinstance(item, tuple):
            call = ToolCall(f"scripted-{len(self.requests)}", item[0], json.dumps(item[1]))
            return ChatTurn("", [call], Usage(), MODEL)
        return ChatTurn(str(item), [], Usage(), MODEL)

    def complete(self, messages: list[Message], **_: Any) -> LLMResponse:
        item = self._next(messages)
        content = item if isinstance(item, str) else json.dumps(item)
        return LLMResponse(content=content, usage=Usage(), model=MODEL)


class DownModel:
    """Every call fails, as during a provider outage."""

    model = "unavailable-provider"

    def chat(self, *args: Any, **kwargs: Any) -> ChatTurn:
        raise LLMUnavailableError("simulated outage")

    def complete(self, *args: Any, **kwargs: Any) -> LLMResponse:
        raise LLMUnavailableError("simulated outage")
