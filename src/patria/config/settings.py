"""Pydantic Settings for Patria configuration.

Load order: env vars > .env > ~/.config/patria/config.toml > defaults.
"""

from __future__ import annotations

import tomllib
from typing import Any

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from patria.config.paths import config_file


class TWSSettings(BaseModel):
    """IB Gateway / TWS connection settings."""

    host: str = "127.0.0.1"
    port: int = 7497
    client_id: int = 1
    timeout: int = 10


class TradingSettings(BaseModel):
    """Trading safety and behavior settings."""

    enabled: bool = False
    paper_only: bool = True
    max_order_pct: float = 0.10
    require_confirmation: bool = True
    daily_order_limit: int = 50


class DefaultsSettings(BaseModel):
    """Default values for commands."""

    exchange: str = "SMART"
    currency: str = "USD"


class Settings(BaseSettings):
    """Main application settings."""

    model_config = SettingsConfigDict(
        env_prefix="PATRIA_",
        env_nested_delimiter="_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    broker_backend: str = Field(default="tws", alias="broker_backend")
    tws: TWSSettings = Field(default_factory=TWSSettings)
    trading: TradingSettings = Field(default_factory=TradingSettings)
    defaults: DefaultsSettings = Field(default_factory=DefaultsSettings)

    @classmethod
    def load(cls) -> Settings:
        """Load settings from config.toml, .env, and env vars."""
        toml_values = _load_toml()
        return cls(**toml_values)


def _load_toml() -> dict[str, Any]:
    """Load and flatten config.toml into a dict suitable for Settings."""
    path = config_file()
    if not path.exists():
        return {}

    with open(path, "rb") as f:
        data = tomllib.load(f)

    result: dict[str, Any] = {}

    if "broker" in data:
        broker = data["broker"]
        if "backend" in broker:
            result["broker_backend"] = broker["backend"]
        if "tws" in broker:
            result["tws"] = broker["tws"]

    if "trading" in data:
        result["trading"] = data["trading"]

    if "defaults" in data:
        result["defaults"] = data["defaults"]

    return result


CONFIG_TEMPLATE = """\
[broker]
backend = "tws"

[broker.tws]
host = "127.0.0.1"
port = 7497          # 7497 = paper, 7496 = live
client_id = 1
timeout = 10

[trading]
enabled = false       # must explicitly enable
paper_only = true     # only paper trading by default
max_order_pct = 0.10  # max 10% of account per order
require_confirmation = true
daily_order_limit = 50

[defaults]
exchange = "SMART"
currency = "USD"
"""


def get_settings() -> Settings:
    """Get the global settings instance."""
    return Settings.load()
