"""Persistent memory manager for Jarvis OS.

Stores structured JSON in memory/memory.json and tasks in memory/tasks.json.
Provides simple search and CRUD helpers used by the assistant.
"""
from typing import Any, Dict, Optional, List
import json
from pathlib import Path
import threading
import time
import logging
import config

logger = logging.getLogger(__name__)


BASE = Path(__file__).parent
MEMORY_PATH = BASE / "memory.json"
TASKS_PATH = BASE / "tasks.json"


def _ensure_files() -> None:
    BASE.mkdir(parents=True, exist_ok=True)
    if not MEMORY_PATH.exists():
        MEMORY_PATH.write_text(json.dumps({"conversations": [], "people": {}, "preferences": {}}, indent=2), encoding="utf-8")
    if not TASKS_PATH.exists():
        TASKS_PATH.write_text(json.dumps({"tasks": []}, indent=2), encoding="utf-8")


_lock = threading.RLock()
_ensure_files()


def load_memory() -> Dict[str, Any]:
    with _lock:
        try:
            return json.loads(MEMORY_PATH.read_text(encoding="utf-8"))
        except Exception as e:
            logger.exception("Failed to load memory: %s", e)
            return {"conversations": [], "people": {}, "preferences": {}}


def save_memory(data: Dict[str, Any]) -> bool:
    with _lock:
        try:
            MEMORY_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            return True
        except Exception as e:
            logger.exception("Failed to save memory: %s", e)
            return False


def append_conversation(entry: Dict[str, Any]) -> bool:
    with _lock:
        mem = load_memory()
        conv = mem.get("conversations", [])
        conv.append({"timestamp": time.time(), **entry})
        mem["conversations"] = conv
        return save_memory(mem)


def search_memory(query: str, limit: int = 5) -> List[Dict[str, Any]]:
    with _lock:
        mem = load_memory()
        out = []
        q = (query or "").lower()
        for c in reversed(mem.get("conversations", [])):
            text = (c.get("text") or "").lower()
            if q in text:
                out.append(c)
            if len(out) >= limit:
                break
        return out


def load_tasks() -> Dict[str, Any]:
    with _lock:
        try:
            return json.loads(TASKS_PATH.read_text(encoding="utf-8"))
        except Exception as e:
            logger.exception("Failed to load tasks: %s", e)
            return {"tasks": []}


def save_tasks(data: Dict[str, Any]) -> bool:
    with _lock:
        try:
            TASKS_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            return True
        except Exception as e:
            logger.exception("Failed to save tasks: %s", e)
            return False


def add_task(task: Dict[str, Any]) -> bool:
    with _lock:
        data = load_tasks()
        t = data.get("tasks", [])
        t.append({"id": int(time.time() * 1000), **task})
        data["tasks"] = t
        return save_tasks(data)


class MemoryManager:
    """Backward-compatible MemoryManager class wrapping the functional API."""

    def __init__(self, path: Optional[str] = None) -> None:
        self.path = Path(path or config.MEMORY_PATH)
        self._lock = threading.RLock()
        # ensure file exists
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if not self.path.exists():
                default = {"conversations": [], "people": {}, "preferences": {}, "usage_history": []}
                self.path.write_text(json.dumps(default, indent=2), encoding="utf-8")
        except Exception as e:
            logger.exception("Failed to initialize memory file: %s", e)

    def load_memory(self) -> Dict[str, Any]:
        with self._lock:
            try:
                content = self.path.read_text(encoding="utf-8")
                data = json.loads(content)
                logger.debug("Memory loaded")
                return data
            except Exception as e:
                logger.exception("Failed to load memory: %s", e)
                return {"conversations": [], "people": {}, "preferences": {}, "usage_history": []}

    def update_memory(self, updates: Dict[str, Any]) -> bool:
        with self._lock:
            try:
                data = self.load_memory()
                for k, v in updates.items():
                    data[k] = v
                self.path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
                logger.info("Memory updated: %s", list(updates.keys()))
                return True
            except Exception as e:
                logger.exception("Failed to update memory: %s", e)
                return False

    def get_value(self, key: str, default: Any = None) -> Any:
        try:
            data = self.load_memory()
            return data.get(key, default)
        except Exception as e:
            logger.exception("Failed to get memory value: %s", e)
            return default
