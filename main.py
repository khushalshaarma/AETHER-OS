"""Entry point for Jarvis OS.

Initializes the orchestrator and runs a simple listen/respond loop.
"""
import sys
# Ensure UTF-8 encoding for stdout on Windows to avoid Unicode logging errors
try:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    # best-effort; proceed even if reconfigure isn't available
    pass

from core.orchestrator import Orchestrator
from utils.logger import get_logger
import time
import os
import argparse

logger = get_logger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(prog="jarvis", description="Jarvis OS launcher")
    parser.add_argument("--no-ui", dest="no_ui", action="store_true", help="Do not launch the graphical UI")
    args = parser.parse_args()

    # Environment toggle: ENABLE_UI (default true)
    enable_ui_env = os.environ.get("ENABLE_UI", "true").lower() in ("1", "true", "yes", "on")
    ui_wanted = (not args.no_ui) and enable_ui_env

    orch = Orchestrator()
    logger.info("Jarvis OS started")

    # Attempt to auto-launch UI if requested. If UI initialization fails
    # for any reason, continue running the backend headless.
    if ui_wanted:
        try:
            from ui.main_window import run_ui

            logger.info("Attempting to launch UI")
            try:
                # run_ui blocks while the Qt event loop runs; it returns the
                # Qt exit code on completion. We let it run in the main
                # thread, while Orchestrator runs background workers.
                rc = run_ui(orch)
                logger.info("UI exited with code %s", rc)
                return
            except Exception:
                logger.exception("UI failed to run; falling back to CLI loop")
        except Exception:
            logger.exception("UI dependencies missing or UI import failed; running backend without UI")

    try:
        while True:
            text = orch.listen()
            if not text:
                time.sleep(1.0)
                continue

            intent = orch.process_command(text)
            result = orch.route_intent(intent)
            # speak the AI-provided response even if action failed
            orch.speak(intent.get("response", ""))

    except KeyboardInterrupt:
        logger.info("Jarvis OS shutting down (KeyboardInterrupt)")
    except Exception as e:
        logger.exception("Fatal error in main loop: %s", e)


if __name__ == "__main__":
    main()
