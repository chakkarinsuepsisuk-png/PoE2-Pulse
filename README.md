# PoE2-Pulse

AI-assisted Path of Exile 2 (PoE 2) item price checker and rare item appraiser built in pure Python.

## Architecture (Hybrid Approach)
1. **Hotkey + Clipboard (`Ctrl + D` -> `Ctrl + C`)**: Instant, 100% accurate item text extraction without OCR latency.
2. **Item Parser**: Parses PoE 2 item tooltip text into structured data (Rarity, Item Class, Base Type, Item Level, Implicits, Explicits, Flags).
3. **Market Pricing & AI Appraisal** *(Next Phase)*:
   - Currency / Uniques / Gems -> Community market APIs (e.g. `poe2scout`).
   - Rare Items -> LLM selects high-value affixes, evaluates meta fit, and queries PoE 2 Trade API.
4. **Overlay UI** *(Next Phase)*: Always-on-top transparent overlay near the cursor.

## Project Structure
```text
PoE2-Pulse/
├── src/poe2_pulse/
│   ├── __init__.py
│   ├── parser.py      # PoE 2 clipboard item text -> structured ItemData
│   ├── clipboard.py   # Clipboard copy & restore helper
│   ├── hotkey.py      # Global hotkey listener (Ctrl+D)
│   └── main.py        # CLI entry point for Phase 1 prototype
└── tests/
    └── test_parser.py # Unit tests with real PoE 2 item samples
```

## Quick Start (Phase 1 Prototype)
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest
python -m poe2_pulse.main
```
