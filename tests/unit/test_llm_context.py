"""LLM boundary: reasoning strip + real context window + Ollama preflight."""

from crypto_council_flow.crews.council import council_crew
from crypto_council_flow.main import _ollama_context_warning


def open_tag() -> str:
    return "<" + "think" + ">"


def close_tag() -> str:
    return "<" + "/" + "think" + ">"


def test_llm_window_comes_from_env(monkeypatch):
    monkeypatch.setenv("COUNCIL_CONTEXT_WINDOW", "12345")
    llm = council_crew._council_llm()
    assert llm.get_context_window_size() == 12345


def test_llm_call_strips_reasoning_before_crewai_sees_it(monkeypatch):
    # CrewAI prints the final answer and stores it as result.raw itself, so
    # the strip has to happen at the LLM boundary, not only at consumers.
    from crewai.llms.providers.openai.completion import OpenAICompletion

    def fake_call(self, *args, **kwargs):
        return open_tag() + "\nplanning\n" + close_tag() + '\n{"ok": true}'

    monkeypatch.setattr(OpenAICompletion, "call", fake_call)
    llm = council_crew._council_llm()
    assert llm.call([]) == '{"ok": true}'


def test_warning_when_server_context_is_smaller_than_planned():
    warning = _ollama_context_warning(
        [{"name": "qwen3:14b", "context_length": 4096}], 32768
    )
    assert warning is not None
    assert "4096" in warning
    assert "OLLAMA_CONTEXT_LENGTH=32768" in warning


def test_no_warning_when_server_context_is_enough():
    assert _ollama_context_warning(
        [{"name": "qwen3:14b", "context_length": 32768}], 32768
    ) is None


def test_no_warning_when_server_reports_no_context():
    assert _ollama_context_warning([{"name": "qwen3:14b"}], 32768) is None
