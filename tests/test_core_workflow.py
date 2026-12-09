import json
import sqlite3
from contextlib import closing

import httpx

from meeopportunity_core import cli


def test_repeated_collection_and_catalog_backup(tmp_path, monkeypatch, capsys):
    requests = []

    def respond(request):
        requests.append(request.url.params["q"])
        suffix = "#apply" if len(requests) == 1 else ""
        return httpx.Response(
            200,
            json={
                "organic_results": [
                    {
                        "title": "Funded PhD in Ecology",
                        "link": f"https://euraxess.ec.europa.eu/jobs/123456{suffix}",
                    }
                ],
            },
        )

    client = httpx.Client
    monkeypatch.setattr(
        cli.httpx,
        "Client",
        lambda **options: client(transport=httpx.MockTransport(respond), **options),
    )
    monkeypatch.setenv("SERPAPI_API_KEY", "test-key")
    query_file = tmp_path / "queries.txt"
    query_file.write_text("funded PhD in ecology\n", encoding="utf-8")
    database = tmp_path / "opportunities.sqlite3"
    journal = tmp_path / "runs.jsonl"
    args = [
        "--query-file", str(query_file), "--max-queries", "1",
        "--run-log", str(journal), "--database", str(database),
    ]
    for _ in range(2):
        assert cli.main(args) == 0
        assert len(json.loads(capsys.readouterr().out)) == 1

    assert requests == ["funded PhD in ecology"] * 2
    records = [
        json.loads(line) for line in journal.read_text(encoding="utf-8").splitlines()
    ]
    assert [(row["status"], row["opportunity_count"]) for row in records] == [
        ("success", 1),
        ("success", 1),
    ]

    backup = tmp_path / "backup.sqlite3"
    restored = tmp_path / "restored.sqlite3"
    with (
        closing(sqlite3.connect(database)) as source,
        closing(sqlite3.connect(backup)) as snapshot,
        closing(sqlite3.connect(restored)) as destination,
    ):
        source.backup(snapshot)
        snapshot.backup(destination)
        assert destination.execute("PRAGMA integrity_check").fetchone() == ("ok",)

    monkeypatch.delenv("SERPAPI_API_KEY")
    assert cli.main(["--list-stored", str(restored), "--page-type", "job_offer"]) == 0
    results = json.loads(capsys.readouterr().out)
    assert len(results) == 1
    assert results[0]["source_url"] == "https://euraxess.ec.europa.eu/jobs/123456#apply"
    assert results[0]["source_provider"] == "serpapi"
    assert len(requests) == 2
