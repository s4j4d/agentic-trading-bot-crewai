# Execution Abstract Interface
# -------------------------
# Abstract base class for execution clients.
# Defines the interface for order placement and account state.
# PaperExecution and LiveExecution inherit from this.
# -------------------------

from __future__ import annotations

import abc
import os
from typing import Any, Callable, TypeVar

from pydantic import BaseModel, Field, model_validator

T = TypeVar("T", bound="ExecutionAbstract")


class ExecutionAbstract(abc.ABC):
    """Abstract base for execution clients.

    Mirrors the design of exchange abstract (read-only market data): concrete
    exchanges implement ExecutionAbstract so the flow can trade on any venue by
    swapping the implementation, and every caller speaks the same normalized DTOs
    regardless of the venue's wire format.

    Nothing in this module talks to a network and nothing here is exchange
    specific — auth signing, symbol formats, precision rules and min-notional
    handling live inside concrete subclasses and never leak upward.

    DTOs are deliberately modelled on the CCXT unified private API (the de-facto
    industry standard), with two deliberate deviations:

    * ``get_fills`` is named for what callers want. CCXT has no direct fills
      endpoint — spot fills come from ``fetchMyTrades`` and/or the ``trades[]`` /
      ``fee`` fields of an order object. Subclasses decide which source to use.
    * Every DTO ignores unknown keys (``extra="ignore"``) and normalises aliases,
      matching the single-canonical-shape convention used by ``PortfolioAction``
      and ``PortfolioPlan`` elsewhere in this project.
    """
    
    @abc.abstractmethod
    def get_balances(self, assets: list[str] | None = None) -> list[Any]:
        """Get balances, optionally limited to ``assets``."""
        
    @abc.abstractmethod
    def place_order(self, request: Any) -> Any:
        """Place an order. Raises ``ExecutionError`` on rejection/failure."""
        
    @abc.abstractmethod
    def cancel_order(self, symbol: str, order_id: str) -> Any:
        """Cancel a live order and return its terminal state."""
        
    @abc.abstractmethod
    def get_order(self, symbol: str, order_id: str) -> Any | None:
        """Return one order's current state, or None if the venue has no record."""
        
    @abc.abstractmethod
    def get_open_orders(self, symbol: str | None = None) -> list[Any]:
        """List live (unfilled/partially filled) orders."""
        
    @abc.abstractmethod
    def get_fills(self, since: int | None = None, symbol: str | None = None) -> list[Any]:
        """Return executed trades, newest-last, optionally since an epoch-ms watermark."""
        


def _load_builtin_clients() -> None:
    """Load built-in execution clients."""
    pass


__all__ = [
    "ExecutionAbstract",
    "ExecutionError",
    "ExecutionHalted",
    "OrderSide",
    "OrderType",
    "OrderStatus",
    "Balance",
    "OrderRequest",
    "OrderResult",
    "Fill",
]
