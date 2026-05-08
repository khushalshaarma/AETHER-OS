from __future__ import annotations

import threading

# Global microphone lock to prevent concurrent access to the physical
# microphone device from multiple threads (wake listener, manual tests,
# etc.). Use an RLock so nested acquisition in the same thread is safe.
MIC_LOCK = threading.RLock()
