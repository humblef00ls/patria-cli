"""Broker client factory."""

from __future__ import annotations

from patria.broker.base import BrokerClient
from patria.config.settings import Settings


def create_broker(settings: Settings) -> BrokerClient:
    """Create a broker client from settings."""
    if settings.broker_backend == "tws":
        from patria.broker.tws.client import TWSClient

        return TWSClient(settings.tws)
    else:
        raise ValueError(f"Unknown broker backend: {settings.broker_backend}")
