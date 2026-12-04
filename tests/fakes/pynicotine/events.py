"""The part of pynicotine.events that the plugin uses.

Nicotine+ runs scheduled callbacks from a scheduler thread; this fake runs them when a
test advances its clock, in the order of their due times.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable


class Events:
    def __init__(self) -> None:
        self.now: float = 0.0
        self._scheduled: dict[int, tuple[float, Callable[[], object]]] = {}
        self._last_id: int = 0

    def schedule(self, delay: float, callback: Callable[[], object]) -> int:
        self._last_id += 1
        self._scheduled[self._last_id] = (self.now + delay, callback)
        return self._last_id

    def cancel_scheduled(self, event_id: int) -> None:
        _ = self._scheduled.pop(event_id, None)

    def advance(self, seconds: float) -> None:
        """Run each callback that falls due within the given seconds.

        The callbacks that those callbacks schedule run too when they fall due in time.
        """
        end = self.now + seconds
        while due := [item for item in self._scheduled.items() if item[1][0] <= end]:
            event_id, (due_time, callback) = min(due, key=lambda item: item[1][0])
            del self._scheduled[event_id]
            self.now = due_time
            _ = callback()
        self.now = end

    def clear(self) -> None:
        self.now = 0.0
        self._scheduled.clear()


events = Events()
