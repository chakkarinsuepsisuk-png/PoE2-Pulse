"""CLI entry point for PoE2-Pulse."""

from __future__ import annotations

import argparse
import sys

from dataclasses import replace
from poe2_pulse.ai_appraiser import RareAppraiser
from poe2_pulse.config import load_config
from poe2_pulse.hotkey import start_clipboard_watcher, start_hotkey_listener
from poe2_pulse.market import MarketClient
from poe2_pulse.parser import ItemData, Rarity, parse_item_text


_DEMO_CURRENCY = """Item Class: Stackable Currency
Rarity: Currency
Divine Orb
--------
Stack Size: 2/20
--------
Randomises the numeric values of the random modifiers on an item
"""

_DEMO_RARE = """Item Class: Wands
Rarity: Rare
Glyph Spire
Attuned Wand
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


def _handle_item(
    item: ItemData,
    market: MarketClient,
    appraiser: RareAppraiser,
) -> None:
    """Route a parsed item to MarketClient or RareAppraiser and print results."""
    print("\n" + "=" * 60)
    print(f"Item   : {item.name}" + (f" ({item.base_type})" if item.base_type != item.name else ""))
    print(f"Class  : {item.item_class} | Rarity: {item.rarity.value}")
    if item.item_level is not None:
        print(f"iLvl   : {item.item_level}")

    if item.needs_ai_appraisal:
        print("Mode   : AI Rare Appraisal (Gemini)")
        result = appraiser.appraise(item)
        if result.ok and result.appraisal is not None:
            a = result.appraisal
            print(f"Verdict: [{a.tier}] {a.verdict}")
            if a.meta_builds:
                print(f"Builds : {', '.join(a.meta_builds)}")
            if a.top_mods:
                print("Top Mod:")
                for mod in a.top_mods:
                    print(f"  * {mod}")
            if a.reasoning_th:
                print(f"Summary: {a.reasoning_th}")
            print(f"Trade  : {a.trade_search_url}")
        else:
            print(f"Error  : {result.error}")
    elif item.rarity in (Rarity.NORMAL, Rarity.MAGIC):
        print("Mode   : Base Item")
        print(f"Info   : {item.rarity.value} items are not priced on poe.ninja (craft/vendor base).")
    else:
        print("Mode   : Market Price Lookup")
        result = market.lookup_item(item)
        if result.found and result.price is not None:
            p = result.price
            print(f"Price  : {p.primary_value:.2f} {p.currency_unit} ({p.source} / {p.league})")
            if item.stack_size and item.stack_size > 1:
                total = p.primary_value * item.stack_size
                print(f"Stack  : x{item.stack_size} = {total:.2f} {p.currency_unit}")
        else:
            print(f"Info   : {result.error}")

    print("=" * 60)


def main(argv: list[str] | None = None) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="PoE2-Pulse item price checker")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a one-shot terminal demo with sample Currency and Rare items.",
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Watch clipboard for items copied manually with Ctrl+C in PoE 2.",
    )
    args = parser.parse_args(argv)

    print("[PoE2-Pulse] Starting up...", flush=True)
    config = load_config()
    market = MarketClient(config)
    active_league = market.league
    if config.league != active_league:
        config = replace(config, league=active_league)
    appraiser = RareAppraiser(config)

    try:
        if args.demo:
            print(f"[PoE2-Pulse] Running terminal demo (League: {active_league})...", flush=True)
            for sample in (_DEMO_CURRENCY, _DEMO_RARE):
                parsed = parse_item_text(sample)
                if parsed is not None:
                    _handle_item(parsed, market, appraiser)
            return

        print(f"[PoE2-Pulse] League: {active_league} | AI Model: {config.gemini_model}", flush=True)
        if not config.gemini_api_key:
            print("[PoE2-Pulse] Warning: GEMINI_API_KEY not set (Rare AI appraisal disabled).", flush=True)

        if args.watch:
            start_clipboard_watcher(on_item=lambda item: _handle_item(item, market, appraiser))
        else:
            start_hotkey_listener(on_item=lambda item: _handle_item(item, market, appraiser))
    finally:
        market.close()


if __name__ == "__main__":
    main()
