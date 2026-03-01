"""IB Gateway connection management with auto-reconnect."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

import ib_async as ibasync

from patria.config.settings import TWSSettings
from patria.utils.errors import ConnectionError

logger = logging.getLogger(__name__)

BACKOFF_SCHEDULE = [2, 5, 10, 20, 60]


class IBConnection:
    """Manages connection to IB Gateway / TWS with auto-reconnect."""

    def __init__(self, settings: TWSSettings) -> None:
        self._settings = settings
        self._ib = ibasync.IB()
        self._connected_at: datetime | None = None
        self._reconnect_attempt = 0

    @property
    def ib(self) -> ibasync.IB:
        return self._ib

    def is_connected(self) -> bool:
        return self._ib.isConnected()

    @property
    def connected_at(self) -> datetime | None:
        return self._connected_at

    async def connect(self) -> None:
        """Connect to IB Gateway."""
        try:
            await self._ib.connectAsync(
                host=self._settings.host,
                port=self._settings.port,
                clientId=self._settings.client_id,
                timeout=self._settings.timeout,
            )
            self._connected_at = datetime.now(timezone.utc)
            self._reconnect_attempt = 0
            logger.info(
                "Connected to IB Gateway at %s:%d (clientId=%d)",
                self._settings.host,
                self._settings.port,
                self._settings.client_id,
            )
        except Exception as e:
            raise ConnectionError(
                message=f"Failed to connect to IB Gateway at "
                f"{self._settings.host}:{self._settings.port}: {e}"
            )

    async def disconnect(self) -> None:
        """Disconnect from IB Gateway."""
        if self._ib.isConnected():
            self._ib.disconnect()
            self._connected_at = None
            logger.info("Disconnected from IB Gateway")

    async def ensure_connected(self) -> None:
        """Ensure we're connected, reconnecting if needed."""
        if not self._ib.isConnected():
            await self._reconnect()

    async def _reconnect(self) -> None:
        """Reconnect with exponential backoff."""
        while self._reconnect_attempt < len(BACKOFF_SCHEDULE):
            delay = BACKOFF_SCHEDULE[self._reconnect_attempt]
            self._reconnect_attempt += 1
            logger.info("Reconnecting in %d seconds (attempt %d)...", delay, self._reconnect_attempt)
            await asyncio.sleep(delay)
            try:
                await self.connect()
                return
            except ConnectionError:
                continue

        # Final attempt with max backoff
        delay = BACKOFF_SCHEDULE[-1]
        logger.info("Reconnecting in %d seconds (final attempt)...", delay)
        await asyncio.sleep(delay)
        await self.connect()  # let it raise if fails
