"""The company desk's clock: every few seconds it reviews new complaints, places the calls staff
approved, and takes in the calls that ended."""

import asyncio
import contextlib
import logging
from datetime import timedelta

from arzi.calls.sarvam import SarvamAnalytics
from arzi.company.desk import CompanyDesk
from arzi.core.exceptions import ArziError

logger = logging.getLogger(__name__)
EVERY_SECONDS = 15
LOOK_BACK = timedelta(hours=3)


class CompanyRunner:
    def __init__(self, desk: CompanyDesk, analytics: SarvamAnalytics) -> None:
        self._desk = desk
        self._analytics = analytics  # of the calling agent, not of the helpline's
        self._wake = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    def poke(self) -> None:
        """Look now (staff approved a call, or a call ended)."""
        self._wake.set()

    async def run_once(self) -> None:
        for step in (self._finish, self._desk.review_due, self._desk.dial_due):
            try:
                await step()
            except ArziError as exc:
                logger.warning("the company desk missed a step: %s", exc)
            except Exception:
                logger.exception("the company desk missed a step")

    async def _finish(self) -> None:
        if await self._desk.calls_out():
            ended = await self._analytics.recent(LOOK_BACK) if self._analytics.ready else []
            await self._desk.finish_calls(ended)

    async def _loop(self) -> None:
        while True:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._wake.wait(), timeout=EVERY_SECONDS)
            self._wake.clear()
            await self.run_once()

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
