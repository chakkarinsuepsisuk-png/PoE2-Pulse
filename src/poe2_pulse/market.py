"""Market pricing client with in-memory TTL caching for PoE 2 items."""

from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Any
import httpx

from poe2_pulse.config import AppConfig
from poe2_pulse.parser import ItemData, Rarity


@dataclass(frozen=True, slots=True)
class MarketPrice:
    """Normalized market price for a non-rare PoE 2 item."""

    name: str
    primary_value: float
    currency_unit: str
    source: str
    league: str
    details: str = ""


@dataclass(frozen=True, slots=True)
class MarketLookupResult:
    """Result wrapper for market lookups."""

    found: bool
    price: MarketPrice | None = None
    error: str | None = None


_UNIQUE_CLASS_TO_TYPE = {
    "Wands": "UniqueWeapon",
    "Staves": "UniqueWeapon",
    "Quarterstaves": "UniqueWeapon",
    "Bows": "UniqueWeapon",
    "Crossbows": "UniqueWeapon",
    "One Hand Swords": "UniqueWeapon",
    "Two Hand Swords": "UniqueWeapon",
    "One Hand Axes": "UniqueWeapon",
    "Two Hand Axes": "UniqueWeapon",
    "One Hand Maces": "UniqueWeapon",
    "Two Hand Maces": "UniqueWeapon",
    "Sceptres": "UniqueWeapon",
    "Daggers": "UniqueWeapon",
    "Claws": "UniqueWeapon",
    "Flails": "UniqueWeapon",
    "Spears": "UniqueWeapon",
    "Body Armours": "UniqueArmour",
    "Helmets": "UniqueArmour",
    "Gloves": "UniqueArmour",
    "Boots": "UniqueArmour",
    "Shields": "UniqueArmour",
    "Bucklers": "UniqueArmour",
    "Quivers": "UniqueArmour",
    "Foci": "UniqueArmour",
    "Rings": "UniqueAccessory",
    "Amulets": "UniqueAccessory",
    "Belts": "UniqueAccessory",
    "Jewels": "UniqueJewel",
    "Life Flasks": "UniqueFlask",
    "Mana Flasks": "UniqueFlask",
    "Charms": "UniqueFlask",
    # Thai item class names
    "มีด": "UniqueWeapon",
    "ไม้กายสิทธิ์": "UniqueWeapon",
    "ไม้พลอง": "UniqueWeapon",
    "คทา": "UniqueWeapon",
    "ธนู": "UniqueWeapon",
    "หน้าไม้": "UniqueWeapon",
    "ดาบมือเดียว": "UniqueWeapon",
    "ดาบสองมือ": "UniqueWeapon",
    "ขวานมือเดียว": "UniqueWeapon",
    "ขวานสองมือ": "UniqueWeapon",
    "กระบองมือเดียว": "UniqueWeapon",
    "กระบองสองมือ": "UniqueWeapon",
    "หอก": "UniqueWeapon",
    "เสื้อเกราะ": "UniqueArmour",
    "หมวก": "UniqueArmour",
    "ถุงมือ": "UniqueArmour",
    "รองเท้า": "UniqueArmour",
    "โล่": "UniqueArmour",
    "กระบอกธนู": "UniqueArmour",
    "โฟกัส": "UniqueArmour",
    "แหวน": "UniqueAccessory",
    "สร้อย": "UniqueAccessory",
    "เข็มขัด": "UniqueAccessory",
    "จิวเวล": "UniqueJewel",
    "ขวดยาชีวิต": "UniqueFlask",
    "ขวดยามานา": "UniqueFlask",
    "ชาร์ม": "UniqueFlask",
}


class MarketClient:
    """Fetches and caches PoE 2 market prices from poe.ninja."""

    _LEAGUES_URL = "https://poe.ninja/poe2/api/economy/leagues"
    _EXCHANGE_URL = "https://poe.ninja/poe2/api/economy/exchange/current/overview"
    _ITEM_OVERVIEW_URL = "https://poe.ninja/poe2/api/economy/stash/current/item/overview"
    _POE2SCOUT_CURRENCY_URLS = (
        "https://api.poe2scout.com/items/currency/currency",
        "https://poe2scout.com/api/items/currency/currency",
    )

    def __init__(
        self,
        config: AppConfig,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._config = config
        self._owns_client = http_client is None
        self._http = http_client or httpx.Client(
            timeout=10.0,
            follow_redirects=True,
            headers={
                "User-Agent": config.user_agent,
                "Accept": "application/json",
            },
        )
        # Cache key: (endpoint_kind, league, item_type) -> (expires_at, {lowercase_name: MarketPrice})
        self._cache: dict[tuple[str, str, str], tuple[float, dict[str, MarketPrice]]] = {}
        self._resolved_league: str | None = (
            None if config.league.lower() == "auto" else config.league
        )

    @property
    def league(self) -> str:
        """Return the active league name, resolving 'auto' from poe.ninja if needed."""
        if self._resolved_league is None:
            self._resolved_league = self._fetch_active_league()
        return self._resolved_league

    def _fetch_active_league(self) -> str:
        try:
            resp = self._http.get(self._LEAGUES_URL)
            resp.raise_for_status()
            leagues = resp.json()
            if isinstance(leagues, list) and leagues:
                first_name = leagues[0].get("name") or leagues[0].get("id")
                if isinstance(first_name, str) and first_name.strip():
                    return first_name.strip()
        except (httpx.HTTPError, ValueError):
            pass
        return "Standard"

    def close(self) -> None:
        if self._owns_client:
            self._http.close()

    def lookup_item(self, item: ItemData) -> MarketLookupResult:
        """Look up the market price for Currency, Unique, or Gem items."""
        if item.rarity == Rarity.CURRENCY:
            category = self._infer_currency_category(item)
            return self._lookup_from_exchange(item.name, category)

        if item.rarity == Rarity.UNIQUE:
            category = _UNIQUE_CLASS_TO_TYPE.get(item.item_class, "UniqueArmour")
            return self._lookup_from_item_overview(item.name, category)

        if item.rarity == Rarity.GEM:
            return self._lookup_from_item_overview(item.name, "SkillGem")

        return MarketLookupResult(
            found=False,
            error=f"Direct market lookup is not supported for rarity '{item.rarity.value}'.",
        )

    @staticmethod
    def _infer_currency_category(item: ItemData) -> str:
        name_lower = item.name.lower()
        if "essence" in name_lower:
            return "Essences"
        if "rune" in name_lower or "soul core" in name_lower:
            return "Runes"
        return "Currency"

    def _lookup_from_exchange(self, item_name: str, category: str) -> MarketLookupResult:
        league = self.league
        cache_key = ("exchange", league, category)
        table = self._get_cached(cache_key)
        if table is None:
            try:
                resp = self._http.get(
                    self._EXCHANGE_URL,
                    params={"league": league, "type": category},
                )
                resp.raise_for_status()
                table = self._parse_exchange_payload(resp.json(), league)
                self._set_cached(cache_key, table)
            except (httpx.HTTPError, ValueError) as exc:
                table, fallback_err = self._fallback_poe2scout_currency(category, league)
                if table is None:
                    detail = f" | poe2scout: {fallback_err}" if fallback_err else ""
                    return MarketLookupResult(found=False, error=f"Market API error: {exc}{detail}")
                self._set_cached(cache_key, table)

        price = table.get(item_name.lower())
        if price is None:
            return MarketLookupResult(
                found=False,
                error=f"'{item_name}' not found in {category} ({league}).",
            )
        return MarketLookupResult(found=True, price=price)

    def _fallback_poe2scout_currency(
        self, category: str, league: str
    ) -> tuple[dict[str, MarketPrice] | None, str | None]:
        """Fallback to poe2scout if poe.ninja resets or blocks the connection."""
        if category != "Currency":
            return None, None

        last_err: str | None = None
        for url in self._POE2SCOUT_CURRENCY_URLS:
            try:
                resp = self._http.get(
                    url,
                    params={"league": league, "perPage": 250},
                )
                resp.raise_for_status()
                payload = resp.json()
            except (httpx.HTTPError, ValueError) as exc:
                last_err = str(exc)
                continue

            items = payload.get("items") if isinstance(payload, dict) else None
            if not isinstance(items, list):
                last_err = f"Unexpected JSON keys from {url}"
                continue

            prices: dict[str, MarketPrice] = {}
            for entry in items:
                name = entry.get("text") or entry.get("name")
                value = entry.get("currentPrice")
                if isinstance(name, str) and isinstance(value, (int, float)):
                    prices[name.lower()] = MarketPrice(
                        name=name,
                        primary_value=float(value),
                        currency_unit="Exalted",
                        source="poe2scout",
                        league=league,
                    )
            if prices:
                return prices, None
            last_err = f"Empty items list from {url}"

        return None, last_err

    def _lookup_from_item_overview(self, item_name: str, category: str) -> MarketLookupResult:
        league = self.league
        cache_key = ("item", league, category)
        table = self._get_cached(cache_key)
        if table is None:
            try:
                resp = self._http.get(
                    self._ITEM_OVERVIEW_URL,
                    params={"league": league, "type": category},
                )
                resp.raise_for_status()
                table = self._parse_item_overview_payload(resp.json(), league)
                self._set_cached(cache_key, table)
            except (httpx.HTTPError, ValueError) as exc:
                return MarketLookupResult(found=False, error=f"Market API error: {exc}")

        price = table.get(item_name.lower())
        if price is None:
            return MarketLookupResult(
                found=False,
                error=f"'{item_name}' not found in {category} ({league}).",
            )
        return MarketLookupResult(found=True, price=price)

    def _get_cached(self, key: tuple[str, str, str]) -> dict[str, MarketPrice] | None:
        entry = self._cache.get(key)
        if entry is None:
            return None
        expires_at, table = entry
        if time.monotonic() >= expires_at:
            self._cache.pop(key, None)
            return None
        return table

    def _set_cached(self, key: tuple[str, str, str], table: dict[str, MarketPrice]) -> None:
        expires_at = time.monotonic() + self._config.cache_ttl_seconds
        self._cache[key] = (expires_at, table)

    @staticmethod
    def _parse_exchange_payload(payload: dict[str, Any], league: str) -> dict[str, MarketPrice]:
        """Parse poe.ninja PoE2 exchange overview JSON into a name->MarketPrice map."""
        core = payload.get("core", {}) if isinstance(payload.get("core"), dict) else {}
        raw_items = [
            *(core.get("items") or []),
            *(payload.get("items") or []),
        ]

        items_by_id: dict[str, str] = {}
        for item_entry in raw_items:
            if not isinstance(item_entry, dict):
                continue
            item_id = item_entry.get("id")
            name = item_entry.get("name")
            if isinstance(item_id, str) and isinstance(name, str):
                items_by_id[item_id] = name

        unit = str(core.get("primary", "exalted")).capitalize()
        prices: dict[str, MarketPrice] = {}

        for line in payload.get("lines", []):
            line_id = line.get("id")
            name = items_by_id.get(line_id) if isinstance(line_id, str) else None
            if not name:
                name = line.get("name")
            value = line.get("primaryValue")
            if isinstance(name, str) and isinstance(value, (int, float)):
                prices[name.lower()] = MarketPrice(
                    name=name,
                    primary_value=float(value),
                    currency_unit=unit,
                    source="poe.ninja",
                    league=league,
                )
        return prices

    @staticmethod
    def _parse_item_overview_payload(payload: dict[str, Any], league: str) -> dict[str, MarketPrice]:
        """Parse poe.ninja itemoverview JSON into a name->MarketPrice map."""
        prices: dict[str, MarketPrice] = {}
        for line in payload.get("lines", []):
            name = line.get("name")
            if not isinstance(name, str):
                continue
            divine_val = line.get("divineValue")
            chaos_val = line.get("chaosValue")
            exalted_val = line.get("exaltedValue")

            if isinstance(divine_val, (int, float)) and divine_val >= 1.0:
                val, unit = float(divine_val), "Divine"
            elif isinstance(exalted_val, (int, float)):
                val, unit = float(exalted_val), "Exalted"
            elif isinstance(chaos_val, (int, float)):
                val, unit = float(chaos_val), "Chaos"
            else:
                continue

            prices[name.lower()] = MarketPrice(
                name=name,
                primary_value=val,
                currency_unit=unit,
                source="poe.ninja",
                league=league,
            )
        return prices
