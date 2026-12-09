from datetime import date

import pytest

from meeopportunity_core.models import Opportunity
from meeopportunity_core.sources.euraxess import enrich_job_offer_deadline


@pytest.mark.parametrize(
    ("page_text", "expected"),
    [
        ("Application Deadline\n\n7 Dec 2027 - 23:59 (Europe/Lisbon)", date(2027, 12, 7)),
        ("Application Deadline: 1 Jan 2028 - 00:30 (Europe/Paris)", date(2028, 1, 1)),
        ("Posted on: 7 Dec 2027\nOffer Starting Date\n1 Jan 2028", None),
        ("Application Deadline\n31 Feb 2027 - 23:59 (Europe/Paris)", None),
        ("Application Deadline\nOpen until filled", None),
        (
            (
                "Application Deadline\n7 Dec 2027 - 23:59 (Europe/Lisbon)\n"
                "Application Deadline\n8 Dec 2027 - 23:59 (Europe/Lisbon)"
            ),
            None,
        ),
    ],
)
def test_enriches_only_explicit_euraxess_job_deadlines(page_text, expected):
    opportunity = Opportunity(
        "PhD in Ecology",
        "https://euraxess.ec.europa.eu/jobs/123456",
        None,
        source_provider="serpapi",
        source_page_type="job_offer",
    )

    result = enrich_job_offer_deadline(opportunity, page_text)

    assert result.deadline == expected
    assert result.source_url == opportunity.source_url
    assert result.source_provider == "serpapi"
    assert opportunity.deadline is None


@pytest.mark.parametrize(
    ("source_url", "known_deadline"),
    [
        ("https://euraxess.ec.europa.eu/worldwide/africa/news/roundup", None),
        ("https://example.org/jobs/123456", None),
        ("https://euraxess.ec.europa.eu/jobs/123456", date(2027, 11, 20)),
    ],
)
def test_preserves_existing_deadline_or_non_job_page(source_url, known_deadline):
    opportunity = Opportunity("PhD in Ecology", source_url, known_deadline)
    page_text = "Application Deadline\n7 Dec 2027 - 23:59 (Europe/Lisbon)"

    assert enrich_job_offer_deadline(opportunity, page_text) == opportunity
