"""A small in-process map with a size cap, an expiry, and a lock (PY-CONC-003)."""

import threading
import time
from collections import OrderedDict
from collections.abc import Callable


class BoundedMap[KeyT, ValueT]:
    """Remembers at most ``max_size`` entries, each for at most ``ttl`` seconds.

    An entry that is full or expired is dropped, the oldest first, and ``on_drop`` gets the
    value so a resource such as a client can be closed. Every method takes one lock, so
    threads of the API and of the worker can share a map.
    """

    def __init__(
        self,
        max_size: int,
        ttl: float,
        *,
        clock: Callable[[], float] = time.monotonic,
        on_drop: Callable[[ValueT], None] | None = None,
    ) -> None:
        """Store the limits.

        Args:
            max_size: Most entries kept.
            ttl: Seconds an entry is kept after it was put.
            clock: Monotonic seconds, replaced in tests.
            on_drop: Called with each value that expires or is pushed out.
        """
        self._max_size = max_size
        self._ttl = ttl
        self._clock = clock
        self._on_drop = on_drop
        self._lock = threading.Lock()
        self._items: OrderedDict[KeyT, tuple[float, ValueT]] = OrderedDict()

    def get(self, key: KeyT) -> ValueT | None:
        """Return a value that has not expired.

        Args:
            key: Key to read.

        Returns:
            The value, or None when it is absent or expired.
        """
        with self._lock:
            self._expire()
            found = self._items.get(key)
            return None if found is None else found[1]

    def put(self, key: KeyT, value: ValueT) -> None:
        """Store a value, and push out the oldest entry when the map is full.

        Args:
            key: Key to write.
            value: Value to keep.
        """
        with self._lock:
            self._expire()
            self._insert(key, value)

    def get_or_create(self, key: KeyT, create: Callable[[], ValueT]) -> ValueT:
        """Return the value of a key, and build and keep one when it is absent.

        Args:
            key: Key to read.
            create: Builds the value. It runs under the lock, so it must be quick.

        Returns:
            The kept or the new value.
        """
        with self._lock:
            self._expire()
            found = self._items.get(key)
            if found is not None:
                return found[1]
            value = create()
            self._insert(key, value)
            return value

    def __len__(self) -> int:
        """Return how many entries are kept."""
        with self._lock:
            self._expire()
            return len(self._items)

    def _insert(self, key: KeyT, value: ValueT) -> None:
        """Add an entry as the newest one. The lock is held."""
        old = self._items.pop(key, None)
        if old is not None and old[1] is not value:
            self._drop(old[1])
        while len(self._items) >= self._max_size:
            self._drop(self._items.popitem(last=False)[1][1])
        self._items[key] = (self._clock() + self._ttl, value)

    def _expire(self) -> None:
        """Drop the expired entries. They are the oldest ones. The lock is held."""
        now = self._clock()
        while self._items:
            key, (until, value) = next(iter(self._items.items()))
            if until > now:
                return
            del self._items[key]
            self._drop(value)

    def _drop(self, value: ValueT) -> None:
        """Tell the owner that a value left the map."""
        if self._on_drop is not None:
            self._on_drop(value)
