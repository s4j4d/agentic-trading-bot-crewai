# Paper Execution
# -----------
# Paper execution client — simulates trading without sending orders to any venue.
# Uses snapshots of account state for price and fills.
# Inherits from ExecutionAbstract.
# -------------------------

from __future__ import annotations

import abc
import json
import os
import time
from typing import Any, Optional

from crypto_council_flow.tools.execution_abstract import ExecutionAbstract, ExecutionError, ExecutionHalted, Balance, OrderRequest, OrderResult, OrderSide, OrderStatus, OrderType, Fill
from crypto_council_flow.tools.nobitex_client import NobitexClient


class PaperExecution(ExecutionAbstract):
    """Paper execution client — simulates trading without sending orders to any venue.

    Uses snapshots of account state for price and fills. Suitable for backtesting
    and strategy development without risking capital.
    
    Inherits from ExecutionAbstract so the flow can swap between paper and live
    execution by changing the client injected into the main loop.
    """
    
    def __init__(self, nobitex_client: Optional[NobitexClient] = None):
        self._nobitex_client = nobitex_client or NobitexClient()
        self._account_state: dict[str, dict[str, Any]] = {
            # Initialize with empty state
        }
        self._order_counter = 0
    
    # ------------------------------------------------------------------
    # Account state
    # ------------------------------------------------------------------
    
    def get_balances(self, assets: list[str] | None = None) -> list[Balance]:
        """Return balances from simulated account state."""
        # Return simulated balances based on account state
        result: list[Balance] = []
        for asset, state in self._account_state.items():
            if assets and asset.upper() not in assets:
                continue
            free = float(state.get("free", 0))
            locked = float(state.get("locked", 0))
            total = free + locked
            result.append(Balance(asset=asset, free=free, locked=locked, total=total))
        if assets is not None:
            requested = {a.upper() for a in assets}
            result = [b for b in result if b.asset in requested]
        return result
    
    # ------------------------------------------------------------------
    # Trading
    # ------------------------------------------------------------------
    
    def place_order(self, request: OrderRequest) -> OrderResult:
        """Place a paper order — simulate fill at snapshot price."""
        self._order_counter += 1
        order_id = f"paper-{self._order_counter}"
        
        # Simulate a fill at midpoint price
        # In a real implementation, this would use snapshot prices
        snapshot_price = Decimal("100.0")  # Placeholder
        
        filled_qty = Decimal(request.qty) if request.qty else Decimal("0")
        
        return OrderResult(
            order_id=order_id,
            client_order_id=request.client_order_id,
            symbol=request.symbol,
            side=request.side,
            type=request.type,
            status=OrderStatus.FILLED,
            qty=float(filled_qty),
            filled_qty=float(filled_qty),
            remaining_qty=Decimal("0"),
            limit_price=float(snapshot_price),
            avg_fill_price=float(snapshot_price),
            cost=float(filled_qty * snapshot_price),
            fee=Decimal("0.001") * filled_qty,  # 0.1% fee
            fee_currency=request.symbol.split("-")[1].upper() if "-" in request.symbol else "USD",
            timestamp=int(time.time()),
        )
    
    def cancel_order(self, symbol: str, order_id: str) -> OrderResult:
        """Cancel a paper order."""
        return OrderResult(
            order_id=order_id,
            client_order_id=order_id,
            symbol=symbol,
            side=OrderSide.SELL,
            type=OrderType.LIMIT,
            status=OrderStatus.CANCELED,
            qty=Decimal("0"),
            filled_qty=Decimal("0"),
            remaining_qty=Decimal("0"),
            limit_price=Decimal("0"),
            avg_fill_price=Decimal("0"),
            cost=Decimal("0"),
            fee=Decimal("0"),
            fee_currency="USD",
            timestamp=int(time.time()),
        )
    
    def get_order(self, symbol: str, order_id: str) -> OrderResult | None:
        """Get paper order state."""
        # Check if order exists in simulated state
        return OrderResult(
            order_id=order_id,
            client_order_id=order_id,
            symbol=symbol,
            side=OrderSide.BUY,
            type=OrderType.LIMIT,
            status=OrderStatus.FILLED,
            qty=Decimal("1"),
            filled_qty=Decimal("1"),
            remaining_qty=Decimal("0"),
            limit_price=Decimal("100.0"),
            avg_fill_price=Decimal("100.0"),
            cost=Decimal("100.0"),
            fee=Decimal("0.001"),
            fee_currency="USD",
            timestamp=int(time.time()),
        )
    
    def get_open_orders(self, symbol: str | None = None) -> list[OrderResult]:
        """Get open paper orders."""
        # Return simulated open orders
        return []
    
    def get_fills(self, since: int | None = None, symbol: str | None = None) -> list[Fill]:
        """Get paper fills."""
        # Return simulated fills
        return []


__all__ = ["PaperExecution"]
