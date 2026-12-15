"""Clipboard helper for capturing PoE 2 item tooltips via Ctrl+C."""

from __future__ import annotations

import time
import keyboard
import pyperclip


_SENTINEL = "__POE2_PULSE_WAITING__"


def capture_item_text(timeout_sec: float = 0.35, poll_interval_sec: float = 0.03) -> str | None:
    """Send Ctrl+C to the active window and return the copied text if it changed.

    Restores the previous clipboard contents if the copy fails or times out.
    """
    try:
        previous_clipboard = pyperclip.paste()
    except pyperclip.PyperclipException:
        previous_clipboard = ""

    pyperclip.copy(_SENTINEL)
    # Small pause so the target window registers Ctrl+C cleanly after the hotkey release.
    time.sleep(0.05)
    keyboard.send("ctrl+c")

    deadline = time.monotonic() + timeout_sec
    copied: str | None = None

    while time.monotonic() < deadline:
        time.sleep(poll_interval_sec)
        try:
            current = pyperclip.paste()
        except pyperclip.PyperclipException:
            continue

        if current and current != _SENTINEL:
            copied = current
            break

    if copied is None and previous_clipboard:
        try:
            pyperclip.copy(previous_clipboard)
        except pyperclip.PyperclipException:
            pass

    return copied
