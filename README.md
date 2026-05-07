Jarvis OS — AI Desktop Assistant (Tony Stark style)
===============================================

Overview
--------
Jarvis OS is a modular, production-minded AI desktop assistant. It integrates voice control, a pluggable AI backend (Gemini by default), automation, memory, and a real-time UI layer while preserving all backend behavior.

Notable additions in this branch
--------------------------------
- A defensive UI layer written for PySide6/PyQt6 (in `ui/`) that can be auto-launched but falls back gracefully when GUI deps are missing.
- Streaming conversation support (character-by-character assistant updates) in `conversation/conversation_manager.py`.
- Real-time waveform and reactor widgets (`ui/widgets/`) and a theme system (`ui/theme_loader.py`, `ui/themes/jarvis.qss`).
- `services/ui_bridge.py` — signals/callback bridge for backend → UI communication with a non‑Qt fallback.
- Optional sound FX service `services/audio_fx.py` (non-fatal when playback libs are missing).

Quickstart
----------
1. Create and activate a Python virtual environment (recommended):

   python -m venv .venv
   .\.venv\Scripts\activate

2. Install the core dependencies (recommended):

   pip install -r tools/requirements.txt

3. Optional UI + media extras (recommended for full desktop experience):

   # GUI toolkit (choose one)
   pip install PySide6
   # system utilities, audio and STT/TTS
   pip install psutil simpleaudio sounddevice scipy
   # high-quality local STT (optional & heavy)
   pip install faster-whisper
   # optional TTS engine
   pip install edge-tts

4. Provide environment variables via `.env` file (`jarvis-os/.env`):

   GEMINI_API_KEY=your_google_gemini_api_key
   GEMINI_MODEL=gemini-1.5-flash

5. Run the assistant

   # default: attempts to launch the UI (if Qt libs installed)
   python main.py

   # run without GUI
   python main.py --no-ui

   # or disable UI by environment
   ENABLE_UI=false python main.py

Key files & structure
---------------------
- `main.py` — entry point, handles UI auto-launch logic and orchestrator lifecycle.
- `core/` — `orchestrator.py` (system flow, wake listener, UI bridge hookup).
- `voice/` — `stt.py`, `tts.py`, `wake_listener.py` (recording, playback, wake-word capture).
- `conversation/` — conversation manager with streaming helpers.
- `ui/` — UI package: `main_window.py`, `dashboard.py`, `theme_loader.py`, `themes/jarvis.qss`, and widgets under `ui/widgets/` (reactor, waveform, conversation, system, quick actions).
- `services/` — Gemini client, news/weather/search services, `ui_bridge.py`, `audio_fx.py`.
- `memory/`, `actions/`, `automation/`, `vision/`, `utils/` — core backend modules.

Runtime behavior & fallbacks
---------------------------
- UI launch is best-effort: if PySide6/PyQt6 are unavailable the application continues to run headless and the backend remains fully functional.
- Many features are optional and will degrade gracefully when dependencies are missing (STT falls back to keyboard input, TTS falls back to print-only, psutil-related features are disabled).
- The application logs to `logs/` by default; check `logs/jarvis.log` for detailed debugging.

Developer notes
---------------
- The `UIBridge` (in `services/ui_bridge.py`) abstracts backend → UI messaging; when Qt is available it exposes Qt Signals, otherwise it provides callback registration so tests and headless runs can still observe events.
- The UI theme system lives in `ui/theme_loader.py` and loads `ui/themes/jarvis.qss`. Place fonts/icons under `ui/assets/fonts/` and `ui/assets/icons/` as needed.
- Streaming support: the `ConversationManager` exposes `start_assistant_stream`, `update_assistant_stream`, and `end_assistant_stream` for character-by-character UI updates.

Testing & validation
--------------------
- Syntax checks: `python -m compileall -q jarvis-os`
- Smoke test: `python jarvis-os/tools/smoke_test.py` (exercises AI engine paths).
- Run with `--no-ui` or set `ENABLE_UI=false` when running in CI or non-interactive environments.

Troubleshooting
---------------
- If you see frequent "No voice input captured" messages in headless runs, either install audio/STT dependencies or run with `--no-ui` and ensure a TTY is available for keyboard fallback.
- To enable the graphical UI, install `PySide6` (recommended) or `PyQt6`.
- If Gemini calls fail, validate `GEMINI_API_KEY` and `GEMINI_MODEL` in your `.env` and check network access.

Contributing
------------
- Keep changes modular — add services and actions rather than editing the Orchestrator core constantly.
- Add logging and unit tests for new service logic.

License & credits
-----------------
This project is a personal/collaborative codebase; add licensing as appropriate.
