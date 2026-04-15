import threading
import time


class TTLCache:
    def __init__(self, default_ttl=300, max_entries=512):
        self.default_ttl = int(default_ttl)
        self.max_entries = int(max_entries)
        self._lock = threading.Lock()
        self._store = {}

    def _purge_expired(self):
        now = time.time()
        expired = [key for key, (_, expires_at) in self._store.items() if expires_at <= now]
        for key in expired:
            self._store.pop(key, None)

    def _evict_if_needed(self):
        if len(self._store) <= self.max_entries:
            return
        oldest_key = min(self._store, key=lambda key: self._store[key][1])
        self._store.pop(oldest_key, None)

    def get(self, key):
        with self._lock:
            item = self._store.get(key)
            if not item:
                return None
            value, expires_at = item
            if expires_at <= time.time():
                self._store.pop(key, None)
                return None
            return value

    def set(self, key, value, ttl=None):
        ttl_value = self.default_ttl if ttl is None else int(ttl)
        expires_at = time.time() + max(1, ttl_value)
        with self._lock:
            self._purge_expired()
            self._store[key] = (value, expires_at)
            self._evict_if_needed()
        return value

    def get_or_set(self, key, loader, ttl=None):
        cached = self.get(key)
        if cached is not None:
            return cached

        value = loader()
        if value is None:
            return None
        return self.set(key, value, ttl=ttl)


default_cache = TTLCache(default_ttl=300, max_entries=1024)
