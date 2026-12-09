import re
from urllib.parse import urlsplit

from .models import SourcePageType

_EURAXESS_PAGE_PATHS: tuple[tuple[str, SourcePageType], ...] = (
    (r"/jobs/[0-9]+/?", "job_offer"),
    (r"/jobs/funding/[^/]+/?", "funding"),
    (r"/worldwide/[^/]+/news/[^/]+/?", "news"),
)


def classify_source_page(source_url: str) -> SourcePageType | None:
    """Infer the page type from known EURAXESS URL patterns."""
    try:
        url = urlsplit(source_url)
    except ValueError:
        return None

    if url.scheme not in {"http", "https"} or url.hostname != "euraxess.ec.europa.eu":
        return None

    for pattern, page_type in _EURAXESS_PAGE_PATHS:
        if re.fullmatch(pattern, url.path):
            return page_type
    return None
