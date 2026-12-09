from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal

type SourcePageType = Literal["job_offer", "funding", "news"]
type DeadlineStatus = Literal["expired", "not_passed", "unknown"]


@dataclass(frozen=True)
class Opportunity:
    title: str
    source_url: str
    deadline: date | None
    source_provider: str | None = None
    collected_at: datetime | None = None
    source_page_type: SourcePageType | None = None

    def deadline_status(self, reference_date: date) -> DeadlineStatus:
        if self.deadline is None:
            return "unknown"
        return "expired" if self.deadline < reference_date else "not_passed"
