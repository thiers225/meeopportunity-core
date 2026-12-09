from collections.abc import Iterable
from urllib.parse import urlsplit

from .models import Opportunity

_DEFAULT_PORTS = {"http": 80, "https": 443}


def canonical_url_key(url: str) -> str | tuple[str, str, int | None, str, str]:
    """Return a stable identity for a source URL without changing the URL itself."""
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return url

    host = parts.hostname
    if parts.scheme not in _DEFAULT_PORTS or not host or parts.username is not None:
        return url

    if port == _DEFAULT_PORTS[parts.scheme]:
        port = None

    return parts.scheme, host, port, parts.path or "/", parts.query


def deduplicate_opportunities(opportunities: Iterable[Opportunity]) -> list[Opportunity]:
    """Keep the first opportunity per canonical URL, in arrival order."""
    seen_urls = set()
    unique_opportunities = []
    for opportunity in opportunities:
        key = canonical_url_key(opportunity.source_url)
        if key in seen_urls:
            continue
        seen_urls.add(key)
        unique_opportunities.append(opportunity)
    return unique_opportunities
