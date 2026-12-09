import pytest

from meeopportunity_core.classification import classify_source_page


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://euraxess.ec.europa.eu/jobs/123456/?ref=test#overview", "job_offer"),
        ("https://euraxess.ec.europa.eu/jobs/funding/example-scholarship", "funding"),
        ("https://euraxess.ec.europa.eu/worldwide/africa/news/example-roundup", "news"),
        ("https://euraxess.ec.europa.eu/jobs/search", None),
        ("https://euraxess.ec.europa.eu/jobs/funding", None),
        ("https://euraxess.ec.europa.eu/worldwide/africa/news", None),
        ("https://euraxess.ec.europa.eu.example/jobs/123456", None),
        ("https://example.org/jobs/123456", None),
        ("https://[invalid/jobs/123456", None),
    ],
)
def test_classifies_euraxess_source_page(url, expected):
    assert classify_source_page(url) == expected
