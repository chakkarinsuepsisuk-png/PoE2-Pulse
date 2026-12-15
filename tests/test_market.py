"""Unit tests for the PoE 2 market pricing client."""

import httpx

from poe2_pulse.config import AppConfig
from poe2_pulse.market import MarketClient
from poe2_pulse.parser import ItemData, Rarity


def test_currency_lookup_and_cache():
    call_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        return httpx.Response(
            200,
            json={
                "core": {"primary": "exalted"},
                "items": [{"id": "divine", "name": "Divine Orb"}],
                "lines": [{"id": "divine", "primaryValue": 145.5}],
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    market = MarketClient(AppConfig(league="Standard", cache_ttl_seconds=900), http_client=client)

    item = ItemData(item_class="Stackable Currency", rarity=Rarity.CURRENCY, name="Divine Orb")
    first = market.lookup_item(item)
    second = market.lookup_item(item)

    assert first.found is True
    assert first.price is not None
    assert first.price.primary_value == 145.5
    assert first.price.currency_unit == "Exalted"
    assert second.found is True
    assert call_count == 1  # Served from TTL cache on second call


def test_currency_lookup_with_core_items():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "core": {
                    "primary": "chaos",
                    "items": [{"id": "divine", "name": "Divine Orb"}],
                },
                "lines": [{"id": "divine", "primaryValue": 42.0}],
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    market = MarketClient(AppConfig(league="Standard"), http_client=client)

    item = ItemData(item_class="Stackable Currency", rarity=Rarity.CURRENCY, name="Divine Orb")
    res = market.lookup_item(item)

    assert res.found is True
    assert res.price is not None
    assert res.price.primary_value == 42.0
    assert res.price.currency_unit == "Chaos"


def test_unique_lookup_from_item_overview():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "lines": [
                    {"name": "Dream Fragments", "divineValue": 4.2, "exaltedValue": 600.0},
                ]
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    market = MarketClient(AppConfig(league="Standard"), http_client=client)

    item = ItemData(
        item_class="Rings",
        rarity=Rarity.UNIQUE,
        name="Dream Fragments",
        base_type="Sapphire Ring",
    )
    res = market.lookup_item(item)

    assert res.found is True
    assert res.price is not None
    assert res.price.primary_value == 4.2
    assert res.price.currency_unit == "Divine"


def test_market_http_error_handled_gracefully():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    market = MarketClient(AppConfig(league="Standard"), http_client=client)

    item = ItemData(item_class="Stackable Currency", rarity=Rarity.CURRENCY, name="Divine Orb")
    res = market.lookup_item(item)

    assert res.found is False
    assert res.error is not None
    assert "Market API error" in res.error


def test_auto_league_resolution():
    def handler(request: httpx.Request) -> httpx.Response:
        if "economy/leagues" in str(request.url):
            return httpx.Response(
                200,
                json=[
                    {"id": "Conquerors of Wraeclast", "name": "Conquerors of Wraeclast"},
                    {"id": "Standard", "name": "Standard"},
                ],
            )
        return httpx.Response(
            200,
            json={
                "core": {
                    "primary": "chaos",
                    "items": [{"id": "divine", "name": "Divine Orb"}],
                },
                "lines": [{"id": "divine", "primaryValue": 55.0}],
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    market = MarketClient(AppConfig(league="auto"), http_client=client)

    assert market.league == "Conquerors of Wraeclast"
    res = market.lookup_item(
        ItemData(item_class="Stackable Currency", rarity=Rarity.CURRENCY, name="Divine Orb")
    )
    assert res.found is True
    assert res.price is not None
    assert res.price.league == "Conquerors of Wraeclast"
    assert res.price.primary_value == 55.0
