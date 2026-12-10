import argparse
import json
import os
import sqlite3
import sys
from contextlib import nullcontext
from datetime import UTC, date, datetime
from pathlib import Path

import httpx

from .classification import classify_source_page
from .ingestion import collect_opportunity_batch
from .models import Opportunity
from .sources.euraxess import enrich_job_offer_deadline
from .sources.serpapi import SerpApiError
from .storage import load_opportunities, save_opportunities


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="meeopportunity-core",
        description="Collect one page of candidate opportunities per SerpApi query.",
    )
    parser.add_argument("queries", nargs="*", metavar="QUERY", help="Search queries")
    parser.add_argument(
        "--query-file", metavar="FILE", type=Path, help="Read search queries from a UTF-8 file"
    )
    parser.add_argument(
        "--max-queries", metavar="N", type=int, help="Limit distinct queries per collection"
    )
    parser.add_argument(
        "--exclude-expired", action="store_true", help="Exclude past deadlines"
    )
    parser.add_argument(
        "--run-log", metavar="FILE", type=Path, help="Append collection summaries as JSONL"
    )
    parser.add_argument(
        "--database", metavar="FILE", type=Path, help="Store collected results in SQLite"
    )
    parser.add_argument(
        "--list-stored", metavar="FILE", type=Path, help="List stored results without SerpApi"
    )
    parser.add_argument("--search", metavar="TEXT", help="Search stored titles")
    parser.add_argument(
        "--page-type",
        choices=("job_offer", "funding", "news"),
        help="Filter stored results by source page type",
    )
    parser.add_argument(
        "--euraxess-text",
        nargs=2,
        metavar=("URL", "FILE"),
        help="Read a deadline from a local UTF-8 text file for a matching EURAXESS offer",
    )
    args = parser.parse_intermixed_args(argv)
    if args.list_stored is None and (args.search is not None or args.page_type is not None):
        parser.error("--search and --page-type require --list-stored")
    if args.list_stored is not None:
        collection_options = (
            args.query_file, args.max_queries, args.run_log, args.database, args.euraxess_text
        )
        if args.queries or any(option is not None for option in collection_options):
            parser.error("--list-stored cannot be combined with collection options")
        if args.search is not None and not args.search.strip():
            parser.error("--search must not be blank")
        try:
            opportunities = load_opportunities(
                args.list_stored, title_query=args.search, page_type=args.page_type
            )
        except (OSError, sqlite3.Error, ValueError):
            print("Could not read opportunities from SQLite", file=sys.stderr)
            return 1
        _print_opportunities(opportunities, exclude_expired=args.exclude_expired)
        return 0

    queries = args.queries
    if args.query_file is not None:
        try:
            query_text = args.query_file.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError):
            parser.error("could not read the query file as UTF-8")
        lines = (line.strip() for line in query_text.splitlines())
        queries.extend(line for line in lines if line and not line.startswith("#"))
        if not queries:
            parser.error("the query file contains no search queries")

    if not queries:
        if args.max_queries is not None:
            parser.error("--max-queries requires a search query")
        if args.euraxess_text is not None:
            parser.error("--euraxess-text requires a search query")
        if args.exclude_expired:
            parser.error("--exclude-expired requires a search query")
        if args.run_log is not None:
            parser.error("--run-log requires a search query")
        if args.database is not None:
            parser.error("--database requires a search query")
        print("Hello from meeopportunity-core!")
        return 0

    if any(not query.strip() for query in queries):
        parser.error("search queries must not be blank")

    query_count = len({query.strip() for query in queries})
    if args.max_queries is not None:
        if args.max_queries < 1:
            parser.error("--max-queries must be a positive integer")
        if query_count > args.max_queries:
            parser.error(f"{query_count} distinct queries exceed the limit of {args.max_queries}")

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
        journal = (
            args.run_log.open("a", encoding="utf-8", newline="\n")
            if args.run_log is not None else nullcontext()
        )
    except OSError:
        parser.error("could not open the collection run log")

    opportunity_count = None
    started_at = datetime.now(UTC)
    try:
        with journal as log:
            try:
                with httpx.Client(timeout=httpx.Timeout(15.0, read=45.0)) as client:
                    opportunities = collect_opportunity_batch(
                        queries, api_key=api_key, client=client
                    )
                if args.euraxess_text is not None:
                    _enrich_matching_offer(opportunities, source_url, page_text)
                if args.database is not None:
                    save_opportunities(args.database, opportunities)
                opportunity_count = len(opportunities)
            finally:
                if log is not None:
                    record = {
                        "started_at": started_at.isoformat(),
                        "finished_at": datetime.now(UTC).isoformat(),
                        "status": "failed" if opportunity_count is None else "success",
                        "query_count": query_count,
                        "opportunity_count": opportunity_count,
                    }
                    log.write(json.dumps(record) + "\n")
    except SerpApiError as error:
        print(error, file=sys.stderr)
        return 1
    except sqlite3.Error:
        print("Could not save the collection to SQLite", file=sys.stderr)
        return 1
    except OSError:
        print("Could not write the collection run log", file=sys.stderr)
        return 1

    _print_opportunities(opportunities, exclude_expired=args.exclude_expired)
    return 0


def _enrich_matching_offer(
    opportunities: list[Opportunity], source_url: str, page_text: str
) -> None:
    for index, opportunity in enumerate(opportunities):
        if opportunity.source_url == source_url:
            opportunities[index] = enrich_job_offer_deadline(opportunity, page_text)
            return
    print("EURAXESS offer URL not found in the search results", file=sys.stderr)


def _print_opportunities(
    opportunities: list[Opportunity], *, exclude_expired: bool
) -> None:
    today = date.today()
    results = []
    for opportunity in opportunities:
        deadline_status = opportunity.deadline_status(today)
        if exclude_expired and deadline_status == "expired":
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
