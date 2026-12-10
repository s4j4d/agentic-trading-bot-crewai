"""Account-size resolution: CLI > env > live venue wallet > default.

The account size sizes every order and the daily-loss breaker, so in live mode
it must come from what the venue actually holds. These tests pin the precedence
order and every fall-through, with a fake client so nothing touches the network.
"""

from __future__ import annotations

import pytest

import crypto_council_flow.main as main_mod
from crypto_council_flow.main import (
    DEFAULT_ACCOUNT_SIZE,
    _account_value_from_client,
    _env_account_size,
    _resolve_account_size,
)
from crypto_council_flow.tools.execution_abstract import Balance, ExecutionHalted


class FakeClient:
    """Minimal ExecutionAbstract stand-in: balances + tickers, no transport."""

    name = "fake"

    def __init__(self, balances=None, tickers=None, quote_currency="rls"):
        self.quote_currency = quote_currency
        self._balances = balances if balances is not None else []
        self._tickers = tickers or {}
        self.closed = False

    def get_balances(self, assets=None):
        return list(self._balances)

    def get_ticker(self, symbol):
        return self._tickers.get(symbol)

    def close(self):
        self.closed = True


def _bal(asset, total):
    return Balance(asset=asset, free=total, locked=0.0, total=total)


# ---------------------------------------------------------------------------
# _env_account_size
# ---------------------------------------------------------------------------

def test_env_blank_is_none(monkeypatch):
    monkeypatch.delenv("COUNCIL_ACCOUNT_SIZE", raising=False)
    assert _env_account_size() is None


def test_env_valid_value(monkeypatch):
    monkeypatch.setenv("COUNCIL_ACCOUNT_SIZE", "250000")
    assert _env_account_size() == 250_000.0


def test_env_junk_is_none(monkeypatch):
    monkeypatch.setenv("COUNCIL_ACCOUNT_SIZE", "not-a-number")
    assert _env_account_size() is None


def test_env_non_positive_is_none(monkeypatch):
    monkeypatch.setenv("COUNCIL_ACCOUNT_SIZE", "-5")
    assert _env_account_size() is None


# ---------------------------------------------------------------------------
# _account_value_from_client
# ---------------------------------------------------------------------------

def test_value_sums_cash_and_priced_assets():
    client = FakeClient(
        balances=[_bal("RLS", 1_000_000.0), _bal("BTC", 0.5)],
        tickers={"BTC-RLS": {"last": 5_000_000.0}},
    )
    assert _account_value_from_client(client, "rls") == pytest.approx(
        1_000_000.0 + 0.5 * 5_000_000.0
    )


def test_value_skips_unpriced_assets():
    """No ticker -> the asset is excluded, not counted at zero."""
    client = FakeClient(
        balances=[_bal("RLS", 1_000.0), _bal("ZZZ", 99.0)],
        tickers={},  # no ticker for ZZZ
    )
    assert _account_value_from_client(client, "rls") == pytest.approx(1_000.0)


def test_value_none_when_nothing_priceable():
    client = FakeClient(balances=[_bal("ZZZ", 5.0)], tickers={})
    assert _account_value_from_client(client, "rls") is None


def test_value_empty_wallet_is_none():
    assert _account_value_from_client(FakeClient(balances=[]), "rls") is None


def test_value_balance_error_is_none():
    class Boom(FakeClient):
        def get_balances(self, assets=None):
            raise RuntimeError("API down")

    assert _account_value_from_client(Boom(), "rls") is None


# ---------------------------------------------------------------------------
# _resolve_account_size precedence
# ---------------------------------------------------------------------------

def test_cli_wins_over_everything(monkeypatch):
    monkeypatch.setenv("COUNCIL_ACCOUNT_SIZE", "999")
    monkeypatch.setenv("EXECUTION_MODE", "live")
    assert _resolve_account_size(42.0) == 42.0


def test_env_wins_over_venue(monkeypatch):
    monkeypatch.setenv("COUNCIL_ACCOUNT_SIZE", "777")
    monkeypatch.setenv("EXECUTION_MODE", "live")
    monkeypatch.setattr(
        main_mod, "get_execution_client", lambda: FakeClient(balances=[_bal("RLS", 1e9)])
    )
    assert _resolve_account_size(None) == 777.0


def test_paper_mode_uses_default(monkeypatch):
    monkeypatch.delenv("COUNCIL_ACCOUNT_SIZE", raising=False)
    monkeypatch.setenv("EXECUTION_MODE", "paper")
    assert _resolve_account_size(None) == DEFAULT_ACCOUNT_SIZE


def test_live_mode_sizes_from_wallet(monkeypatch):
    monkeypatch.delenv("COUNCIL_ACCOUNT_SIZE", raising=False)
    monkeypatch.setenv("EXECUTION_MODE", "live")
    monkeypatch.setenv("EXCHANGE_QUOTE", "rls")
    client = FakeClient(
        balances=[_bal("RLS", 2_000_000.0), _bal("BTC", 1.0)],
        tickers={"BTC-RLS": {"last": 3_000_000.0}},
    )
    monkeypatch.setattr(main_mod, "get_execution_client", lambda: client)
    assert _resolve_account_size(None) == pytest.approx(5_000_000.0)
    assert client.closed is True  # the probe client is closed after use


def test_live_mode_falls_back_when_wallet_unpriceable(monkeypatch):
    monkeypatch.delenv("COUNCIL_ACCOUNT_SIZE", raising=False)
    monkeypatch.setenv("EXECUTION_MODE", "live")
    monkeypatch.setattr(
        main_mod, "get_execution_client", lambda: FakeClient(balances=[])
    )
    assert _resolve_account_size(None) == DEFAULT_ACCOUNT_SIZE


def test_live_mode_halted_is_default(monkeypatch):
    monkeypatch.delenv("COUNCIL_ACCOUNT_SIZE", raising=False)
    monkeypatch.setenv("EXECUTION_MODE", "halted")

    def _halt():
        raise ExecutionHalted("kill switch")

    monkeypatch.setattr(main_mod, "get_execution_client", _halt)
    assert _resolve_account_size(None) == DEFAULT_ACCOUNT_SIZE
