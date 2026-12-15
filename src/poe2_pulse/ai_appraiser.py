"""AI Rare Item Appraiser using Gemini for Path of Exile 2."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
import json
from urllib.parse import quote
from google import genai
from google.genai import types

from poe2_pulse.config import AppConfig
from poe2_pulse.parser import ItemData


@dataclass(frozen=True, slots=True)
class RareAppraisal:
    """Structured AI evaluation of a Rare PoE 2 item."""

    verdict: str
    tier: str
    top_mods: list[str] = field(default_factory=list)
    meta_builds: list[str] = field(default_factory=list)
    reasoning_th: str = ""
    trade_search_url: str = ""


@dataclass(frozen=True, slots=True)
class AppraisalResult:
    """Result wrapper for AI rare item appraisal."""

    ok: bool
    appraisal: RareAppraisal | None = None
    error: str | None = None


_SYSTEM_PROMPT = """You are an expert Path of Exile 2 (PoE 2) trade analyst and build crafter.
Evaluate the given Rare item's stats, item level, base type, and mods.
Focus on PoE 2 meta synergies (e.g., +Skill Levels, Spirit, Cast Speed, Crit, high Energy Shield/Evasion, high Physical/Elemental weapon DPS, high Life + triple/double Resistances, Movement Speed on Boots).

Respond ONLY with valid JSON matching this exact schema:
{
  "verdict": "Keep / High Value" | "Sellable" | "Craft Base" | "Vendor / Trash",
  "tier": "S" | "A" | "B" | "C" | "Trash",
  "top_mods": ["up to 4 most valuable mods copied from the item"],
  "meta_builds": ["1-3 PoE 2 builds/archetypes that want this item, or empty if trash"],
  "reasoning_th": "Concise 1-2 sentence explanation in Thai explaining why it is valuable or trash"
}"""


def build_trade_search_url(item: ItemData, league: str) -> str:
    """Build a PoE 2 official trade site URL pre-filled with the item's base type."""
    query_payload = {
        "query": {
            "status": {"option": "online"},
            "type": item.base_type or item.name,
        }
    }
    encoded_league = quote(league, safe="")
    encoded_query = quote(json.dumps(query_payload, separators=(",", ":")), safe="")
    return f"https://www.pathofexile.com/trade2/search/poe2/{encoded_league}?q={encoded_query}"


def _format_item_prompt(item: ItemData) -> str:
    lines = [
        f"Item Class: {item.item_class}",
        f"Base Type: {item.base_type or item.name}",
        f"Item Level: {item.item_level or 'Unknown'}",
        f"Corrupted: {item.corrupted}",
    ]
    if item.implicit_mods:
        lines.append("Implicits:")
        lines.extend(f"- {mod}" for mod in item.implicit_mods)
    if item.rune_mods:
        lines.append("Runes:")
        lines.extend(f"- {mod}" for mod in item.rune_mods)
    if item.explicit_mods:
        lines.append("Explicits:")
        lines.extend(f"- {mod}" for mod in item.explicit_mods)
    return "\n".join(lines)


class RareAppraiser:
    """Evaluates Rare PoE 2 items using Gemini and returns structured appraisals."""

    def __init__(
        self,
        config: AppConfig,
        generate_fn: Callable[[str], str] | None = None,
    ) -> None:
        self._config = config
        self._generate_fn = generate_fn
        self._client: genai.Client | None = None

    def _get_client(self) -> genai.Client:
        if self._client is None:
            self._client = genai.Client(api_key=self._config.gemini_api_key)
        return self._client

    def _call_model(self, prompt: str) -> str:
        if self._generate_fn is not None:
            return self._generate_fn(prompt)

        client = self._get_client()
        response = client.models.generate_content(
            model=self._config.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=_SYSTEM_PROMPT,
                response_mime_type="application/json",
                temperature=0.2,
            ),
        )
        return response.text or ""

    def appraise(self, item: ItemData) -> AppraisalResult:
        """Analyze a parsed Rare item and return its appraisal."""
        if not item.needs_ai_appraisal:
            return AppraisalResult(
                ok=False,
                error="AI appraisal is only intended for identified Rare items with explicit mods.",
            )

        if self._generate_fn is None and not self._config.gemini_api_key:
            return AppraisalResult(
                ok=False,
                error="GEMINI_API_KEY is not set. Add it to your .env file to enable AI appraisal.",
            )

        prompt = _format_item_prompt(item)
        try:
            raw_json = self._call_model(prompt)
            data = json.loads(raw_json)
        except Exception as exc:
            return AppraisalResult(ok=False, error=f"AI appraisal failed: {exc}")

        appraisal = RareAppraisal(
            verdict=str(data.get("verdict", "Unknown")),
            tier=str(data.get("tier", "?")),
            top_mods=[str(m) for m in data.get("top_mods", [])[:4]],
            meta_builds=[str(b) for b in data.get("meta_builds", [])[:3]],
            reasoning_th=str(data.get("reasoning_th", "")),
            trade_search_url=build_trade_search_url(item, self._config.league),
        )
        return AppraisalResult(ok=True, appraisal=appraisal)
