"""Tests for ``ClampedInput`` — inclusive-bound clamping on agent tool inputs.

Regression: the market-scout agent called ``volatility_screener`` with
``max_market_cap_rank=2000``. Pydantic rejected the whole call (``le=1000``),
the framework reported "arguments validation failed", and the agent burned an
iteration without producing a plan. The model's intent was "as many as
allowed", so inclusive bounds (``ge``/``le``) now clamp to the widest legal
value instead of rejecting the call.

Strict bounds (``gt``/``lt``) and type errors must still fail loudly —
snapping ``gt=0`` to some "nearest legal value" would silently change results
the caller never asked for.
"""

from __future__ import annotations

import pytest
from pydantic import Field, ValidationError

from crypto_council_flow.tools.tool_inputs import ClampedInput


class _Probe(ClampedInput):
    count: int = Field(default=20, ge=1, le=50)
    rank: int = Field(default=500, ge=1, le=1000)
    ratio: float = Field(default=0.95, ge=0.9, le=0.99)
    strict_positive: float = Field(default=1.0, gt=0)


# ---------------------------------------------------------------------------
# Clamping semantics
# ---------------------------------------------------------------------------

def test_value_above_maximum_clamps_to_maximum():
    assert _Probe(rank=2000).rank == 1000


def test_value_below_minimum_clamps_to_minimum():
    assert _Probe(count=0).count == 1


def test_float_field_clamps_and_stays_float():
    value = _Probe(ratio=1.5).ratio
    assert value == 0.99
    assert isinstance(value, float)


def test_in_range_value_is_untouched():
    probe = _Probe(count=25, rank=250, ratio=0.93)
    assert (probe.count, probe.rank, probe.ratio) == (25, 250, 0.93)


def test_numeric_string_is_coerced_then_clamped():
    assert _Probe(count="999").count == 50  # pyright: ignore[reportArgumentType]


def test_model_validate_path_also_clamps():
    """CrewAI validates tool arguments through ``model_validate``."""
    assert _Probe.model_validate({"rank": 5000}).rank == 1000


def test_defaults_are_not_touched():
    probe = _Probe()
    assert (probe.count, probe.rank, probe.ratio) == (20, 500, 0.95)


# ---------------------------------------------------------------------------
# Genuine errors must still fail loudly
# ---------------------------------------------------------------------------

def test_strict_lower_bound_still_rejects():
    with pytest.raises(ValidationError) as exc:
        _Probe(strict_positive=0)
    assert exc.value.errors()[0]["type"] == "greater_than"


def test_non_numeric_value_still_rejects():
    with pytest.raises(ValidationError) as exc:
        _Probe(count="many")  # pyright: ignore[reportArgumentType]
    assert exc.value.errors()[0]["type"] == "int_parsing"


# ---------------------------------------------------------------------------
# The tools that actually hit this (regression)
# ---------------------------------------------------------------------------

def test_volatility_screener_accepts_out_of_range_rank():
    """The exact call that failed in the flow: max_market_cap_rank=2000."""
    from crypto_council_flow.tools.scout_tools import VolatilityScreenerInput

    assert VolatilityScreenerInput(max_market_cap_rank=2000).max_market_cap_rank == 1000


@pytest.mark.parametrize(
    "factory, kwargs, field, expected",
    [
        ("crypto_council_flow.tools.scout_tools:MomentumScreenerInput",
         {"top_n": 999, "max_market_cap_rank": 2000}, "top_n", 50),
        ("crypto_council_flow.tools.scout_tools:TrendingCoinsInput",
         {"top_n": 100}, "top_n", 15),
        ("crypto_council_flow.tools.sentiment_tools:FearGreedInput",
         {"limit": 90}, "limit", 30),
        ("crypto_council_flow.tools.risk_tools:VaRInput",
         {"coin_id": "bitcoin", "position_size": 100.0, "days": 1000}, "days", 365),
        ("crypto_council_flow.tools.exchange_abstract:ExchangeOHLCInput",
         {"symbol": "BTCUSDT", "days": 1000}, "days", 365),
        ("crypto_council_flow.tools.technical_indicators:ATRInput",
         {"coin_id": "bitcoin", "period": 300}, "period", 50),
    ],
)
def test_agent_facing_inputs_clamp_instead_of_rejecting(factory, kwargs, field, expected):
    import importlib

    module_path, model_name = factory.split(":")
    model = getattr(importlib.import_module(module_path), model_name)
    assert issubclass(model, ClampedInput)
    assert getattr(model(**kwargs), field) == expected
