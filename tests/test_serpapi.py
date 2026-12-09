from datetime import UTC, datetime

import httpx
import pytest

from meeopportunity_core.models import Opportunity
from meeopportunity_core.sources.serpapi import SerpApiError, search_opportunities


def test_returns_normalized_organic_results():
    def respond(request):
        assert request.method == "GET"
        assert request.url.host == "serpapi.com"
        assert request.url.path == "/search.json"
        assert dict(request.url.params) == {
            "engine": "google",
            "q": "funded PhD",
            "api_key": "test-key",
        }
        return httpx.Response(
            200,
            json={
                "organic_results": [
                    {"title": "  Funded PhD  ", "link": "https://university.example/phd"},
                    {"title": "Missing link"},
                    {"title": "Invalid link", "link": "javascript:void(0)"},
                ],
            },
        )

    before = datetime.now(UTC)
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        results = search_opportunities("funded PhD", api_key="test-key", client=client)

    (result,) = results
    assert result.collected_at is not None
    assert result.collected_at.utcoffset() == UTC.utcoffset(None)
    assert before <= result.collected_at <= datetime.now(UTC)
    assert result == Opportunity(
        "Funded PhD",
        "https://university.example/phd",
        None,
        source_provider="serpapi",
        collected_at=result.collected_at,
    )


def test_returns_empty_list_when_google_finds_no_results():
    response = httpx.Response(
        200,
        json={
            "search_metadata": {"status": "Success"},
            "search_information": {"organic_results_state": "Fully empty"},
            "error": "No results",
        },
    )
    with httpx.Client(transport=httpx.MockTransport(lambda request: response)) as client:
        assert search_opportunities("funded PhD", api_key="test-key", client=client) == []


@pytest.mark.parametrize(
    "status, body",
    [(429, {"error": "Quota exhausted"}), (200, {"error": "Provider error: test-key"})],
)
def test_raises_provider_error_without_exposing_key(status, body):
    def respond(request):
        return httpx.Response(status, json=body)

    with (
        httpx.Client(transport=httpx.MockTransport(respond)) as client,
        pytest.raises(SerpApiError) as error,
    ):
        search_opportunities("funded PhD", api_key="test-key", client=client)

    assert "test-key" not in str(error.value)
    assert error.value.__cause__ is None
