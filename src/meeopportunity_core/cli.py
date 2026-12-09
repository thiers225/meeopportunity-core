import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

import httpx

from .classification import classify_source_page
from .ingestion import collect_opportunity_batch
from .sources.euraxess import enrich_job_offer_deadline
from .sources.serpapi import SerpApiError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="meeopportunity-core",
        description="Collect one page of candidate opportunities per SerpApi query.",
    )
    parser.add_argument("queries", nargs="*", metavar="QUERY", help="Search queries")
    parser.add_argument(
        "--exclude-expired", action="store_true", help="Exclude past deadlines"
    )
    parser.add_argument(
        "--euraxess-text",
        nargs=2,
        metavar=("URL", "FILE"),
        help="Read a deadline from a local UTF-8 text file for a matching EURAXESS offer",
    )
    args = parser.parse_intermixed_args(argv)
    if not args.queries:
        if args.euraxess_text is not None:
            parser.error("--euraxess-text requires a search query")
        if args.exclude_expired:
            parser.error("--exclude-expired requires a search query")
        print("Hello from meeopportunity-core!")
        return 0

    if any(not query.strip() for query in args.queries):
        parser.error("search queries must not be blank")

    api_key = os.environ.get("SERPAPI_API_KEY", "").strip()
    if not api_key:
        parser.error("set the SERPAPI_API_KEY environment variable")

    if args.euraxess_text is not None:
        source_url, file = args.euraxess_text
        if classify_source_page(source_url) != "job_offer":
            parser.error("--euraxess-text requires a EURAXESS job offer URL")
        try:
            page_text = Path(file).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError):
            parser.error("could not read the EURAXESS text file as UTF-8")

    try:
        with httpx.Client(timeout=15.0) as client:
            opportunities = collect_opportunity_batch(
                args.queries, api_key=api_key, client=client
            )
    except SerpApiError as error:
        print(error, file=sys.stderr)
        return 1

    if args.euraxess_text is not None:
        for index, opportunity in enumerate(opportunities):
            if opportunity.source_url == source_url:
                opportunities[index] = enrich_job_offer_deadline(opportunity, page_text)
                break
        else:
            print("EURAXESS offer URL not found in the search results", file=sys.stderr)

    today = date.today()
    results = []
    for opportunity in opportunities:
        deadline_status = opportunity.deadline_status(today)
        if args.exclude_expired and deadline_status == "expired":
            continue
        results.append(
            {
                "title": opportunity.title,
                "source_url": opportunity.source_url,
                "deadline": (
                    opportunity.deadline.isoformat() if opportunity.deadline else None
                ),
                "deadline_status": deadline_status,
                "source_provider": opportunity.source_provider,
                "source_page_type": opportunity.source_page_type,
                "collected_at": (
                    opportunity.collected_at.isoformat()
                    if opportunity.collected_at else None
                ),
            }
        )
    print(json.dumps(results, indent=2))
    return 0
