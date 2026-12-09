from meeopportunity_core.deduplication import deduplicate_opportunities
from meeopportunity_core.normalization import normalize_opportunity


def test_keeps_first_opportunity_for_equivalent_urls():
    first = normalize_opportunity(
        title="PhD in Environmental Science",
        source_url="HTTPS://UNIVERSITY.EXAMPLE:443/phd/42#details",
    )
    duplicate = normalize_opportunity(
        title="Doctoral position in Environmental Science",
        source_url="https://university.example/phd/42",
    )

    result = deduplicate_opportunities(iter([first, duplicate]))

    assert result == [first]
    assert result[0].source_url == "HTTPS://UNIVERSITY.EXAMPLE:443/phd/42#details"


def test_preserves_order_and_distinct_query_parameters():
    opportunities = [
        normalize_opportunity(
            title="PhD in Environmental Science",
            source_url=f"https://university.example/phd?id={identifier}",
        )
        for identifier in (42, 19)
    ]

    assert deduplicate_opportunities(opportunities) == opportunities
