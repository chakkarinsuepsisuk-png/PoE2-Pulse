"""Parser for Path of Exile 2 item text copied via Ctrl+C."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import re


class Rarity(str, Enum):
    NORMAL = "Normal"
    MAGIC = "Magic"
    RARE = "Rare"
    UNIQUE = "Unique"
    CURRENCY = "Currency"
    GEM = "Gem"
    DIVINATION_CARD = "Divination Card"
    UNKNOWN = "Unknown"


@dataclass(slots=True)
class ItemData:
    """Structured representation of a Path of Exile 2 item."""

    item_class: str = ""
    rarity: Rarity = Rarity.UNKNOWN
    name: str = ""
    base_type: str = ""
    item_level: int | None = None
    quality: int | None = None
    stack_size: int | None = None
    gem_level: int | None = None
    sockets: str | None = None
    implicit_mods: list[str] = field(default_factory=list)
    enchant_mods: list[str] = field(default_factory=list)
    rune_mods: list[str] = field(default_factory=list)
    explicit_mods: list[str] = field(default_factory=list)
    corrupted: bool = False
    unidentified: bool = False
    mirrored: bool = False
    raw_text: str = ""

    @property
    def is_rare_or_unique(self) -> bool:
        return self.rarity in (Rarity.RARE, Rarity.UNIQUE)

    @property
    def needs_ai_appraisal(self) -> bool:
        """Rare items with explicit mods benefit most from AI affix analysis."""
        return self.rarity == Rarity.RARE and not self.unidentified and len(self.explicit_mods) > 0


_SECTION_SEPARATOR = "--------"

_STAT_PREFIXES = (
    "Quality:",
    "Armour:",
    "Evasion Rating:",
    "Energy Shield:",
    "Block Chance:",
    "Spirit:",
    "Physical Damage:",
    "Elemental Damage:",
    "Chaos Damage:",
    "Critical Hit Chance:",
    "Attacks per Second:",
    "Weapon Range:",
    "Reload Time:",
    "Charm Slots:",
    "Lasts ",
    "Recovers ",
    "Consumes ",
    "Currently has ",
    "Requires ",
    "Level:",
    "Cost:",
    "Cast Time:",
    "Reservation:",
    "Radius:",
    "Area of Effect:",
)

_FLAG_LINES = {
    "Corrupted": "corrupted",
    "Unidentified": "unidentified",
    "Mirrored": "mirrored",
}

_INT_FIELD_PATTERNS = {
    "item_level": re.compile(r"^Item Level:\s*(\d+)"),
    "quality": re.compile(r"^Quality:\s*\+?(\d+)%"),
    "stack_size": re.compile(r"^Stack Size:\s*(\d+)/\d+"),
    "gem_level": re.compile(r"^Level:\s*(\d+)"),
}


def _parse_rarity(raw_value: str) -> Rarity:
    for member in Rarity:
        if member.value.lower() == raw_value.strip().lower():
            return member
    return Rarity.UNKNOWN


def _parse_header(section: list[str], item: ItemData) -> None:
    """Extract item class, rarity, name, and base type from the first section."""
    remaining: list[str] = []
    for line in section:
        if line.startswith("Item Class:"):
            item.item_class = line.removeprefix("Item Class:").strip()
        elif line.startswith("Rarity:"):
            item.rarity = _parse_rarity(line.removeprefix("Rarity:"))
        else:
            remaining.append(line)

    if not remaining:
        return

    if item.rarity in (Rarity.RARE, Rarity.UNIQUE) and len(remaining) >= 2:
        item.name = remaining[0]
        item.base_type = remaining[1]
    else:
        item.name = remaining[0]
        item.base_type = remaining[0]


def _is_metadata_section(lines: list[str]) -> bool:
    """Return True if a section holds requirements, item stats, or flags rather than mods."""
    first = lines[0]
    if first == "Requirements:" or first.startswith("Sockets:") or first.startswith("Item Level:"):
        return True
    if first.startswith("Stack Size:") or first.startswith("Note:"):
        return True
    if any(first.startswith(prefix) for prefix in _STAT_PREFIXES):
        return True
    if all(line in _FLAG_LINES or line == "Split" for line in lines):
        return True
    return False


def _extract_metadata_fields(lines: list[str], item: ItemData) -> None:
    """Extract numeric fields, sockets, and boolean flags from a section."""
    if lines[0] == "Requirements:":
        return

    for line in lines:
        if line.startswith("Sockets:"):
            item.sockets = line.removeprefix("Sockets:").strip()
            continue

        if line in _FLAG_LINES:
            setattr(item, _FLAG_LINES[line], True)
            continue

        for attr_name, pattern in _INT_FIELD_PATTERNS.items():
            match = pattern.match(line)
            if match:
                setattr(item, attr_name, int(match.group(1)))
                break


def _extract_mods(lines: list[str], item: ItemData) -> None:
    """Classify mod lines into implicit, enchant, rune, or explicit mods."""
    for line in lines:
        if line.endswith("(implicit)"):
            item.implicit_mods.append(line.removesuffix("(implicit)").strip())
        elif line.endswith("(enchant)"):
            item.enchant_mods.append(line.removesuffix("(enchant)").strip())
        elif line.endswith("(rune)"):
            item.rune_mods.append(line.removesuffix("(rune)").strip())
        elif line in _FLAG_LINES:
            setattr(item, _FLAG_LINES[line], True)
        else:
            item.explicit_mods.append(line)


def parse_item_text(raw_text: str) -> ItemData | None:
    """Parse raw PoE 2 clipboard text into an ItemData object.

    Returns None if the text does not look like a Path of Exile 2 item tooltip.
    """
    normalized = raw_text.replace("\r\n", "\n").strip()
    if "Rarity:" not in normalized:
        return None

    sections = [
        [line.strip() for line in block.splitlines() if line.strip()]
        for block in normalized.split(_SECTION_SEPARATOR)
    ]
    sections = [sec for sec in sections if sec]
    if not sections:
        return None

    item = ItemData(raw_text=normalized)
    _parse_header(sections[0], item)

    # Track whether we've already seen explicit mods so trailing Unique flavor text
    # isn't misclassified as explicit mods.
    seen_explicit_section = False

    for section in sections[1:]:
        _extract_metadata_fields(section, item)

        if _is_metadata_section(section):
            continue

        has_tagged_mod = any(
            line.endswith(("(implicit)", "(enchant)", "(rune)")) for line in section
        )
        if has_tagged_mod:
            _extract_mods(section, item)
            continue

        # Currency, Gems, and Uniques often have descriptive/flavor text at the end.
        if item.rarity in (Rarity.CURRENCY, Rarity.GEM, Rarity.DIVINATION_CARD):
            continue
        if item.rarity == Rarity.UNIQUE and seen_explicit_section:
            continue

        _extract_mods(section, item)
        if item.explicit_mods:
            seen_explicit_section = True

    return item
