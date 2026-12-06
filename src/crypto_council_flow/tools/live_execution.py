"""Live execution on a venue client (currently Nobitex).

``LiveExecution`` is the live-mode implementation of :class:`ExecutionAbstract`.
It owns no transport of its own: every request goes through a
:class:`NobitexClient` instance, which implements the exchange interface
(market data) and exposes the authenticated order endpoints. That keeps venue
plumbing in one place and makes the execution mode (paper vs live) the only
thing the flow has to choose.

Selected by ``EXECUTION_MODE=live``; ``EXECUTION_EXCHANGE`` (default
``nobitex``) picks the registered venue factory.
"""

from __future__ import annotations

from typing import Any

from crypto_council_flow.tools.execution_abstract import (
    Balance,
    ExecutionAbstract,
    ExecutionError,
    Fill,
    OrderRequest,
    OrderResult,
    register_execution_client,
)
from crypto_council_flow.tools.nobitex_client import NobitexClient


class LiveExecution(ExecutionAbstract):
    """Real-money execution delegated to a venue client.

    The client is injected so callers can share one authenticated connection
    (and its min-notional cache) between market data and execution:

    >>> LiveExecution(NobitexClient())          # explicit client
    >>> LiveExecution()                         # built from env credentials

    Anything not part of :class:`ExecutionAbstract` (``apply_plan``,
    ``build_order_payload``, ``_min_notional_cache``, ...) is delegated to the
    client, so venue-specific helpers stay reachable without being duplicated.
    """

    is_simulated = False

    def __init__(self, client: NobitexClient | None = None, **client_kwargs: Any):
        self._client = client if client is not None else NobitexClient(**client_kwargs)
        if not self._client.api_key:
            raise ExecutionError(
                "live execution requires EXCHANGE_API_KEY (and EXCHANGE_API_SECRET "
                "for Ed25519 API-key auth)",
                exchange=self.name,
            )
        super().__init__(quote_currency=self._client.quote_currency)

    @property
    def client(self) -> NobitexClient:
        """The venue client backing this execution mode."""
        return self._client

    @property
    def name(self) -> str:
        return self._client.name

    # -- account state ------------------------------------------------------

    def get_balances(self, assets: list[str] | None = None) -> list[Balance]:
        return self._client.get_balances(assets)

    # -- trading ------------------------------------------------------------

    def place_order(self, request: OrderRequest) -> OrderResult:
        return self._client.place_order(request)

    def cancel_order(self, symbol: str, order_id: str) -> OrderResult:
        return self._client.cancel_order(symbol, order_id)

    def get_order(self, symbol: str, order_id: str) -> OrderResult | None:
        return self._client.get_order(symbol, order_id)

    def get_open_orders(self, symbol: str | None = None) -> list[OrderResult]:
        return self._client.get_open_orders(symbol)

    def get_fills(
        self, since: int | None = None, symbol: str | None = None
    ) -> list[Fill]:
        return self._client.get_fills(since, symbol)

    # -- reconciliation / hooks --------------------------------------------

    def reconcile(self, fills, positions, **kwargs):
        return self._client.reconcile(fills, positions, **kwargs)

    def get_market_constraints(self, symbol: str) -> dict[str, Any]:
        return self._client.get_market_constraints(symbol)

    def describe(self) -> str:
        return f"{self.name} (quote={self.quote_currency}, simulated=False)"

    def close(self) -> None:
        self._client.close()

    def __getattr__(self, item: str) -> Any:
        # Venue-specific helpers (apply_plan, build_order_payload, caches).
        # Guarded so pickling/introspection before __init__ cannot recurse.
        client = self.__dict__.get("_client")
        if client is None:
            raise AttributeError(item)
        return getattr(client, item)


# Self-registration for the factory (matched against EXECUTION_EXCHANGE=nobitex).
register_execution_client("nobitex", LiveExecution)

__all__ = ["LiveExecution"]
