import httpx

from meeopportunity_core.ingestion import (
    collect_opportunities,
    collect_opportunity_batch,
)
from meeopportunity_core.models import Opportunity


def test_collects_normalized_opportunities_without_duplicates():
    def respond(request):
        assert request.url.params["q"] == "funded PhD"
        return httpx.Response(
            200,
            json={
                "organic_results": [
                    {
                        "title": "  Funded PhD in Ecology  ",
                        "link": "https://euraxess.ec.europa.eu/jobs/123456#requirements",
                    },
                    {
                        "title": "PhD in Ecology",
                        "link": "https://euraxess.ec.europa.eu/jobs/123456",
                    },
                    {
                        "title": "PhD in Chemistry",
                        "link": "https://university.example/phd?id=2",
                    },
                ],
            },
        )

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        opportunities = collect_opportunities(
            "funded PhD", api_key="test-key", client=client
        )

    first, second = opportunities
    assert first.collected_at is not None
    assert first.collected_at == second.collected_at
    assert opportunities == [
        Opportunity(
            "Funded PhD in Ecology",
            "https://euraxess.ec.europa.eu/jobs/123456#requirements",
            None,
            source_provider="serpapi",
            collected_at=first.collected_at,
            source_page_type="job_offer",
        ),
        Opportunity(
            "PhD in Chemistry",
            "https://university.example/phd?id=2",
            None,
            source_provider="serpapi",
            collected_at=first.collected_at,
        ),
    ]


def test_collects_distinct_queries_and_deduplicates_across_responses():
    queries = []

    def respond(request):
        query = request.url.params["q"]
        queries.append(query)
        results = {
            "ecology": [
                {"title": "First title", "link": "https://university.example/phd#overview"},
            ],
            "chemistry": [
                {"title": "Duplicate", "link": "https://university.example/phd"},
                {"title": "Another offer", "link": "https://university.example/other"},
            ],
        }
        return httpx.Response(200, json={"organic_results": results[query]})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        opportunities = collect_opportunity_batch(
            [" ecology ", "chemistry", "ecology"], api_key="test-key", client=client
        )

    assert queries == ["ecology", "chemistry"]
    assert [result.title for result in opportunities] == ["First title", "Another offer"]
    assert opportunities[0].source_url == "https://university.example/phd#overview"
