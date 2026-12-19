"""A small shared cache for read-only auction state (wallets, the price model, team counts).

Every team asks the same questions after each sale, so computing them once and sharing the answer
turns "N teams x many queries" into "a handful of queries". Anything that changes the data (a sale,
a skip, a wallet edit, a new team) calls invalidate(). A short time limit is a safety net for changes
made outside the app, such as an import script.

Only advisory, display-only reads go through here. Anything that moves money or enforces a rule
(validating and recording a purchase) always reads the database directly.

Values are shared between callers: treat them as read-only.
"""
import threading
import time

from config import Config


class StateCache:
    def __init__(self, ttl: float = 20.0, clock=time.monotonic):
        self._ttl = ttl
        self._clock = clock
        self._items = {}          # key -> (value, expires_at)
        self._version = 0         # bumped by invalidate(); a build that started before it is not stored
        self._lock = threading.Lock()        # guards the dict and version only, never held during a build
        self._build_locks = {}    # key -> lock, so concurrent callers share one build

    def invalidate(self) -> None:
        with self._lock:
            self._version += 1
            self._items.clear()

    def get(self, key, build):
        """Return the cached value for key, calling build() (once, however many callers wait) if there is none."""
        hit = self._fresh(key)
        if hit is not None:
            return hit[0]
        with self._build_lock(key):
            hit = self._fresh(key)    # someone else may have built it while we waited
            if hit is not None:
                return hit[0]
            with self._lock:
                version = self._version
            value = build()
            with self._lock:
                if self._version == version:   # nothing changed while we were building
                    self._items[key] = (value, self._clock() + self._ttl)
            return value

    def _fresh(self, key):
        with self._lock:
            item = self._items.get(key)
            if item and item[1] > self._clock():
                return item
            return None

    def _build_lock(self, key):
        with self._lock:
            return self._build_locks.setdefault(key, threading.Lock())


state_cache = StateCache(ttl=Config.STATE_CACHE_TTL)
