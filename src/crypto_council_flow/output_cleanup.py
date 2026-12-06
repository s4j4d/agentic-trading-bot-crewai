"""Deterministic cleanup of raw agent output.

Local reasoning models (the Qwen3 family especially) often emit their
scratchpad *inside* the final answer as a reasoning block delimited by an
opening tag named ``think`` and a matching closing tag, so the raw text
that CrewAI hands back looks like::

    Final Answer:
    <reasoning block: "Okay, let's see. The user provided a list ...">
    {"opportunities": [...]}

Everything downstream of a crew kick-off (JSON extraction, the report
file, the verdict excerpt, the console panel) consumes that text, so the
reasoning must be removed before it is used.  All functions here are pure
string processing — no LLM calls, no I/O.
"""

from __future__ import annotations

import re

# Models use several spellings for the same block ("think", "thinking",
# "reasoning"), sometimes with attributes such as predicted_output="...".
# Matching is case-insensitive and the closing tag may carry spaces.
_THINK_BLOCK = re.compile(
    r"<(think|thinking|reasoning)\b[^>]*>.*?</\1\s*>",
    re.DOTALL | re.IGNORECASE,
)

_OPEN_THINK = re.compile(
    r"<(think|thinking|reasoning)\b[^>]*>",
    re.IGNORECASE,
)

# Leftover closer with no opener, e.g. "</think >" after a partial strip.
_CLOSE_THINK = re.compile(r"</(think|thinking|reasoning)\s*>", re.IGNORECASE)

# Where a JSON payload can start: an object, an array, or a code fence.
_PAYLOAD_START = re.compile(r"[\[{]|```")


def strip_think(text: str) -> str:
    """Remove model reasoning blocks from ``text``.

    Three shapes are handled:

    1. A closed reasoning block — deleted entirely, along with the
       surrounding blank line noise (the result is stripped).
    2. An **unterminated** opener (the model was cut off mid-reasoning):
       everything from the opener up to the first JSON payload or code
       fence after it is dropped, so a JSON answer that follows the
       scratchpad survives.
    3. A stray closing tag with no opener — removed on its own.

    Non-string input and empty strings are returned unchanged so the
    function is safe to apply at any boundary.
    """
    if not text or not isinstance(text, str):
        return text

    cleaned = _THINK_BLOCK.sub("", text)

    match = _OPEN_THINK.search(cleaned)
    if match:
        payload = _PAYLOAD_START.search(cleaned, match.end())
        cleaned = cleaned[: match.start()] + (
            cleaned[payload.start():] if payload else ""
        )

    return _CLOSE_THINK.sub("", cleaned).strip()
