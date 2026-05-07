# Quick smoke test for AIEngine.intent parsing (non-destructive)
import sys
import os
import json
from pprint import pprint

# Ensure package imports work when running from jarvis-os/ directory
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from brain.ai_engine import AIEngine


def run_tests():
    ai = AIEngine()
    tests = [
        "open chrome",
        "open file manager",
        "open notepad",
        "shutdown the system",
        "hello",
    ]

    for t in tests:
        print("\n=== Test: %s ===" % t)
        try:
            res = ai.process_command(t)
            # ai.process_command may return a dict or a JSON string in some fallbacks
            if isinstance(res, str):
                try:
                    obj = json.loads(res)
                except Exception:
                    print("Raw string returned:\n", res)
                    continue
            else:
                obj = res

            pprint(obj)
        except Exception as e:
            print("Error running test:", e)


if __name__ == "__main__":
    run_tests()
