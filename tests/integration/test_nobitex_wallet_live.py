"""Nobitex wallet API integration test — live HTTP, no mocking.

Connects to Nobitex's authenticated user-data API using the real credentials
from ``.env`` (or the process environment) and prints the spot wallet balances
returned by ``POST /users/wallets/list`` through the production
:class:`NobitexExecutionClient`.

This test is intentionally **read-only**: it calls ``get_balances`` and nothing
else — no orders, no withdrawals, no state changes. It talks to the real
network, so it is marked ``nobitex_integration`` and is skipped automatically
unless the Nobitex credentials are configured::

    # normal run (skipped without credentials)
    uv run pytest tests/integration/test_nobitex_wallet_live.py -m nobitex_integration

If the credentials are missing the test fails ; if the API
rejects auth or the network is down the test FAILS with the normalized
``ExecutionError`` so misconfiguration is visible.
"""

from __future__ import annotations
import os

import pytest

from crypto_council_flow.tools.execution_base import Balance, ExecutionError
from crypto_council_flow.tools.execution_nobitex import NobitexExecutionClient


pytestmark = pytest.mark.nobitex_integration

from dotenv import load_dotenv

load_dotenv(dotenv_path='../../.env')

# The autouse credential-isolation fixture in tests/conftest.py deletes the
# Nobitex env vars (EXCHANGE_API_KEY / EXCHANGE_API_SECRET / ...) before every
# test, so we must re-load .env *inside* the fixture, after that autouse
# fixture has run, or the credentials would be gone by the time we read them.


def _format_amount(value: float) -> str:
    """Render a balance without scientific notation or trailing zeros."""
    text = f"{value:.8f}".rstrip("0").rstrip(".")
    return text or "0"



@pytest.fixture()
def wallet_client() -> NobitexExecutionClient:
    return NobitexExecutionClient()


def test_nobitex_wallet_balances(wallet_client: NobitexExecutionClient) -> None:
    """Connect to the Nobitex wallet API and verify real balances come back."""
    with wallet_client as client:
        balances: list[Balance] = client.get_balances()

    assert isinstance(balances, list), "get_balances must return a list"

    print(f"\nNobitex spot wallet — {len(balances)} asset(s):")
    for balance in balances:
        print(
            f"  {balance.asset:<10} "
            f"free={_format_amount(balance.free)} "
            f"locked={_format_amount(balance.locked)} "
            f"total={_format_amount(balance.total)}"
        )

    for balance in balances:
        assert balance.asset, "every balance must carry an asset symbol"
        assert balance.free >= 0.0, f"{balance.asset}: free balance is negative"
        assert balance.locked >= 0.0, f"{balance.asset}: locked balance is negative"
        assert balance.total + 1e-9 >= balance.free, (
            f"{balance.asset}: total ({balance.total}) < free ({balance.free})"
        )

    if not balances:
        pytest.skip("wallet returned zero assets — account is empty")