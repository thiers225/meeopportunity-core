import json
import sqlite3
from contextlib import closing
from datetime import UTC, date, datetime
from types import SimpleNamespace

import pytest

from meeopportunity_core import cli
from meeopportunity_core.models import Opportunity
from meeopportunity_core.sources.serpapi import SerpApiError
from meeopportunity_core.storage import save_opportunities


def test_records_a_reviewed_deadline_and_filters_locally(monkeypatch, capsys, tmp_path):
    monkeypatch.delenv("SERPAPI_API_KEY", raising=False)
    database = tmp_path / "catalog.sqlite3"
    source_url = "https://euraxess.ec.europa.eu/jobs/123456"
    save_opportunities(
        database,
        [
            Opportunity("Reviewed PhD", source_url, None, source_page_type="job_offer"),
            Opportunity(
                "Pending PhD",
                "https://euraxess.ec.europa.eu/jobs/654321",
                None,
                source_page_type="job_offer",
            ),
        ],
    )
    assert cli.main(["--record-deadline", str(database), source_url, "2027-01-15"]) == 0
    assert capsys.readouterr().out == ""
    assert cli.main(["--list-stored", str(database), "--known-deadline"]) == 0
    row, = json.loads(capsys.readouterr().out)
    assert row["source_url"] == source_url
    assert row["deadline"] == "2027-01-15"


def test_demo_runs_without_api_key(monkeypatch, capsys):
    monkeypatch.delenv("SERPAPI_API_KEY", raising=False)

    assert cli.main([]) == 0
    assert capsys.readouterr().out == "Hello from meeopportunity-core!\n"


def test_search_prints_json(monkeypatch, capsys):
    def collect(queries, *, api_key, client):
        assert queries == ["funded PhD", "doctoral scholarships"]
        assert api_key == "test-key"
        assert client.timeout.read == 45.0
        return [
            Opportunity(
                "PhD en écologie",
                "https://euraxess.ec.europa.eu/jobs/123456",
                None,
                source_provider="serpapi",
                collected_at=datetime(2026, 12, 9, 5, 0, tzinfo=UTC),
                source_page_type="job_offer",
            ),
            Opportunity("PhD in Chemistry", "https://university.example/phd/2", date(2027, 3, 31)),
        ]

    monkeypatch.setenv("SERPAPI_API_KEY", "test-key")
    monkeypatch.setattr(cli, "collect_opportunity_batch", collect)
    monkeypatch.setattr(cli, "date", SimpleNamespace(today=lambda: date(2027, 3, 31)))

    assert cli.main(["funded PhD", "doctoral scholarships"]) == 0
    output = capsys.readouterr()
    assert json.loads(output.out) == [
        {
            "title": "PhD en écologie",
            "source_url": "https://euraxess.ec.europa.eu/jobs/123456",
            "deadline": None,
            "deadline_status": "unknown",
            "source_provider": "serpapi",
            "source_page_type": "job_offer",
            "collected_at": "2026-12-09T05:00:00+00:00",
        },
        {
            "title": "PhD in Chemistry",
            "source_url": "https://university.example/phd/2",
            "deadline": "2027-03-31",
            "deadline_status": "not_passed",
            "source_provider": None,
            "source_page_type": None,
            "collected_at": None,
        },
    ]
    assert output.err == ""


def test_exclude_expired_keeps_today_and_unknown_deadlines(monkeypatch, capsys):
    today = date(2027, 3, 31)

    def collect(query, *, api_key, client):
        return [
            Opportunity("Expired", "https://university.example/old", date(2027, 3, 30)),
            Opportunity("Today", "https://university.example/today", today),
            Opportunity("Unknown", "https://university.example/unknown", None),
        ]

    monkeypatch.setenv("SERPAPI_API_KEY", "test-key")
    monkeypatch.setattr(cli, "collect_opportunity_batch", collect)
    monkeypatch.setattr(cli, "date", SimpleNamespace(today=lambda: today))

    assert cli.main(["funded PhD"]) == 0
    results = json.loads(capsys.readouterr().out)
    assert [item["deadline_status"] for item in results] == [
        "expired", "not_passed", "unknown"
    ]

    assert cli.main(["funded PhD", "--exclude-expired"]) == 0
    results = json.loads(capsys.readouterr().out)
    assert [item["title"] for item in results] == ["Today", "Unknown"]


def test_search_requires_api_key(monkeypatch, capsys):
    monkeypatch.delenv("SERPAPI_API_KEY", raising=False)

    with pytest.raises(SystemExit) as error:
        cli.main(["funded PhD"])

    assert error.value.code == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert "SERPAPI_API_KEY" in output.err


def test_enriches_only_the_matching_euraxess_offer(monkeypatch, capsys, tmp_path):
    source_url = "https://euraxess.ec.europa.eu/jobs/123456"
    other_url = "https://euraxess.ec.europa.eu/jobs/654321"
    page = tmp_path / "offer.txt"
    page.write_text(
        "Application Deadline\n7 Dec 2027 - 23:59 (Europe/Lisbon)", encoding="utf-8"
    )

    def collect(query, *, api_key, client):
        return [
            Opportunity("PhD in Chemistry", other_url, None),
            Opportunity("PhD in Ecology", source_url, None),
        ]

    monkeypatch.setenv("SERPAPI_API_KEY", "test-key")
    monkeypatch.setattr(cli, "collect_opportunity_batch", collect)

    assert cli.main(["funded PhD", "--euraxess-text", source_url, str(page)]) == 0
    output = capsys.readouterr()
    assert [result["deadline"] for result in json.loads(output.out)] == [
        None,
        "2027-12-07",
    ]
    assert output.err == ""


def test_search_reports_provider_failure_on_stderr(monkeypatch, capsys):
    def fail(*args, **kwargs):
        raise SerpApiError("SerpApi returned HTTP 429")

    monkeypatch.setenv("SERPAPI_API_KEY", "test-key")
    monkeypatch.setattr(cli, "collect_opportunity_batch", fail)

    assert cli.main(["funded PhD"]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert "HTTP 429" in output.err


def test_appends_collection_runs_to_a_local_log(monkeypatch, capsys, tmp_path):
    def collect(queries, *, api_key, client):
        if queries == ["failed search"]:
            raise SerpApiError("SerpApi returned HTTP 429")
        return [Opportunity("PhD in Ecology", "https://university.example/phd", None)]

    monkeypatch.setenv("SERPAPI_API_KEY", "test-key")
    monkeypatch.setattr(cli, "collect_opportunity_batch", collect)
    log = tmp_path / "runs.jsonl"
    options = ["--run-log", str(log)]

    assert cli.main(["funded PhD", "funded PhD", *options]) == 0
    assert len(json.loads(capsys.readouterr().out)) == 1
    assert cli.main(["failed search", *options]) == 1
    assert capsys.readouterr().out == ""

    text = log.read_text(encoding="utf-8")
    success, failure = [json.loads(line) for line in text.splitlines()]
    assert success["status"] == "success"
    assert success["query_count"] == 1
    assert success["opportunity_count"] == 1
    assert failure["status"] == "failed"
    assert failure["opportunity_count"] is None
    for run in (success, failure):
        assert datetime.fromisoformat(run["started_at"]).utcoffset() == UTC.utcoffset(None)
        assert run["started_at"] <= run["finished_at"]
    assert "test-key" not in text
    assert "funded PhD" not in text
    assert "failed search" not in text


def test_rejects_a_batch_over_the_query_limit_before_collecting(monkeypatch, capsys):
    def unexpected_collection(*args, **kwargs):
        pytest.fail("An over-limit batch must not call SerpApi")

    monkeypatch.setenv("SERPAPI_API_KEY", "test-key")
    monkeypatch.setattr(cli, "collect_opportunity_batch", unexpected_collection)

    with pytest.raises(SystemExit) as error:
        cli.main(["ecology", "chemistry", "--max-queries", "1"])

    assert error.value.code == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert "2 distinct queries exceed the limit of 1" in output.err


def test_query_limit_counts_only_distinct_queries(monkeypatch, capsys):
    monkeypatch.setenv("SERPAPI_API_KEY", "test-key")
    monkeypatch.setattr(cli, "collect_opportunity_batch", lambda *args, **kwargs: [])

    assert cli.main(["ecology", " ecology ", "--max-queries", "1"]) == 0
    output = capsys.readouterr()
    assert json.loads(output.out) == []
    assert output.err == ""


def test_can_collect_queries_from_a_utf8_file(monkeypatch, capsys, tmp_path):
    def collect(queries, *, api_key, client):
        assert queries == ["doctorat en écologie", "PhD in chemistry"]
        return []

    query_file = tmp_path / "queries.txt"
    query_file.write_text(
        "# Research queries\n\n  doctorat en écologie  \nPhD in chemistry\n",
        encoding="utf-8-sig",
    )
    monkeypatch.setenv("SERPAPI_API_KEY", "test-key")
    monkeypatch.setattr(cli, "collect_opportunity_batch", collect)

    assert cli.main(["--query-file", str(query_file)]) == 0
    assert json.loads(capsys.readouterr().out) == []


def test_query_limit_includes_file_and_positional_queries(monkeypatch, capsys, tmp_path):
    def unexpected_collection(*args, **kwargs):
        pytest.fail("An over-limit batch must not call SerpApi")

    query_file = tmp_path / "queries.txt"
    query_file.write_text("ecology\nchemistry\n", encoding="utf-8")
    monkeypatch.setenv("SERPAPI_API_KEY", "test-key")
    monkeypatch.setattr(cli, "collect_opportunity_batch", unexpected_collection)

    with pytest.raises(SystemExit) as error:
        cli.main(["ecology", "--query-file", str(query_file), "--max-queries", "1"])

    assert error.value.code == 2
    assert "2 distinct queries exceed the limit of 1" in capsys.readouterr().err


def test_database_keeps_results_filtered_from_json(monkeypatch, capsys, tmp_path):
    expired = Opportunity(
        "Expired PhD", "https://university.example/phd", date(2027, 3, 30)
    )
    monkeypatch.setenv("SERPAPI_API_KEY", "test-key")
    monkeypatch.setattr(cli, "collect_opportunity_batch", lambda *args, **kwargs: [expired])
    monkeypatch.setattr(cli, "date", SimpleNamespace(today=lambda: date(2027, 3, 31)))
    database = tmp_path / "opportunities.sqlite3"

    assert cli.main(["phd", "--database", str(database), "--exclude-expired"]) == 0
    assert json.loads(capsys.readouterr().out) == []
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute("SELECT title FROM opportunities").fetchall() == [
            (expired.title,)
        ]


def test_run_log_marks_sqlite_write_failure(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("SERPAPI_API_KEY", "test-key")
    monkeypatch.setattr(cli, "collect_opportunity_batch", lambda *args, **kwargs: [])
    database = tmp_path / "missing-directory" / "opportunities.sqlite3"
    journal = tmp_path / "runs.jsonl"

    assert cli.main(["phd", "--database", str(database), "--run-log", str(journal)]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert "Could not save the collection to SQLite" in output.err
    record = json.loads(journal.read_text(encoding="utf-8"))
    assert record["status"] == "failed"
    assert record["opportunity_count"] is None


def test_lists_stored_opportunities_offline(monkeypatch, capsys, tmp_path):
    def unexpected_collection(*args, **kwargs):
        pytest.fail("Listing stored opportunities must not call SerpApi")

    monkeypatch.delenv("SERPAPI_API_KEY", raising=False)
    monkeypatch.setattr(cli, "collect_opportunity_batch", unexpected_collection)
    monkeypatch.setattr(cli, "date", SimpleNamespace(today=lambda: date(2027, 3, 31)))
    database = tmp_path / "données #1.sqlite3"
    source_url = "https://euraxess.ec.europa.eu/jobs/123456"
    save_opportunities(
        database,
        [
            Opportunity(
                "PhD in Ecology",
                source_url,
                date(2027, 4, 1),
                source_provider="serpapi",
                collected_at=datetime(2027, 3, 1, tzinfo=UTC),
                source_page_type="job_offer",
            ),
            Opportunity("Expired", "https://university.example/expired", date(2027, 3, 30)),
        ],
    )

    assert cli.main(["--list-stored", str(database), "--exclude-expired"]) == 0
    output = capsys.readouterr()
    assert json.loads(output.out) == [
        {
            "title": "PhD in Ecology",
            "source_url": source_url,
            "deadline": "2027-04-01",
            "deadline_status": "not_passed",
            "source_provider": "serpapi",
            "source_page_type": "job_offer",
            "collected_at": "2027-03-01T00:00:00+00:00",
        }
    ]
    assert output.err == ""


def test_listing_missing_database_leaves_it_missing(capsys, tmp_path):
    database = tmp_path / "missing.sqlite3"

    assert cli.main(["--list-stored", str(database)]) == 1

    assert not database.exists()
    output = capsys.readouterr()
    assert output.out == ""
    assert "Could not read opportunities from SQLite" in output.err


def test_combines_local_title_search_and_page_type_filter(monkeypatch, capsys, tmp_path):
    monkeypatch.delenv("SERPAPI_API_KEY", raising=False)
    database = tmp_path / "opportunities.sqlite3"
    save_opportunities(
        database,
        [
            Opportunity(
                "Doctorat en écologie",
                "https://euraxess.ec.europa.eu/jobs/123456",
                None,
                source_page_type="job_offer",
            ),
            Opportunity(
                "Actualités en écologie",
                "https://euraxess.ec.europa.eu/worldwide/africa/news/ecology",
                None,
                source_page_type="news",
            ),
            Opportunity(
                "Doctorat en chimie",
                "https://euraxess.ec.europa.eu/jobs/654321",
                None,
                source_page_type="job_offer",
            ),
        ],
    )

    assert cli.main(
        ["--list-stored", str(database), "--search", " ÉCOLOGIE ", "--page-type", "job_offer"]
    ) == 0

    output = capsys.readouterr()
    assert [item["title"] for item in json.loads(output.out)] == ["Doctorat en écologie"]
    assert output.err == ""
