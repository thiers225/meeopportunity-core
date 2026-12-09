import sqlite3
from contextlib import closing
from datetime import UTC, date, datetime

from meeopportunity_core.models import Opportunity
from meeopportunity_core.storage import save_opportunities


def test_repeated_collections_keep_one_row_per_canonical_url(tmp_path):
    database = tmp_path / "opportunities.sqlite3"
    first = Opportunity(
        "PhD in Ecology",
        "https://university.example:443/phd?id=42#apply",
        date(2027, 3, 31),
        source_provider="serpapi",
        collected_at=datetime(2027, 2, 15, tzinfo=UTC),
    )
    second = Opportunity(
        "Funded PhD in Ecology",
        "https://UNIVERSITY.example/phd?id=42",
        None,
        source_provider="serpapi",
        collected_at=datetime(2027, 2, 16, tzinfo=UTC),
    )
    other = Opportunity("PhD in Chemistry", "https://university.example/phd?id=43", None)

    save_opportunities(database, [first])
    save_opportunities(database, [second, other])
    save_opportunities(database, [second, other])
    save_opportunities(database, [first])

    with closing(sqlite3.connect(database)) as connection:
        rows = connection.execute(
            "SELECT title, source_url, deadline, collected_at FROM opportunities ORDER BY title"
        ).fetchall()

    assert rows == [
        (second.title, first.source_url, "2027-03-31", "2027-02-16T00:00:00+00:00"),
        (other.title, other.source_url, None, None),
    ]
