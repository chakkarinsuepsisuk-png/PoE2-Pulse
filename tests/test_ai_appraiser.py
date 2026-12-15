"""Unit tests for the AI Rare Item Appraiser."""

import json

from poe2_pulse.ai_appraiser import RareAppraiser, build_trade_search_url
from poe2_pulse.config import AppConfig
from poe2_pulse.parser import ItemData, Rarity


def test_rare_appraisal_parses_structured_json():
    sample_item = ItemData(
        item_class="Wands",
        rarity=Rarity.RARE,
        name="Glyph Spire",
        base_type="Attuned Wand",
        item_level=82,
        explicit_mods=[
            "+4 to Level of all Lightning Spell Skills",
            "89% increased Spell Damage",
            "24% increased Cast Speed",
            "+112 to maximum Mana",
        ],
    )

    mock_response = json.dumps(
        {
            "verdict": "Keep / High Value",
            "tier": "S",
            "top_mods": [
                "+4 to Level of all Lightning Spell Skills",
                "24% increased Cast Speed",
                "89% increased Spell Damage",
            ],
            "meta_builds": ["Spark Archmage", "Lightning Stormweaver"],
            "reasoning_th": "มี +4 Lightning Spell Skills คู่กับ Cast Speed และ Mana สูง เหมาะกับสาย Spark Archmage มาก",
        }
    )

    appraiser = RareAppraiser(
        config=AppConfig(league="Standard"),
        generate_fn=lambda _prompt: mock_response,
    )
    res = appraiser.appraise(sample_item)

    assert res.ok is True
    assert res.appraisal is not None
    assert res.appraisal.verdict == "Keep / High Value"
    assert res.appraisal.tier == "S"
    assert len(res.appraisal.top_mods) == 3
    assert "Spark Archmage" in res.appraisal.meta_builds
    assert "Spark Archmage" in res.appraisal.reasoning_th
    assert "pathofexile.com/trade2/search/poe2/Standard" in res.appraisal.trade_search_url


def test_missing_api_key_returns_clear_error():
    sample_item = ItemData(
        item_class="Wands",
        rarity=Rarity.RARE,
        name="Glyph Spire",
        base_type="Attuned Wand",
        explicit_mods=["+1 to Level of all Spell Skills"],
    )
    appraiser = RareAppraiser(config=AppConfig(gemini_api_key=""))
    res = appraiser.appraise(sample_item)

    assert res.ok is False
    assert res.error is not None
    assert "GEMINI_API_KEY" in res.error


def test_non_rare_rejected():
    currency = ItemData(item_class="Stackable Currency", rarity=Rarity.CURRENCY, name="Divine Orb")
    appraiser = RareAppraiser(config=AppConfig(gemini_api_key="dummy"))
    res = appraiser.appraise(currency)

    assert res.ok is False


def test_build_trade_search_url_encodes_league_and_base():
    item = ItemData(rarity=Rarity.RARE, name="Test", base_type="Attuned Wand")
    url = build_trade_search_url(item, "Dawn of the Hunt")
    assert "Dawn%20of%20the%20Hunt" in url
    assert "Attuned%20Wand" in url
