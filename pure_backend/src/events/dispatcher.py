import inspect
from collections import defaultdict
from collections.abc import Callable
from typing import Any


class EventDispatcher:
    def __init__(self) -> None:
        self._handlers: dict[str, list[Callable[[dict[str, Any]], Any]]] = defaultdict(list)

    def subscribe(self, event_type: str, handler: Callable[[dict[str, Any]], Any]) -> None:
        handlers = self._handlers[event_type]
        if handler not in handlers:
            handlers.append(handler)

    async def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        for handler in self._handlers.get(event_type, []):
            result = handler(payload)
            if inspect.isawaitable(result):
                await result


event_dispatcher = EventDispatcher()
