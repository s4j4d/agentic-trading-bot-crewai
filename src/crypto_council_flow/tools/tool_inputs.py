"""Shared base class for agent-facing tool input schemas.

LLM tool calls occasionally widen a numeric argument past its documented
maximum (e.g. ``max_market_cap_rank=2000`` to "get more candidates") or pad a
count. Pydantic then rejects the whole call, the agent burns an iteration, and
the cycle can end without producing a plan — an avoidable hard failure, since
the model's intent was always "as many as allowed".

Inclusive bounds (``ge``/``le``) are therefore *clamped* instead of enforced:
the tool still runs, at the widest legal value. Strict bounds (``gt``/``lt``)
and type errors remain validation errors — inventing a value there would
change results in a way the caller never asked for (``gt=0`` has no nearest
legal value to snap to).
"""

from __future__ import annotations

from typing import Any

from annotated_types import Ge, Le
from pydantic import BaseModel, model_validator


def _is_int_field(annotation: Any) -> bool:
    return isinstance(annotation, type) and issubclass(annotation, int)


class ClampedInput(BaseModel):
    """``BaseModel`` whose ``ge``/``le`` bounds clamp instead of rejecting.

    Bounds are read from the field metadata Pydantic builds from
    ``Field(ge=..., le=...)``, so subclasses need no extra declarations.
    """

    @model_validator(mode="before")
    @classmethod
    def _clamp_inclusive_bounds(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data

        clamped = dict(data)
        for name, field in cls.model_fields.items():
            if name not in clamped:
                continue

            raw = clamped[name]
            # bool is an int subclass; leave flags (and non-numbers) to
            # Pydantic so a genuinely wrong type still fails loudly.
            if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
                continue

            low = high = None
            for meta in field.metadata:
                if isinstance(meta, Ge):
                    low = meta.ge
                elif isinstance(meta, Le):
                    high = meta.le
            if low is None and high is None:
                continue

            try:
                number = float(raw)
            except (TypeError, ValueError):
                continue  # not numeric — let Pydantic report the type error

            if (low is not None and number < low) or (
                high is not None and number > high
            ):
                number = low if low is not None and number < low else number
                number = high if high is not None and number > high else number
                clamped[name] = int(number) if _is_int_field(field.annotation) else number

        return clamped
