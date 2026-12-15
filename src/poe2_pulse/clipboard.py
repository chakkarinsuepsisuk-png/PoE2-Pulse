"""Clipboard helper for capturing PoE 2 item tooltips via Ctrl+C."""

from __future__ import annotations

import ctypes
import sys
import time
import keyboard
import pyperclip


_SENTINEL = "__POE2_PULSE_WAITING__"
_VK_CONTROL = 0x11
_VK_C = 0x43
_VK_D = 0x44
_KEYEVENTF_KEYUP = 0x0002


def _send_ctrl_c() -> None:
    """Send Ctrl+C using layout-independent Windows virtual keys when on Windows."""
    if sys.platform == "win32":
        user32 = ctypes.windll.user32
        # Wait briefly if the user is still releasing the D key from Ctrl+D.
        wait_deadline = time.monotonic() + 0.25
        while time.monotonic() < wait_deadline:
            if not (user32.GetAsyncKeyState(_VK_D) & 0x8000):
                break
            time.sleep(0.01)

        user32.keybd_event(_VK_CONTROL, 0, 0, 0)
        time.sleep(0.02)
        user32.keybd_event(_VK_C, 0, 0, 0)
        time.sleep(0.02)
        user32.keybd_event(_VK_C, 0, _KEYEVENTF_KEYUP, 0)
        time.sleep(0.02)
        user32.keybd_event(_VK_CONTROL, 0, _KEYEVENTF_KEYUP, 0)
        return

    time.sleep(0.08)
    keyboard.send("ctrl+c")


def capture_item_text(timeout_sec: float = 0.6, poll_interval_sec: float = 0.03) -> str | None:
    """Send Ctrl+C to the active window and return the copied text if it changed.

    Restores the previous clipboard contents if the copy fails or times out.
    """
    try:
        previous_clipboard = pyperclip.paste()
    except pyperclip.PyperclipException:
        previous_clipboard = ""

    pyperclip.copy(_SENTINEL)
    time.sleep(0.04)
    _send_ctrl_c()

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
