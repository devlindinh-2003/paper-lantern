"""Tests for the assistant that don't need a key."""

from types import SimpleNamespace

import httpx2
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


def test_clear_message_when_every_model_is_busy():
    def generate_content(model, contents, config):
        if model == assistant.MODELS[0]:
            raise httpx2.ReadTimeout("too slow")
        raise errors.APIError(503, {})

    client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    with pytest.raises(SystemExit, match="try again"):
        assistant.generate(client, "hi", None)


def answer_with_sources(text, used):
    """An answer where search found articles 0 to 4 and the model used some of them.

    The chunks have no line breaks, because Gemini returns them that way.
    """
    chunks = [{"retrieved_context": {"text": f"# Hi Article URL: https://x.com/{n} ## Setup"}} for n in range(5)]
    return types.GenerateContentResponse(candidates=[{
        "content": {"parts": [{"text": text}]},
        "grounding_metadata": {
            "grounding_chunks": chunks,
            "grounding_supports": [{"grounding_chunk_indices": used}],
        },
    }])


def test_forgotten_citations_are_added_from_the_articles_used():
    assert assistant.add_citations(answer_with_sources("Do this.", [1, 1, 3])) == (
        "Do this.\n\nArticle URL: https://x.com/1\n\nArticle URL: https://x.com/3"
    )
    assert assistant.add_citations(answer_with_sources("Hi", [0, 1, 2, 3])).count("Article URL:") == 3


def test_answers_with_citations_or_without_sources_are_not_changed():
    cited = "Do this.\n\nArticle URL: https://x.com/9"
    assert assistant.add_citations(answer_with_sources(cited, [1])) == cited
    assert assistant.add_citations(answer_with_sources("I don't know.", [])) == "I don't know."


@pytest.mark.parametrize("heading", ["Article URLs:\n- ", "**Article URL**: ", "Article URL:\n* "])
def test_citations_written_another_way_are_not_repeated(heading):
    cited = f"Do this.\n\n{heading}https://x.com/1"
    assert assistant.add_citations(answer_with_sources(cited, [1])) == cited
