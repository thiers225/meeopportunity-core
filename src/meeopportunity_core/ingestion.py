from collections.abc import Iterable
from dataclasses import replace

import httpx

from .classification import classify_source_page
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
    return collect_opportunity_batch((query,), api_key=api_key, client=client)


def collect_opportunity_batch(
    queries: Iterable[str],
    *,
    api_key: str,
    client: httpx.Client,
) -> list[Opportunity]:
    """Collect one page per distinct query and deduplicate the combined results."""
    unique_queries = dict.fromkeys(query.strip() for query in queries)
    if "" in unique_queries:
        raise ValueError("Search queries must not be blank")

    opportunities = (
        opportunity
        for query in unique_queries
        for opportunity in search_opportunities(query, api_key=api_key, client=client)
    )
    return [
        replace(
            opportunity, source_page_type=classify_source_page(opportunity.source_url)
        )
        for opportunity in deduplicate_opportunities(opportunities)
    ]
