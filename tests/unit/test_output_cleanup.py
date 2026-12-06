"""strip_think: deterministic removal of model reasoning blocks.

Tags are built with the helpers below so this file never contains a raw
reasoning tag - those are model output, not markup.
"""

from crypto_council_flow.output_cleanup import strip_think


def open_tag(name: str = "think", attrs: str = "") -> str:
    return f"<{name}{attrs}>"


def close_tag(name: str = "think") -> str:
    return f"</{name}>"


def test_removes_closed_think_block():
    raw = (
        open_tag()
        + "\nLet us see. The user provided a list of coins...\n"
        "But the user query is empty. Hmm.\n"
        + close_tag()
        + '\n{"opportunities": []}'
    )
    assert strip_think(raw) == '{"opportunities": []}'


def test_removes_thinking_and_reasoning_variants():
    assert strip_think(
        open_tag("thinking") + "reasoning" + close_tag("thinking") + "\n{}"
    ) == "{}"
    assert strip_think(
        open_tag("REASONING") + "reasoning" + close_tag("REASONING") + "\n{}"
    ) == "{}"


def test_removes_block_with_attributes():
    raw = open_tag(attrs=' predicted_output="{}"') + "\nreasoning\n" + close_tag() + "\n{}"
    assert strip_think(raw) == "{}"


def test_unterminated_block_keeps_json_payload():
    # Model was cut off mid-reasoning; JSON that follows must survive.
    raw = open_tag() + "\nOkay, let us see. The user provided a list...\n\n{}\n"
    assert strip_think(raw) == "{}"


def test_unterminated_block_with_no_payload_is_dropped():
    raw = open_tag() + "\nreasoning only, no answer\n"
    assert strip_think(raw) == ""


def test_no_tags_is_returned_unchanged():
    assert strip_think('{"opportunities": []}') == '{"opportunities": []}'


def test_stray_closing_tag_is_removed():
    assert strip_think("answer\n" + close_tag("think").replace(">", " >")) == "answer"


def test_empty_and_non_string_input_are_safe():
    assert strip_think("") == ""
    assert strip_think(None) is None  # type: ignore[arg-type]


def test_scout_extractor_survives_think_wrapper():
    from crypto_council_flow.main import _extract_scout_items

    raw = (
        "Final Answer:\n"
        + open_tag()
        + "\nThe user query is empty, but here is the data.\n"
        + close_tag()
        + '\n{"opportunities": [{"rank": 1, "coin_id": "a", "symbol": "A", '
        '"name": "A", "score": 5}]}'
    )
    assert _extract_scout_items(raw) == [
        {"rank": 1, "coin_id": "a", "symbol": "A", "name": "A", "score": 5}
    ]


def test_scout_agent_uses_env_context_window(monkeypatch):
    """CrewAI fake 6963-token window must be overridden, not used."""
    monkeypatch.setenv("COUNCIL_CONTEXT_WINDOW", "32768")
    from crypto_council_flow.crews.council.council_crew import CouncilScoutCrew

    crew = CouncilScoutCrew().crew()
    for agent in crew.agents:
        assert agent.llm.get_context_window_size() == 32768
