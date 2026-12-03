# Live Execution
# -----------
# Live execution client — uses NobitexClient to trade on Nobitex venue.
# Inherits from ExecutionAbstract and uses NobitexClient instances.
# -------------------------

from __future__ import annotations

import abc
import json
import os
import time
from typing import Any, Optional

from crypto_council_flow.tools.exchange_abstract import ExchangeAbstract
from crypto_council_flow.tools.execution_abstract import ExecutionAbstract, ExecutionError, ExecutionHalted, Balance, OrderRequest, OrderResult, OrderSide, OrderStatus, OrderType, Fill
from crypto_council_flow.tools.nobitex_client import NobitexClient


class LiveExecution(ExecutionAbstract):
    """Live execution client — uses NobitexClient to trade on Nobitex venue.

    Inherits from ExecutionAbstract and uses NobitexClient instances for
    real trading. The NobitexClient is injected via the client property,
    allowing the main loop to swap clients or configure credentials dynamically.
    """
    
    def __init__(self, nobitex_client: Optional[NobitexClient] = None):
        self._nobitex_client = nobitex_client or NobitexClient()
        self._account_state: dict[str, dict[str, Any]] = {
            # Initialize with empty state
        }
        self._order_counter = 0
    
    # ------------------------------------------------------------------
    # Property: NobitexClient instance
    # ------------------------------------------------------------------
    
    @property
    def client(self) -> NobitexClient:
        """Get the NobitexClient instance used for trading."""
        return self._nobitex_client
    
    @client.setter
    def client(self, value: NobitexClient) -> None:
        """Set the NobitexClient instance."""
        self._nobitex_client = value
    
    # ------------------------------------------------------------------
    # Account state
    # ------------------------------------------------------------------
    
    def get_balances(self, assets: list[str] | None = None) -> list[Balance]:
        """Return balances from Nobitex account via NobitexClient."""
        if self._nobitex_client is None:
            raise ExecutionError("NobitexClient not configured")
        return self._nobitex_client.get_balances(assets)
    
    # ------------------------------------------------------------------
    # Trading
    # ------------------------------------------------------------------
    
    def place_order(self, request: OrderRequest) -> OrderResult:
        """Place a live order via NobitexClient."""
        if self._nobitex_client is None:
            raise ExecutionError("NobitexClient not configured")
        return self._nobitex_client.place_order(request)
    
    def cancel_order(self, symbol: str, order_id: str) -> OrderResult:
        """Cancel a live order via NobitexClient."""
        if self._nobitex_client is None:
            raise ExecutionError("NobitexClient not configured")
        return self._nobitex_client.cancel_order(symbol, order_id)
    
    def get_order(self, symbol: str, order_id: str) -> OrderResult | None:
        """Get order state via NobitexClient."""
        if self._nobitex_client is None:
            raise ExecutionError("NobitexClient not configured")
        return self._nobitex_client.get_order(symbol, order_id)
    
    def get_open_orders(self, symbol: str | None = None) -> list[OrderResult]:
        """Get open orders via NobitexClient."""
        if self._nobitex_client is None:
            raise ExecutionError("NobitexClient not configured")
        return self._nobitex_client.get_open_orders(symbol)
    
    def get_fills(self, since: int | None = None, symbol: str | None = None) -> list[Fill]:
        """Get fills via NobitexClient."""
        if self._nobitex_client is None:
            raise ExecutionError("NobitexClient not configured")
        return self._nobitex_client.get_fills(since, symbol)


__all__ = ["LiveExecution"]
