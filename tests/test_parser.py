"""Unit tests for the PoE 2 clipboard item parser."""

from poe2_pulse.parser import Rarity, parse_item_text


RARE_WAND_SAMPLE = """Item Class: Wands
Rarity: Rare
Glyph Spire
Attuned Wand
--------
Quality: +20% (augmented)
Requires: Level 78, 134 Int
--------
Sockets: S
--------
Item Level: 82
--------
Gain 10% of Damage as Extra Lightning Damage (rune)
--------
+4 to Level of all Lightning Spell Skills
89% increased Spell Damage
24% increased Cast Speed
+112 to maximum Mana
+38% to Lightning Resistance
"""

UNIQUE_RING_SAMPLE = """Item Class: Rings
Rarity: Unique
Dream Fragments
Sapphire Ring
--------
Requirements:
Level: 12
--------
Item Level: 45
--------
+24% to Cold Resistance (implicit)
--------
20% increased maximum Mana
50% increased Mana Regeneration Rate
Cannot be Chilled
Cannot be Frozen
--------
The greatest minds sleep deepest.
"""

CURRENCY_SAMPLE = """Item Class: Stackable Currency
Rarity: Currency
Divine Orb
--------
Stack Size: 3/20
--------
Randomises the numeric values of the random modifiers on an item
--------
Right click this item then left click a magic, rare or unique item to apply it.
"""

GEM_SAMPLE = """Item Class: Skill Gems
Rarity: Gem
Spark
--------
Projectile, Spell, Lightning
Level: 18
Cost: 42 Mana
Cast Time: 0.65 sec
Critical Hit Chance: 9.00%
Quality: +20%
--------
Requirements:
Level: 78, 134 Int
--------
Fires a burst of erratic lightning projectiles.
"""

CORRUPTED_UNID_SAMPLE = """Item Class: Body Armours
Rarity: Rare
Bramble Shell
Expert Waxed Jacket
--------
Item Level: 81
--------
Unidentified
--------
Corrupted
"""


def test_parse_rare_wand():
    item = parse_item_text(RARE_WAND_SAMPLE)
    assert item is not None
    assert item.item_class == "Wands"
    assert item.rarity == Rarity.RARE
    assert item.name == "Glyph Spire"
    assert item.base_type == "Attuned Wand"
    assert item.item_level == 82
    assert item.quality == 20
    assert item.sockets == "S"
    assert item.rune_mods == ["Gain 10% of Damage as Extra Lightning Damage"]
    assert len(item.explicit_mods) == 5
    assert "+4 to Level of all Lightning Spell Skills" in item.explicit_mods
    assert item.needs_ai_appraisal is True


def test_parse_unique_ring_ignores_flavor_text():
    item = parse_item_text(UNIQUE_RING_SAMPLE)
    assert item is not None
    assert item.rarity == Rarity.UNIQUE
    assert item.name == "Dream Fragments"
    assert item.base_type == "Sapphire Ring"
    assert item.implicit_mods == ["+24% to Cold Resistance"]
    assert item.explicit_mods == [
        "20% increased maximum Mana",
        "50% increased Mana Regeneration Rate",
        "Cannot be Chilled",
        "Cannot be Frozen",
    ]
    assert item.needs_ai_appraisal is False


def test_parse_currency():
    item = parse_item_text(CURRENCY_SAMPLE)
    assert item is not None
    assert item.rarity == Rarity.CURRENCY
    assert item.name == "Divine Orb"
    assert item.stack_size == 3
    assert item.explicit_mods == []
    assert item.needs_ai_appraisal is False


def test_parse_skill_gem():
    item = parse_item_text(GEM_SAMPLE)
    assert item is not None
    assert item.rarity == Rarity.GEM
    assert item.name == "Spark"
    assert item.gem_level == 18
    assert item.quality == 20
    assert item.needs_ai_appraisal is False


def test_parse_corrupted_unidentified():
    item = parse_item_text(CORRUPTED_UNID_SAMPLE)
    assert item is not None
    assert item.unidentified is True
    assert item.corrupted is True
    assert item.needs_ai_appraisal is False


def test_parse_non_item_returns_none():
    assert parse_item_text("hello world") is None
    assert parse_item_text("") is None
