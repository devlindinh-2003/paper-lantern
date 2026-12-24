"""Tests for the assistant that don't need a key."""

from types import SimpleNamespace

import pytest
from google.genai import errors, types

import assistant


def test_system_prompt_matches_the_brief():
    assert assistant.SYSTEM_PROMPT.splitlines() == [
        "You are OptiBot, the customer-support bot for OptiSigns.com.",
        "• Tone: helpful, factual, concise.",
        "• Only answer using the uploaded docs.",
        "• Max 5 bullet points; else link to the doc.",
        '• Cite up to 3 "Article URL:" lines per reply.',
    ]


def make_response(titles):
    chunks = [{"retrieved_context": {"title": title}} for title in titles]
    return types.GenerateContentResponse(
        candidates=[{"grounding_metadata": {"grounding_chunks": chunks}}]
    )


def test_source_files_are_listed_once():
    assert assistant.source_files(make_response(["a.md", "b.md", "a.md"])) == ["a.md", "b.md"]


def test_no_sources_is_allowed():
    assert assistant.source_files(types.GenerateContentResponse(candidates=[{}])) == []


def fake_client(error_code):
    """A Gemini where the first model always fails with the given error."""

    def generate_content(model, contents, config):
        if model == assistant.MODELS[0]:
            raise errors.APIError(error_code, {})
        return model

    return SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))


def test_busy_model_falls_back_to_the_next_one():
    assert assistant.generate(fake_client(503), "hi", None) == assistant.MODELS[1]


def test_other_errors_are_not_hidden():
    with pytest.raises(errors.APIError):
        assistant.generate(fake_client(400), "hi", None)
