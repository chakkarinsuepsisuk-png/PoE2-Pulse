"""Global hotkey listener for triggering PoE2-Pulse item inspection."""

from __future__ import annotations

from collections.abc import Callable
import keyboard

from poe2_pulse.clipboard import capture_item_text
from poe2_pulse.parser import ItemData, parse_item_text


def start_hotkey_listener(
    on_item: Callable[[ItemData], None],
    hotkey: str = "ctrl+d",
    exit_hotkey: str = "ctrl+shift+q",
) -> None:
    """Block and listen for the inspect hotkey until exit_hotkey or Ctrl+C."""

    def _handle_trigger() -> None:
        raw_text = capture_item_text()
        if not raw_text:
            return
        item = parse_item_text(raw_text)
        if item is not None:
            on_item(item)

    keyboard.add_hotkey(hotkey, _handle_trigger)
    print(f"[PoE2-Pulse] Listening... Hover an item in PoE 2 and press [{hotkey.upper()}].")
    print(f"[PoE2-Pulse] Press [{exit_hotkey.upper()}] or Ctrl+C in terminal to quit.")

    try:
        keyboard.wait(exit_hotkey)
    except KeyboardInterrupt:
        pass
    finally:
        keyboard.unhook_all_hotkeys()
