import json
import sqlite3
from collections.abc import Iterable
from contextlib import closing
from datetime import date, datetime
from pathlib import Path

from .deduplication import canonical_url_key
from .models import Opportunity, SourcePageType

_CREATE_OPPORTUNITIES = """
CREATE TABLE IF NOT EXISTS opportunities (
    url_key TEXT PRIMARY KEY NOT NULL,
    title TEXT NOT NULL,
    source_url TEXT NOT NULL,
    deadline TEXT,
    source_provider TEXT,
    collected_at TEXT,
    source_page_type TEXT
)
"""

_UPSERT_OPPORTUNITY = """
INSERT INTO opportunities (
    url_key, title, source_url, deadline, source_provider, collected_at, source_page_type
) VALUES (?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(url_key) DO UPDATE SET
    title = excluded.title,
    deadline = COALESCE(excluded.deadline, opportunities.deadline),
    source_provider = COALESCE(excluded.source_provider, opportunities.source_provider),
    collected_at = COALESCE(excluded.collected_at, opportunities.collected_at),
    source_page_type = COALESCE(excluded.source_page_type, opportunities.source_page_type)
WHERE opportunities.collected_at IS NULL
   OR excluded.collected_at IS NULL
   OR julianday(excluded.collected_at) >= julianday(opportunities.collected_at)
"""


def save_opportunities(database: Path, opportunities: Iterable[Opportunity]) -> None:
    """Persist a batch atomically and preserve the first source URL for each identity."""
    rows = (
        (
            json.dumps(canonical_url_key(opportunity.source_url)),
            opportunity.title,
            opportunity.source_url,
            opportunity.deadline.isoformat() if opportunity.deadline else None,
            opportunity.source_provider,
            opportunity.collected_at.isoformat() if opportunity.collected_at else None,
            opportunity.source_page_type,
        )
        for opportunity in opportunities
    )
    with closing(sqlite3.connect(database, autocommit=False)) as connection, connection:
        connection.execute(_CREATE_OPPORTUNITIES)
        connection.executemany(_UPSERT_OPPORTUNITY, rows)


def load_opportunities(
    database: Path,
    *,
    title_query: str | None = None,
    page_type: SourcePageType | None = None,
    known_deadline: bool = False,
) -> list[Opportunity]:
    """Read saved announcements by collection date, with optional catalog filters."""
    title_contains = title_query.strip().casefold() if title_query is not None else ""
    uri = database.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as connection:
        rows = connection.execute(
            """
            SELECT title, source_url, deadline, source_provider, collected_at,
                   source_page_type
            FROM opportunities
            WHERE (? IS NULL OR source_page_type = ?)
              AND (NOT ? OR deadline IS NOT NULL)
            ORDER BY julianday(collected_at) DESC, url_key
            """,
            (page_type, page_type, known_deadline),
        )
        return [
            Opportunity(
                title=title,
                source_url=source_url,
                deadline=date.fromisoformat(deadline) if deadline else None,
                source_provider=source_provider,
                collected_at=datetime.fromisoformat(collected_at) if collected_at else None,
                source_page_type=source_page_type,
            )
            for title, source_url, deadline, source_provider, collected_at, source_page_type
            in rows
            if title_contains in title.casefold()
        ]


def record_opportunity_deadline(database: Path, source_url: str, deadline: date) -> bool:
    """Update the deadline of an existing row identified by its exact source URL."""
    uri = database.resolve().as_uri() + "?mode=rw"
    with closing(sqlite3.connect(uri, uri=True, autocommit=False)) as connection, connection:
        update = connection.execute(
            "UPDATE opportunities SET deadline = ? WHERE url_key = ? AND source_url = ?",
            (deadline.isoformat(), json.dumps(canonical_url_key(source_url)), source_url),
        )
        return update.rowcount == 1
