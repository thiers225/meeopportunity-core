from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Opportunity:
    title: str
    source_url: str
    deadline: date | None
