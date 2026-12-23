"""Retry behaviour of ingest.http.get_json (no network, no real waiting)."""

import httpx
import pytest

from jobmatch_ai.ingest.http import SourceFetchError, backoff_seconds, get_json


def scripted_client(responses: list[httpx.Response | Exception]) -> httpx.Client:
    """Each request gets the next scripted response (or raises the next exception)."""
    queue = list(responses)

    def handler(request: httpx.Request) -> httpx.Response:
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_retries_server_errors_then_succeeds() -> None:
    waits: list[float] = []
    client = scripted_client(
        [httpx.Response(503), httpx.Response(502), httpx.Response(200, json={"ok": True})]
    )

    assert get_json(client, "https://x.test/", sleep=waits.append, jitter=lambda: 1.0) == {
        "ok": True
    }
    assert waits == [1.0, 2.0]  # exponential backoff, at the top of the jitter range


def test_honours_retry_after_header() -> None:
    waits: list[float] = []
    client = scripted_client(
        [httpx.Response(429, headers={"Retry-After": "7"}), httpx.Response(200, json=[])]
    )

    get_json(client, "https://x.test/", sleep=waits.append)

    assert waits == [7.0]


def test_retries_network_errors() -> None:
    waits: list[float] = []
    client = scripted_client([httpx.ConnectError("boom"), httpx.Response(200, json=[])])

    assert get_json(client, "https://x.test/", sleep=waits.append) == []


def test_does_not_retry_client_errors() -> None:
    waits: list[float] = []
    client = scripted_client([httpx.Response(403)])

    with pytest.raises(SourceFetchError, match="403"):
        get_json(client, "https://x.test/", sleep=waits.append)
    assert waits == []  # a 403 won't fix itself; don't hammer the source


def test_gives_up_after_max_attempts() -> None:
    client = scripted_client([httpx.Response(500)] * 3)

    with pytest.raises(SourceFetchError, match="after 3 attempts"):
        get_json(client, "https://x.test/", sleep=lambda _: None)


def test_non_json_success_response_is_a_source_error() -> None:
    client = scripted_client([httpx.Response(200, text="<html>Maintenance</html>")])

    with pytest.raises(SourceFetchError, match="not JSON"):
        get_json(client, "https://x.test/", sleep=lambda _: None)


def test_jitter_keeps_each_wait_between_half_and_all_of_the_backoff() -> None:
    for jitter, expected in [(0.0, [0.5, 1.0, 2.0]), (0.5, [0.75, 1.5, 3.0])]:
        waits: list[float] = []
        script: list[httpx.Response | Exception] = [httpx.Response(503)] * 3
        client = scripted_client([*script, httpx.Response(200, json=[])])
        fixed = lambda j=jitter: j  # noqa: E731
        get_json(client, "https://x.test/", attempts=4, sleep=waits.append, jitter=fixed)
        assert waits == expected


def test_backoff_is_capped() -> None:
    assert backoff_seconds(30, 1.0) == 30.0


def test_long_retry_after_stops_instead_of_hammering_or_waiting() -> None:
    """A source that asks for ten minutes gets them: we stop and come back on the next run."""
    waits: list[float] = []
    client = scripted_client([httpx.Response(429, headers={"Retry-After": "600"})])

    with pytest.raises(SourceFetchError, match="asked to wait 600 s"):
        get_json(client, "https://x.test/", sleep=waits.append)
    assert waits == []


def test_negative_or_garbled_retry_after_falls_back_to_backoff() -> None:
    for header in ["-5", "soon"]:
        waits: list[float] = []
        client = scripted_client(
            [httpx.Response(503, headers={"Retry-After": header}), httpx.Response(200, json=[])]
        )
        get_json(client, "https://x.test/", sleep=waits.append, jitter=lambda: 0.0)
        assert waits == [0.5]
