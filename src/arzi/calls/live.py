"""Live updates to the page: each change to a call is pushed to everyone watching that number."""

import asyncio
from collections import defaultdict

Payload = dict[str, object]


class Subscription:
    """One page watching one number. ``close`` it when the page goes away."""

    def __init__(self, hub: LiveHub, phone: str) -> None:
        self._hub = hub
        self._phone = phone
        self.queue: asyncio.Queue[Payload] = asyncio.Queue(maxsize=8)

    async def next(self, within: float) -> Payload | None:
        """The next update, or None if nothing came within ``within`` seconds.

        Waiting on the queue (not on an async generator) is what makes a timeout safe: a
        cancelled ``queue.get()`` leaves the subscription usable, while a cancelled generator
        is closed and the next read fails.
        """
        try:
            return await asyncio.wait_for(self.queue.get(), timeout=within)
        except TimeoutError:
            return None

    def close(self) -> None:
        self._hub.unsubscribe(self._phone, self)


class LiveHub:
    """Fan-out of call payloads by phone number (one process, so plain in-memory queues)."""

    def __init__(self) -> None:
        self._subscribers: dict[str, set[Subscription]] = defaultdict(set)

    def publish(self, phone: str, payload: Payload) -> None:
        """Send ``payload`` to every page watching ``phone``. A slow page drops old updates."""
        for sub in list(self._subscribers.get(phone, ())):
            if sub.queue.full():
                sub.queue.get_nowait()
            sub.queue.put_nowait(payload)

    def subscribe(self, phone: str) -> Subscription:
        """Start watching ``phone``."""
        sub = Subscription(self, phone)
        self._subscribers[phone].add(sub)
        return sub

    def unsubscribe(self, phone: str, sub: Subscription) -> None:
        """Stop delivering to ``sub`` (safe to call twice)."""
        subs = self._subscribers.get(phone)
        if subs is None:
            return
        subs.discard(sub)
        if not subs:
            del self._subscribers[phone]
