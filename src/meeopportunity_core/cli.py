import argparse
import json
import os
import sys

import httpx

from .ingestion import collect_opportunities
from .sources.serpapi import SerpApiError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="meeopportunity-core",
        description="Collect one page of candidate opportunities via SerpApi.",
    )
    parser.add_argument("query", nargs="?", help="Search query")
    args = parser.parse_args(argv)
    if args.query is None:
        print("Hello from meeopportunity-core!")
        return 0

    query = args.query.strip()
    if not query:
        parser.error("the search query must not be blank")

    api_key = os.environ.get("SERPAPI_API_KEY", "").strip()
    if not api_key:
        parser.error("set the SERPAPI_API_KEY environment variable")

    try:
        with httpx.Client(timeout=15.0) as client:
            opportunities = collect_opportunities(query, api_key=api_key, client=client)
    except SerpApiError as error:
        print(error, file=sys.stderr)
        return 1

    results = [
        {
            "title": opportunity.title,
            "source_url": opportunity.source_url,
            "deadline": (
                opportunity.deadline.isoformat() if opportunity.deadline else None
            ),
            "source_provider": opportunity.source_provider,
            "source_page_type": opportunity.source_page_type,
            "collected_at": (
                opportunity.collected_at.isoformat() if opportunity.collected_at else None
            ),
        }
        for opportunity in opportunities
    ]
    print(json.dumps(results, indent=2))
    return 0
