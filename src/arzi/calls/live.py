"""Live updates to the page: each change to a call is pushed to everyone watching that number."""

import asyncio
from collections import defaultdict
from collections.abc import AsyncIterator


class LiveHub:
    """Fan-out of call payloads by phone number (one process, so plain in-memory queues)."""

    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue[dict[str, object]]]] = defaultdict(set)

    def publish(self, phone: str, payload: dict[str, object]) -> None:
        """Send ``payload`` to every page watching ``phone``. A slow page drops old updates."""
        for queue in list(self._subscribers.get(phone, ())):
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(payload)

    async def subscribe(self, phone: str) -> AsyncIterator[dict[str, object]]:
        """Yield each new payload for ``phone`` until the caller stops iterating."""
        queue: asyncio.Queue[dict[str, object]] = asyncio.Queue(maxsize=8)
        self._subscribers[phone].add(queue)
        try:
            while True:
                yield await queue.get()
        finally:
            self._subscribers[phone].discard(queue)
            if not self._subscribers[phone]:
                del self._subscribers[phone]
