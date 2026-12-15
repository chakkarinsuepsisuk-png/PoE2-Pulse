"""CLI entry point for PoE2-Pulse Phase 1 prototype."""

from __future__ import annotations

from dataclasses import asdict
import json

from poe2_pulse.hotkey import start_hotkey_listener
from poe2_pulse.parser import ItemData


def _print_item_summary(item: ItemData) -> None:
    """Print parsed item details and routing decision to the console."""
    print("\n" + "=" * 60)
    print(f"Name       : {item.name}")
    if item.base_type and item.base_type != item.name:
        print(f"Base Type  : {item.base_type}")
    print(f"Class      : {item.item_class} | Rarity: {item.rarity.value}")
    if item.item_level is not None:
        print(f"Item Level : {item.item_level}")
    if item.implicit_mods:
        print(f"Implicits  : {item.implicit_mods}")
    if item.explicit_mods:
        print("Explicits  :")
        for mod in item.explicit_mods:
            print(f"  - {mod}")

    route = "AI Rare Appraisal + Trade API" if item.needs_ai_appraisal else "Direct Market API"
    print(f"Next Route : {route}")
    print("=" * 60)


def _dump_json(item: ItemData) -> str:
    payload = asdict(item)
    payload["rarity"] = item.rarity.value
    payload.pop("raw_text", None)
    return json.dumps(payload, indent=2, ensure_ascii=False)


def main() -> None:
    start_hotkey_listener(on_item=_print_item_summary)


if __name__ == "__main__":
    main()
