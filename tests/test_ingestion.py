import httpx

from meeopportunity_core.ingestion import collect_opportunities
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
