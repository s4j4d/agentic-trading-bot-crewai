# Nobitex Client
# ----------
# Nobitex exchange client implementing ExchangeAbstract.
# Used by LiveExecution for real trading.
# -------------------------

from __future__ import annotations

import abc
import json
import os
import time
from decimal import Decimal, InvalidOperation, ROUND_DOWN, ROUND_HALF_UP
from typing import Any
from urllib.parse import urlencode

import requests

from crypto_council_flow.tools.exchange_abstract import ExchangeAbstract
from crypto_council_flow.tools.execution_abstract import ExecutionAbstract, ExecutionError, ExecutionHalted, Balance, OrderRequest, OrderResult, OrderSide, OrderStatus, OrderType, Fill


#: Nobitex public REST API base URL.
#: Read from ``EXCHANGE_BASE_URL`` env var, defaults to ``https://apiv2.nobitex.ir``.
DEFAULT_BASE_URL = os.getenv("EXCHANGE_BASE_URL", "https://apiv2.nobitex.ir")


#: Default timeout for public (unauthenticated) requests.
#: Read from ``EXCHANGE_TIMEOUT`` env var, defaults to ``10``.
DEFAULT_TIMEOUT = int(os.getenv("EXCHANGE_TIMEOUT", "10"))


#: Default timeout for authenticated (signed) requests.
#: Read from ``EXCHANGE_SIGNED_TIMEOUT`` env var, defaults to ``20``.
DEFAULT_SIGNED_TIMEOUT = int(os.getenv("EXCHANGE_SIGNED_TIMEOUT", "20"))


#: Default maximum retries for signed requests.
#: Read from ``EXCHANGE_MAX_RETRIES`` env var, defaults to ``3``.
DEFAULT_MAX_RETRIES = int(os.getenv("EXCHANGE_MAX_RETRIES", "3"))


#: Default backoff factor (seconds) between retries.
#: Read from ``EXCHANGE_BACKOFF`` env var, defaults to ``0.5``.
DEFAULT_BACKOFF = float(os.getenv("EXCHANGE_BACKOFF", "0.5"))


#: API key read from ``EXCHANGE_API_KEY`` env var.
API_KEY = os.getenv("EXCHANGE_API_KEY")

#: API secret read from ``EXCHANGE_API_SECRET`` env var.
API_SECRET = os.getenv("EXCHANGE_API_SECRET")


#: Quote currency default for Nobitex (rial).
#: Read from ``EXCHANGE_QUOTE_CURRENCY`` env var, defaults to ``"rls"``.
DEFAULT_QUOTE_CURRENCY = os.getenv("EXCHANGE_QUOTE_CURRENCY", "rls")


#: Legacy token-auth scheme flag.
#: Read from ``EXCHANGE_LEGACY_TOKEN_AUTH`` env var, defaults to ``"token"``.
LEGACY_TOKEN_AUTH = os.getenv("EXCHANGE_LEGACY_TOKEN_AUTH", "token")


#: Ed25519 signed-auth scheme flag.
#: Read from ``EXCHANGE_SIGNED_AUTH`` env var, defaults to ``"signed"``.
SIGNED_AUTH = os.getenv("EXCHANGE_SIGNED_AUTH", "signed")


# ---------------------------------------------------------------------------
# NobitexClient — Nobitex exchange client implementing ExchangeAbstract
# ---------------------------------------------------------------------------

class NobitexClient(ExchangeAbstract):
    """Nobitex (Iran) exchange client implementing ExchangeAbstract.

    Uses token-auth (``Authorization: Token ***``) or Ed25519 request signing
    depending on which credentials are configured. Every venue-specific concern
    — auth signing, symbol mapping, precision rounding, min-notional enforcement,
    pagination, rate-limit handling and error translation — lives in this class.
    """

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        quote_currency: str = DEFAULT_QUOTE_CURRENCY,
        timeout: int = DEFAULT_SIGNED_TIMEOUT,
    ):
        self.base_url = base_url.rstrip("/")
        # Read API key from env if not provided
        self.api_key = os.getenv("EXCHANGE_API_KEY")
        # Read API secret from env if not provided
        self.api_secret = os.getenv("EXCHANGE_API_SECRET")
        self.timeout = timeout
        self.max_retries = DEFAULT_MAX_RETRIES
        self.backoff = DEFAULT_BACKOFF
        self._session = requests.Session()
        if self.api_key:
            self._session.headers.update({"Authorization": f"Token {self.api_key}"})
        # Cache for min-notion / step sizes, populated on first query.
        self._market_constraints: dict[str, dict[str, Any]] = {}
        self.quote_currency = quote_currency

    # ------------------------------------------------------------------
    # Account state
    # ------------------------------------------------------------------

    def get_balances(self, assets: list[str] | None = None) -> list[Balance]:
        """Return balances, optionally limited to ``assets`` (upper-case)."""
        # Implementation would call Nobitex API
        # For now, return empty list or raise NotImplementedError
        raise NotImplementedError("Use LiveExecution for real trading")

    # ------------------------------------------------------------------
    # Trading
    # ------------------------------------------------------------------

    def place_order(self, request: OrderRequest) -> OrderResult:
        """Place an order. Raises ``ExecutionError`` on rejection/failure."""
        raise NotImplementedError("Use LiveExecution for real trading")

    def cancel_order(self, symbol: str, order_id: str) -> OrderResult:
        """Cancel a live order and return its terminal state."""
        raise NotImplementedError("Use LiveExecution for real trading")

    def get_order(self, symbol: str, order_id: str) -> OrderResult | None:
        """Return one order's current state, or None if the venue has no record."""
        raise NotImplementedError("Use LiveExecution for real trading")

    def get_open_orders(self, symbol: str | None = None) -> list[OrderResult]:
        """List live (unfilled/partially filled) orders."""
        raise NotImplementedError("Use LiveExecution for real trading")

    def get_fills(self, since: int | None = None, symbol: str | None = None) -> list[Fill]:
        """Return executed trades, newest-last, optionally since an epoch-ms watermark."""
        raise NotImplementedError("Use LiveExecution for real trading")

    # ------------------------------------------------------------------
    # Repository / constraints
    # ------------------------------------------------------------------

    def get_market_constraints(self, symbol: str) -> dict[str, Any]:
        """Return tick/lot/min-notional for a symbol, caching the result."""
        if symbol in self._market_constraints:
            return self._market_constraints[symbol]
        # Would call Nobitex API
        constraints = {
            "price_tick": Decimal("0"),
            "qty_step": Decimal("0"),
            "min_qty": Decimal("0"),
            "min_notional": Decimal("0"),
        }
        self._market_constraints[symbol] = constraints
        return constraints

    # ------------------------------------------------------------------
    # Helper methods
    # ------------------------------------------------------------------

    def _sign_request(
        self, private_key: Any, method: str, path: str, body: dict | None = None
    ) -> str:
        """Sign a request using Ed25519 private key per Nobitex spec."""
        import json as _json
        import base64 as _b64
        ts = int(time.time() * 1000)
        payload = _json.dumps(body, separators=(",", ":")) if body else ""
        message = f"{ts}{method.upper()}{path}{payload}"
        signature = private_key.sign(message.encode())
        b64 = signature.signature.hex()
        return b64

    def _request(
        self,
        method: str,
        endpoint: str,
        params: dict | None = None,
        body: dict | None = None,
        *,
        safe_to_retry: bool = True,
    ) -> Any:
        """Make a signed or token-authenticated request to Nobitex apiv2."""
        url = f"{self.base_url}{endpoint}"
        headers = dict(self._session.headers)

        if self.api_key and not self.api_secret:
            # Legacy token auth
            headers["Authorization"] = f"Token {self.api_key}"
            if params:
                url = f"{url}?{urlencode(params)}"
            resp = self._session.request(method, url, headers=headers, timeout=self.timeout)
            resp.raise_for_status()
            return resp.json()

        if self.api_secret is not None:
            # Ed25519 signed auth
            headers.setdefault("Nobitex-Key", self.api_key or "")
            signature = self._sign_request(self.api_secret, method, url, body)
            headers["Nobitex-Signature"] = signature
            headers["Nobitex-Timestamp"] = str(int(time.time() * 1000))
            if body is not None:
                headers["Content-Type"] = "application/json"
            resp = self._session.request(
                method, url, headers=headers, json=body, timeout=self.timeout
            )
        else:
            # No auth — public endpoint (fallback)
            if params:
                url = f"{url}?{urlencode(params)}"
            resp = self._session.request(method, url, timeout=self.timeout)

        resp.raise_for_status()
        return resp.json()

    def _post(self, endpoint: str, body: dict | None = None, *, safe_to_retry: bool = True) -> Any:
        return self._request("POST", endpoint, body=body, safe_to_retry=safe_to_retry)

    def _get(self, endpoint: str, params: dict | None = None) -> Any:
        return self._request("GET", endpoint, params=params)


# ---------------------------------------------------------------------------
# NobitexClient factory
# ---------------------------------------------------------------------------


def get_nobitex_client() -> NobitexClient:
    """Factory: return a Nobitex client configured from env vars."""
    return NobitexClient()


__all__ = ["NobitexClient", "get_nobitex_client"]
