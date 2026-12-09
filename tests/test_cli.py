import json
from datetime import UTC, date, datetime

import pytest

from meeopportunity_core import cli
from meeopportunity_core.models import Opportunity
from meeopportunity_core.sources.serpapi import SerpApiError


def test_demo_runs_without_api_key(monkeypatch, capsys):
    monkeypatch.delenv("SERPAPI_API_KEY", raising=False)

    assert cli.main([]) == 0
    assert capsys.readouterr().out == "Hello from meeopportunity-core!\n"


def test_search_prints_json(monkeypatch, capsys):
    def collect(query, *, api_key, client):
        assert query == "funded PhD"
        assert api_key == "test-key"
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
    monkeypatch.setattr(cli, "collect_opportunities", collect)

    assert cli.main(["funded PhD"]) == 0
    output = capsys.readouterr()
    assert json.loads(output.out) == [
        {
            "title": "PhD en écologie",
            "source_url": "https://euraxess.ec.europa.eu/jobs/123456",
            "deadline": None,
            "source_provider": "serpapi",
            "source_page_type": "job_offer",
            "collected_at": "2026-12-09T05:00:00+00:00",
        },
        {
            "title": "PhD in Chemistry",
            "source_url": "https://university.example/phd/2",
            "deadline": "2027-03-31",
            "source_provider": None,
            "source_page_type": None,
            "collected_at": None,
        },
    ]
    assert output.err == ""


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
    monkeypatch.setattr(cli, "collect_opportunities", collect)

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
    monkeypatch.setattr(cli, "collect_opportunities", fail)

    assert cli.main(["funded PhD"]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert "HTTP 429" in output.err
