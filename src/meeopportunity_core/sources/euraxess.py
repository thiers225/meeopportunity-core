import re
from dataclasses import replace
from datetime import date

from ..classification import classify_source_page
from ..models import Opportunity

_DEADLINE_LABEL = re.compile(
    r"^[ \t]*Application Deadline[ \t]*(?::[ \t]*|(?=\r?$))",
    re.IGNORECASE | re.MULTILINE,
)
_DEADLINE_VALUE = re.compile(
    r"([0-9]{1,2})\s+([A-Za-z]{3})\s+([0-9]{4})"
    r"(?:\s+-\s+(?:[01][0-9]|2[0-3]):[0-5][0-9]\s+\([^()]+\))?"
)
_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")


def enrich_job_offer_deadline(opportunity: Opportunity, page_text: str) -> Opportunity:
    """Read the local deadline date from the supplied text of a EURAXESS job offer."""
    if (
        opportunity.deadline is not None
        or classify_source_page(opportunity.source_url) != "job_offer"
    ):
        return opportunity

    labels = list(_DEADLINE_LABEL.finditer(page_text))
    if len(labels) != 1:
        return opportunity

    value = page_text[labels[0].end() :].lstrip().partition("\n")[0].strip()
    match = _DEADLINE_VALUE.fullmatch(value)
    if match is None:
        return opportunity

    day, month, year = match.groups()
    try:
        deadline = date(int(year), _MONTHS.index(month.lower()) + 1, int(day))
    except ValueError:
        return opportunity
    return replace(opportunity, deadline=deadline)
