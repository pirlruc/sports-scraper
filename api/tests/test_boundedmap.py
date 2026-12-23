"""The in-process maps have a size, an expiry, and a lock."""

import threading

from sports_api.boundedmap import BoundedMap


class _Clock:
    """A clock that a test moves."""

    def __init__(self) -> None:
        """Start at zero."""
        self.now = 0.0

    def __call__(self) -> float:
        """Return the time."""
        return self.now


def test_an_entry_expires_after_its_ttl() -> None:
    """The value is there until the ttl and gone at the ttl."""
    clock = _Clock()
    kept: BoundedMap[str, int] = BoundedMap(4, 10.0, clock=clock)
    kept.put("a", 1)
    clock.now = 9.9
    assert kept.get("a") == 1
    clock.now = 10.0
    assert kept.get("a") is None
    assert len(kept) == 0


def test_the_oldest_entry_leaves_when_the_map_is_full() -> None:
    """A map of two keeps the two newest, and tells the owner about the one that left."""
    left: list[int] = []
    kept: BoundedMap[str, int] = BoundedMap(2, 100.0, clock=_Clock(), on_drop=left.append)
    for index, key in enumerate("abc"):
        kept.put(key, index)
    assert (kept.get("a"), kept.get("b"), kept.get("c")) == (None, 1, 2)
    assert left == [0]
    assert len(kept) == 2


def test_putting_a_key_again_replaces_it_and_moves_it_last() -> None:
    """The replaced value is dropped. The key becomes the newest, so it leaves last."""
    left: list[int] = []
    kept: BoundedMap[str, int] = BoundedMap(2, 100.0, clock=_Clock(), on_drop=left.append)
    kept.put("a", 1)
    kept.put("b", 2)
    kept.put("a", 3)
    kept.put("c", 4)
    assert (kept.get("a"), kept.get("b"), kept.get("c")) == (3, None, 4)
    assert left == [1, 2]
    kept.put("c", 4)
    assert left == [1, 2]


def test_get_or_create_builds_once() -> None:
    """A second call returns the first value and builds nothing."""
    built: list[int] = []

    def make() -> int:
        built.append(1)
        return len(built)

    kept: BoundedMap[str, int] = BoundedMap(2, 100.0)
    assert [kept.get_or_create("a", make), kept.get_or_create("a", make)] == [1, 1]
    assert built == [1]


def test_threads_never_push_the_map_over_its_size() -> None:
    """Many threads putting many keys leave at most max_size entries and raise nothing."""
    kept: BoundedMap[int, int] = BoundedMap(8, 100.0)

    def work(seed: int) -> None:
        for index in range(300):
            kept.put(seed * 1000 + index, index)
            kept.get(index)

    threads = [threading.Thread(target=work, args=(seed,)) for seed in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(kept) == 8
