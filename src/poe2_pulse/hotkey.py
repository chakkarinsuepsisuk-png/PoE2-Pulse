"""Global hotkey listener and clipboard watcher for PoE2-Pulse item inspection."""

from __future__ import annotations

from collections.abc import Callable
import ctypes
from ctypes import wintypes
import sys
import time
import traceback
import keyboard
import pyperclip

from poe2_pulse.clipboard import capture_item_text
from poe2_pulse.parser import ItemData, parse_item_text


_MOD_CONTROL = 0x0002
_MOD_NOREPEAT = 0x4000
_WM_HOTKEY = 0x0312
_PM_REMOVE = 0x0001
_VK_D = 0x44


def _inspect_active_item(on_item: Callable[[ItemData], None], label: str) -> None:
    try:
        print(f"\n[PoE2-Pulse] [{label}] detected -> capturing item...", flush=True)
        raw_text = capture_item_text()
        if not raw_text:
            print(
                "[PoE2-Pulse] No item text captured. Hover an item in PoE 2 "
                "(Windowed Fullscreen) or run with --watch and press Ctrl+C in-game.",
                flush=True,
            )
            return
        item = parse_item_text(raw_text)
        if item is None:
            print("[PoE2-Pulse] Unrecognized item format. Raw clipboard text:", flush=True)
            print("-" * 40, flush=True)
            print(raw_text, flush=True)
            print("-" * 40, flush=True)
            return
        on_item(item)
    except Exception:
        traceback.print_exc()


def _listen_windows_hotkey(on_item: Callable[[ItemData], None]) -> bool:
    """Register Ctrl+D via Win32 RegisterHotKey (works in both Thai & English layouts)."""
    user32 = ctypes.windll.user32
    hotkey_id = 1
    if not user32.RegisterHotKey(None, hotkey_id, _MOD_CONTROL | _MOD_NOREPEAT, _VK_D):
        return False

    print("[PoE2-Pulse] Listening (Win32 Hotkey)... Hover an item in PoE 2 and press [CTRL+D].", flush=True)
    print("[PoE2-Pulse] Press Ctrl+C in this terminal to quit.", flush=True)

    msg = wintypes.MSG()
    try:
        while True:
            while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, _PM_REMOVE):
                if msg.message == _WM_HOTKEY and msg.wParam == hotkey_id:
                    _inspect_active_item(on_item, "CTRL+D")
            time.sleep(0.02)
    except KeyboardInterrupt:
        pass
    finally:
        user32.UnregisterHotKey(None, hotkey_id)
    return True


def start_hotkey_listener(
    on_item: Callable[[ItemData], None],
    hotkey: str = "ctrl+d",
    exit_hotkey: str = "ctrl+shift+q",
) -> None:
    """Block and listen for the inspect hotkey until exit_hotkey or Ctrl+C."""
    if sys.platform == "win32" and hotkey.lower() == "ctrl+d":
        if _listen_windows_hotkey(on_item):
            return
        print("[PoE2-Pulse] Win32 RegisterHotKey busy; falling back to keyboard hook.", flush=True)

    keyboard.add_hotkey(
        hotkey,
        lambda: _inspect_active_item(on_item, hotkey.upper()),
        trigger_on_release=True,
    )
    print(f"[PoE2-Pulse] Listening... Hover an item in PoE 2 and press [{hotkey.upper()}].", flush=True)
    print(f"[PoE2-Pulse] Press [{exit_hotkey.upper()}] or Ctrl+C in terminal to quit.", flush=True)

    try:
        keyboard.wait(exit_hotkey)
    except KeyboardInterrupt:
        pass
    finally:
        keyboard.unhook_all_hotkeys()


def start_clipboard_watcher(
    on_item: Callable[[ItemData], None],
    poll_interval_sec: float = 0.25,
) -> None:
    """Watch the clipboard for PoE 2 item text copied manually via Ctrl+C in-game."""
    print("[PoE2-Pulse] Clipboard Watch Mode active!", flush=True)
    print("[PoE2-Pulse] Hover any item in PoE 2 and press [Ctrl+C] to inspect.", flush=True)
    print("[PoE2-Pulse] Press Ctrl+C in this terminal to quit.", flush=True)

    try:
        last_text = pyperclip.paste()
    except pyperclip.PyperclipException:
        last_text = ""

    try:
        while True:
            time.sleep(poll_interval_sec)
            try:
                current = pyperclip.paste()
            except pyperclip.PyperclipException:
                continue

            if not current or current == last_text:
                continue

            last_text = current
            item = parse_item_text(current)
            if item is not None:
                on_item(item)
    except KeyboardInterrupt:
        pass
