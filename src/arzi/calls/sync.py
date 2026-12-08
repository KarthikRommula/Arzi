"""Closes finished calls by reading Sarvam's analytics list every minute, or at once when
Sarvam's end-of-call webhook (or the page, after a website call) says a call ended."""

import asyncio
import contextlib
import logging
from datetime import timedelta

from arzi.calls.sarvam import SarvamAnalytics
from arzi.calls.service import CallService
from arzi.core.exceptions import ArziError

logger = logging.getLogger(__name__)
EVERY_SECONDS = 60
LOOK_BACK = timedelta(hours=3)


class CallSync:
    """A background loop; ``poke()`` makes it read the list now."""

    def __init__(self, service: CallService, analytics: SarvamAnalytics) -> None:
        self._service = service
        self._analytics = analytics
        self._wake = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    def poke(self) -> None:
        """Read the list now (a webhook arrived or a website call ended)."""
        self._wake.set()

    async def run_once(self) -> int:
        """Close every newly finished call; returns how many were closed."""
        if not self._analytics.ready:
            return 0
        closed = 0
        for inter in await self._analytics.recent(LOOK_BACK):
            if await self._service.finish(inter):
                closed += 1
        return closed

    async def _loop(self) -> None:
        while True:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._wake.wait(), timeout=EVERY_SECONDS)
            self._wake.clear()
            await asyncio.sleep(3)  # give Sarvam a moment to publish the interaction
            try:
                await self.run_once()
            except ArziError as exc:
                logger.warning("reading finished calls failed: %s", exc)
            except Exception:
                logger.exception("reading finished calls failed")

    def start(self) -> None:
        if self._analytics.ready and self._task is None:
            self._task = asyncio.create_task(self._loop())
            logger.info("finished calls are read from Sarvam every %ss", EVERY_SECONDS)

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
