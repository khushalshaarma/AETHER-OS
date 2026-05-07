"""Conversation manager for short-term context and memory injection.

Holds rolling chat history, performs short-term context management and
provides context injection for AI prompts.
"""
from typing import List, Dict, Any
import collections
import logging
import threading
from memory.memory_manager import append_conversation, load_memory, search_memory

logger = logging.getLogger(__name__)


class ConversationManager:
    def __init__(self, max_history: int = 10) -> None:
        self.max_history = max_history
        self.history: collections.deque[Dict[str, Any]] = collections.deque(maxlen=self.max_history)
        self._stream_lock = threading.RLock()
        self._streaming = False

    def add_user_message(self, text: str) -> None:
        entry = {"role": "user", "text": text}
        self.history.append(entry)
        try:
            append_conversation({"role": "user", "text": text})
        except Exception:
            logger.exception("Failed to append conversation to memory")

    def add_assistant_message(self, text: str) -> None:
        entry = {"role": "assistant", "text": text}
        self.history.append(entry)
        try:
            append_conversation({"role": "assistant", "text": text})
        except Exception:
            logger.exception("Failed to append conversation to memory")

    # Streaming helpers: allow gradually updating the assistant message
    def start_assistant_stream(self) -> None:
        with self._stream_lock:
            self._streaming = True
            entry = {"role": "assistant", "text": ""}
            self.history.append(entry)
            try:
                append_conversation({"role": "assistant", "text": ""})
            except Exception:
                logger.exception("Failed to append streaming assistant to memory")

    def update_assistant_stream(self, text: str) -> None:
        with self._stream_lock:
            if not self.history:
                return
            # update last assistant entry
            last = self.history[-1]
            if last.get("role") != "assistant":
                return
            last["text"] = text

    def end_assistant_stream(self) -> None:
        with self._stream_lock:
            self._streaming = False
            # ensure final entry saved
            if self.history and self.history[-1].get("role") == "assistant":
                try:
                    append_conversation(self.history[-1])
                except Exception:
                    logger.exception("Failed to finalize assistant stream to memory")

    def get_context(self) -> List[Dict[str, Any]]:
        return list(self.history)

    def search_long_term(self, query: str):
        try:
            return search_memory(query)
        except Exception:
            logger.exception("Long-term memory search failed")
            return []
