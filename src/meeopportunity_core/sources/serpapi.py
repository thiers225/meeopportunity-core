from datetime import UTC, datetime

import httpx

from ..models import Opportunity
from ..normalization import normalize_opportunity


class SerpApiError(RuntimeError):
    """A SerpApi request failed or returned an invalid response."""


def search_opportunities(
    query: str,
    *,
    api_key: str,
    client: httpx.Client,
) -> list[Opportunity]:
    """Discover candidate announcements from one page of Google results."""
    if not query.strip() or not api_key.strip():
        raise ValueError("SerpApi requires a search query and an API key")

    try:
        response = client.get(
            "https://serpapi.com/search.json",
            params={"engine": "google", "q": query, "api_key": api_key},
            follow_redirects=False,
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as error:
        raise SerpApiError(f"SerpApi returned HTTP {error.response.status_code}") from None
    except httpx.RequestError:
        raise SerpApiError("Could not reach SerpApi") from None

    try:
        payload = response.json()
    except ValueError:
        raise SerpApiError("SerpApi returned invalid JSON") from None

    if not isinstance(payload, dict):
        raise SerpApiError("SerpApi returned an unexpected response")

    if "error" in payload:
        match payload:
            case {
                "search_metadata": {"status": "Success"},
                "search_information": {"organic_results_state": "Fully empty"},
            }:
                return []
        raise SerpApiError("SerpApi reported a search error")

    results = payload.get("organic_results", [])
    if not isinstance(results, list):
        raise SerpApiError("SerpApi returned invalid organic results")

    collected_at = datetime.now(UTC)
    opportunities = []
    for result in results:
        match result:
            case {"title": str(title), "link": str(link)}:
                if title.strip() and _is_web_url(link):
                    opportunities.append(
                        normalize_opportunity(
                            title=title,
                            source_url=link,
                            source_provider="serpapi",
                            collected_at=collected_at,
                        )
                    )
    return opportunities


def _is_web_url(link: str) -> bool:
    try:
        url = httpx.URL(link)
    except httpx.InvalidURL:
        return False
    return url.scheme in {"http", "https"} and bool(url.host)
