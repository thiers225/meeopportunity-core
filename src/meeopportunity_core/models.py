from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal

type SourcePageType = Literal["job_offer", "funding", "news"]


@dataclass(frozen=True)
class Opportunity:
    title: str
    source_url: str
    deadline: date | None
    source_provider: str | None = None
    collected_at: datetime | None = None
    source_page_type: SourcePageType | None = None
