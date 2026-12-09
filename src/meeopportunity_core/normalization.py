from datetime import date, datetime

from .models import Opportunity


def normalize_opportunity(
    *,
    title: str,
    source_url: str,
    deadline: str | None = None,
    source_provider: str | None = None,
    collected_at: datetime | None = None,
) -> Opportunity:
    """Normalize a title and an optional ISO date, preserving the source URL."""
    return Opportunity(
        title=title.strip(),
        source_url=source_url,
        deadline=date.fromisoformat(deadline) if deadline is not None else None,
        source_provider=source_provider,
        collected_at=collected_at,
    )
