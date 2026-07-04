"""Simple synchronous event bus for application-internal messages."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from typing import Any


EventCallback = Callable[[Any], None]


class EventBus:
    """Dispatch events by name to subscribed callbacks."""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[EventCallback]] = defaultdict(list)

    def subscribe(self, event_name: str, callback: EventCallback) -> None:
        """Register a callback for an event name."""
        if callback not in self._subscribers[event_name]:
            self._subscribers[event_name].append(callback)

    def unsubscribe(self, event_name: str, callback: EventCallback) -> None:
        """Remove a callback from an event name if it is registered."""
        callbacks = self._subscribers.get(event_name)
        if callbacks is None:
            return

        if callback in callbacks:
            callbacks.remove(callback)

        if not callbacks:
            self._subscribers.pop(event_name, None)

    def publish(self, event_name: str, payload: Any) -> None:
        """Send a payload to every callback subscribed to the event name."""
        for callback in list(self._subscribers.get(event_name, ())):
            callback(payload)
