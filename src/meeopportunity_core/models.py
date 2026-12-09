from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class Opportunity:
    title: str
    source_url: str
    deadline: date | None
    source_provider: str | None = None
    collected_at: datetime | None = None
