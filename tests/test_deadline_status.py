from datetime import date

import pytest

from meeopportunity_core.models import Opportunity


@pytest.mark.parametrize(
    ("deadline", "expected"),
    [
        (date(2027, 3, 30), "expired"),
        (date(2027, 3, 31), "not_passed"),
        (date(2027, 4, 1), "not_passed"),
        (None, "unknown"),
    ],
)
def test_deadline_status_by_reference_date(deadline, expected):
    opportunity = Opportunity("PhD in Ecology", "https://university.example/phd", deadline)

    assert opportunity.deadline_status(date(2027, 3, 31)) == expected
