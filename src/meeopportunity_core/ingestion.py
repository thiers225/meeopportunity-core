import httpx

from .deduplication import deduplicate_opportunities
from .models import Opportunity
from .sources.serpapi import search_opportunities


def collect_opportunities(
    query: str,
    *,
    api_key: str,
    client: httpx.Client,
) -> list[Opportunity]:
    """Collect unique candidate announcements from one SerpApi results page."""
    opportunities = search_opportunities(query, api_key=api_key, client=client)
    return deduplicate_opportunities(opportunities)
