from datetime import date

import pytest

from meeopportunity_core.normalization import normalize_opportunity


@pytest.mark.parametrize(
    ("raw_deadline", "expected_deadline"),
    [(None, None), ("2027-03-31", date(2027, 3, 31))],
)
def test_normalize_doctoral_opportunity(raw_deadline, expected_deadline):
    opportunity = normalize_opportunity(
        title="  PhD in Environmental Science  ",
        source_url="https://university.example/phd?ref=doctoral-school",
        deadline=raw_deadline,
    )

    assert opportunity.title == "PhD in Environmental Science"
    assert opportunity.source_url == "https://university.example/phd?ref=doctoral-school"
    assert opportunity.deadline == expected_deadline
