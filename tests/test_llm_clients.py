"""Provider clients: failures become LLMError, and keys stay out of logs."""

import httpx
import pytest

from jobmatch_ai.config import Settings
from jobmatch_ai.llm.base import LLMError
from jobmatch_ai.llm.factory import make_llm
from jobmatch_ai.llm.groq_client import GroqClient
from jobmatch_ai.llm.ollama_client import OllamaClient

MESSAGES = [{"role": "user", "content": "hi"}]


def ollama_returning(response: httpx.Response) -> OllamaClient:
    client = OllamaClient("http://ollama.test", "llama")
    client._client = httpx.Client(
        base_url="http://ollama.test", transport=httpx.MockTransport(lambda _: response)
    )
    return client


def test_ollama_returns_content_and_usage() -> None:
    body = {"message": {"content": "{}"}, "prompt_eval_count": 7, "eval_count": 3}

    reply = ollama_returning(httpx.Response(200, json=body)).complete(MESSAGES)

    assert reply.content == "{}"
    assert (reply.usage.input_tokens, reply.usage.output_tokens) == (7, 3)


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(500),
        httpx.Response(200, text="not json"),
        httpx.Response(200, json={"error": "model not found"}),
    ],
)
def test_ollama_failures_become_llm_errors(response: httpx.Response) -> None:
    with pytest.raises(LLMError):
        ollama_returning(response).complete(MESSAGES)


def test_groq_rejected_key_becomes_llm_error_without_showing_the_key() -> None:
    client = GroqClient(api_key="gsk-secret", model="m", max_retries=0)
    client._client = client._client.with_options(
        http_client=httpx.Client(
            transport=httpx.MockTransport(
                lambda _: httpx.Response(401, json={"error": {"message": "Invalid API Key"}})
            )
        )
    )

    with pytest.raises(LLMError) as error:
        client.complete(MESSAGES)
    assert "gsk-secret" not in str(error.value)


def test_api_key_is_masked_and_missing_key_disables_the_llm() -> None:
    settings = Settings(_env_file=None, groq_api_key="gsk-secret")
    assert "gsk-secret" not in repr(settings)

    assert make_llm(Settings(_env_file=None, groq_api_key=None)) is None


def test_blank_key_disables_the_llm() -> None:
    # What a copied but unfilled .env.example gives.
    assert make_llm(Settings(_env_file=None, groq_api_key="")) is None
