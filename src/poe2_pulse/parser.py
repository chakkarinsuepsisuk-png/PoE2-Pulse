"""Parser for Path of Exile 2 item text copied via Ctrl+C (English & Thai)."""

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

_ITEM_CLASS_PREFIXES = ("Item Class:", "ชนิดไอเทม:")
_RARITY_PREFIXES = ("Rarity:", "ความหายาก:")
_REQUIREMENTS_HEADERS = ("Requirements:", "ต้องการ:")
_SOCKETS_PREFIXES = ("Sockets:", "รู:", "ซ็อกเก็ต:")
_ITEM_LEVEL_PREFIXES = ("Item Level:", "เลเวลไอเทม:")
_STACK_SIZE_PREFIXES = ("Stack Size:", "ขนาดสแต็ก:", "จำนวน:")
_NOTE_PREFIXES = ("Note:", "บันทึก:")

_RARITY_ALIASES: dict[str, Rarity] = {
    "normal": Rarity.NORMAL,
    "ปกติ": Rarity.NORMAL,
    "ธรรมดา": Rarity.NORMAL,
    "magic": Rarity.MAGIC,
    "เมจิก": Rarity.MAGIC,
    "เวทมนตร์": Rarity.MAGIC,
    "rare": Rarity.RARE,
    "แรร์": Rarity.RARE,
    "หายาก": Rarity.RARE,
    "unique": Rarity.UNIQUE,
    "ยูนิค": Rarity.UNIQUE,
    "เอกลักษณ์": Rarity.UNIQUE,
    "currency": Rarity.CURRENCY,
    "เงินตรา": Rarity.CURRENCY,
    "เคอร์เรนซี": Rarity.CURRENCY,
    "gem": Rarity.GEM,
    "เจ็ม": Rarity.GEM,
    "หินสกิล": Rarity.GEM,
    "divination card": Rarity.DIVINATION_CARD,
    "การ์ดพยากรณ์": Rarity.DIVINATION_CARD,
}

_STAT_PREFIXES = (
    # English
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
    # Thai
    "คุณภาพ:",
    "เกราะ:",
    "อัตราการหลบหลีก:",
    "โล่พลังงาน:",
    "โอกาสบล็อก:",
    "วิญญาณ:",
    "ความเสียหายกายภาพ:",
    "ความเสียหายธาตุ:",
    "ความเสียหายเคออส:",
    "โอกาสปะทะคริติคอล:",
    "จำนวนครั้งการโจมตีต่อวินาที:",
    "ระยะอาวุธ:",
    "เวลาบรรจุกระสุน:",
    "ช่องชาร์ม:",
    "ต้องการ:",
    "เลเวล:",
    "ค่าใช้จ่าย:",
    "เวลาร่าย:",
    "การสำรอง:",
    "รัศมี:",
)

_FLAG_LINES = {
    "Corrupted": "corrupted",
    "เสื่อมทราม": "corrupted",
    "คอร์รัปต์": "corrupted",
    "Unidentified": "unidentified",
    "ยังไม่ระบุ": "unidentified",
    "ยังไม่ได้ตรวจสอบ": "unidentified",
    "Mirrored": "mirrored",
    "สะท้อน": "mirrored",
}

_SPLIT_MARKERS = {"Split", "แยกส่วน"}

_IMPLICIT_SUFFIXES = ("(implicit)", "(โดยปริยาย)", "(ติดตัว)")
_ENCHANT_SUFFIXES = ("(enchant)", "(เสริมพลัง)", "(เอ็นแชนท์)")
_RUNE_SUFFIXES = ("(rune)", "(รูน)")

_INT_FIELD_PATTERNS = {
    "item_level": re.compile(r"^(?:Item Level|เลเวลไอเทม):\s*(\d+)"),
    "quality": re.compile(r"^(?:Quality|คุณภาพ):\s*\+?(\d+)%"),
    "stack_size": re.compile(r"^(?:Stack Size|ขนาดสแต็ก|จำนวน):\s*(\d+)/\d+"),
    "gem_level": re.compile(r"^(?:Level|เลเวล):\s*(\d+)"),
}


def _strip_prefix(line: str, prefixes: tuple[str, ...]) -> str | None:
    for prefix in prefixes:
        if line.startswith(prefix):
            return line.removeprefix(prefix).strip()
    return None


def _strip_suffix(line: str, suffixes: tuple[str, ...]) -> str | None:
    for suffix in suffixes:
        if line.endswith(suffix):
            return line.removesuffix(suffix).strip()
    return None


def _parse_rarity(raw_value: str) -> Rarity:
    return _RARITY_ALIASES.get(raw_value.strip().lower(), Rarity.UNKNOWN)


def _parse_header(section: list[str], item: ItemData) -> None:
    """Extract item class, rarity, name, and base type from the first section."""
    remaining: list[str] = []
    for line in section:
        if (val := _strip_prefix(line, _ITEM_CLASS_PREFIXES)) is not None:
            item.item_class = val
        elif (val := _strip_prefix(line, _RARITY_PREFIXES)) is not None:
            item.rarity = _parse_rarity(val)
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
    if (
        any(first.startswith(p) for p in _REQUIREMENTS_HEADERS)
        or any(first.startswith(p) for p in _SOCKETS_PREFIXES)
        or any(first.startswith(p) for p in _ITEM_LEVEL_PREFIXES)
        or any(first.startswith(p) for p in _STACK_SIZE_PREFIXES)
        or any(first.startswith(p) for p in _NOTE_PREFIXES)
    ):
        return True
    if any(first.startswith(prefix) for prefix in _STAT_PREFIXES):
        return True
    if all(line in _FLAG_LINES or line in _SPLIT_MARKERS for line in lines):
        return True
    return False


def _extract_metadata_fields(lines: list[str], item: ItemData) -> None:
    """Extract numeric fields, sockets, and boolean flags from a section."""
    if any(lines[0].startswith(p) for p in _REQUIREMENTS_HEADERS):
        return

    for line in lines:
        if (val := _strip_prefix(line, _SOCKETS_PREFIXES)) is not None:
            item.sockets = val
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
        # Skip advanced mod-tier header lines like `{ Prefix Modifier "..." }` / `{ ม็อดพรีฟิกซ์ ... }`.
        if line.startswith("{") and line.endswith("}"):
            continue
        if (mod := _strip_suffix(line, _IMPLICIT_SUFFIXES)) is not None:
            item.implicit_mods.append(mod)
        elif (mod := _strip_suffix(line, _ENCHANT_SUFFIXES)) is not None:
            item.enchant_mods.append(mod)
        elif (mod := _strip_suffix(line, _RUNE_SUFFIXES)) is not None:
            item.rune_mods.append(mod)
        elif line in _FLAG_LINES:
            setattr(item, _FLAG_LINES[line], True)
        else:
            item.explicit_mods.append(line)


def parse_item_text(raw_text: str) -> ItemData | None:
    """Parse raw PoE 2 clipboard text into an ItemData object.

    Returns None if the text does not look like a Path of Exile 2 item tooltip.
    """
    normalized = raw_text.replace("\r\n", "\n").strip()
    if not any(marker in normalized for marker in _RARITY_PREFIXES):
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
            line.endswith((*_IMPLICIT_SUFFIXES, *_ENCHANT_SUFFIXES, *_RUNE_SUFFIXES))
            for line in section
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
