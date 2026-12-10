"""Portfolio manager order-placement tool (execute_plan).

The tool lets the agent place the finalized plan through the same guarded path
the flow uses. It must refuse without a staged execution context (so a unit
test or standalone run can never place real orders), execute at most once per
cycle, and surface the guarded summary back to the flow.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

import crypto_council_flow.main as main_mod
from crypto_council_flow.tools.portfolio_tools import (
    ExecutePlanTool,
    clear_execution_context,
    stage_execution_context,
    take_execution_result,
)


@pytest.fixture(autouse=True)
def _clean_context():
    clear_execution_context()
    yield
    clear_execution_context()


def _stage(**over):
    ctx = dict(
        account_size=1000.0,
        base_currency="usd",
        now=datetime(2024, 1, 1, tzinfo=timezone.utc),
        now_iso="2024-01-01T00:00:00+00:00",
        cycle=7,
        risk_snapshot={"bitcoin": {"current_price": 50000.0, "atr_pct": 2.0}},
        position_opened_utc={},
        max_hold_days=1,
        max_total_pct=0.3,
        max_single_pct=0.05,
        breaker_ledger=[],
    )
    ctx.update(over)
    stage_execution_context(**ctx)


def _stub_pipeline(monkeypatch, apply):
    monkeypatch.setattr(main_mod, "_recompute_portfolio_totals", lambda p, a: p)
    monkeypatch.setattr(main_mod, "_backfill_risk_levels", lambda p, c: p)
    monkeypatch.setattr(main_mod, "_apply_max_hold", lambda p, o, d, n: p)
    monkeypatch.setattr(main_mod, "_update_paper_ledger", apply)


def test_refuses_without_context():
    out = json.loads(ExecutePlanTool()._run(plan_json='{"actions": []}'))
    assert "error" in out
    assert "context" in out["error"].lower()


def test_invalid_plan_json_with_context():
    _stage()
    out = json.loads(ExecutePlanTool()._run(plan_json="not json"))
    assert "error" in out


def test_missing_actions_array():
    _stage()
    out = json.loads(ExecutePlanTool()._run(plan_json='{"total_target": 0}'))
    assert "error" in out
    assert "actions" in out["error"]


def test_executes_once_and_caches(monkeypatch):
    calls = {"n": 0}

    def fake_apply(plan, risk_snapshot, account_size, base_currency, now_iso, cycle,
                   max_total_pct=None, max_single_pct=None, breaker_ledger=None):
        calls["n"] += 1
        return {"orders": [{"symbol": "BTC", "qty": 0.001}], "errors": [], "mode": "paper"}

    _stub_pipeline(monkeypatch, fake_apply)
    _stage()

    plan = {"actions": [{"coin_id": "bitcoin", "symbol": "BTC", "action": "open", "target": 100.0}]}
    out1 = json.loads(ExecutePlanTool()._run(plan_json=json.dumps(plan)))
    assert out1["status"] == "executed"
    assert out1["n_actions"] == 1

    # A repeat call must NOT fire again (real money / double fill guard).
    out2 = json.loads(ExecutePlanTool()._run(plan_json=json.dumps(plan)))
    assert out2["status"] == "already_executed"
    assert calls["n"] == 1

    result = take_execution_result()
    assert result is not None
    assert result["summary"]["orders"][0]["symbol"] == "BTC"
    assert result["n_actions"] == 1
    assert take_execution_result() is None  # consumed once


def test_execution_error_does_not_cache(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("venue down")

    _stub_pipeline(monkeypatch, boom)
    _stage()

    out = json.loads(ExecutePlanTool()._run(plan_json='{"actions": []}'))
    assert "error" in out
    # Nothing cached -> the flow must still place the plan on its own.
    assert take_execution_result() is None


def test_clear_resets_context_and_result():
    _stage()
    clear_execution_context()
    out = json.loads(ExecutePlanTool()._run(plan_json='{"actions": []}'))
    assert "error" in out
