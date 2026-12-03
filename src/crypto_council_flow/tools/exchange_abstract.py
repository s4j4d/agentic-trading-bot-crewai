# Exchange Abstract Interface
# -------------------------
# Abstract base class for exchange clients.
# Defines the interface for market data tools.
# NobitexClient implements this interface.
# -------------------------

from __future__ import annotations

import abc
import json
import os
import time
from typing import Any, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T", bound="ExchangeAbstract")


class ExchangeAbstract(abc.ABC):
    """Abstract base for exchange HTTP clients.

    Provides the interface for market data tools so the scout/analysis
    agents can work with any exchange by swapping the implementation.
    """
    
    @abc.abstractmethod
    def get_ticker(self, symbol: str) -> dict[str, Any] | None:
        """Get current ticker price for a symbol."""
        
    @abc.abstractmethod
    def list_markets(self) -> list[dict[str, Any]]:
        """List available markets."""
        
    @abc.abstractmethod
    def get_ohlc(self, symbol: str, timeframe: str, from_ts: int, to_ts: int) -> list[list[float]]:
        """Get OHLCV candles."""


def _cache_get(tool_name: str, params: dict) -> str | None:
    return None


def _cache_put(tool_name: str, params: dict, result: str) -> None:
    pass


def _error(message: str) -> str:
    return json.dumps({"error": message})


__all__ = [
    "ExchangeAbstract",
]
