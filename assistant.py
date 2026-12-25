"""Ask the assistant a question. It answers from the uploaded articles.

Run it with:  python assistant.py "How do I add a YouTube video?"
"""

import re
import sys

import httpx2
from google.genai import errors, types

from gemini import connect, find_store

# All have a free tier. A busy model is skipped and the next one is asked.
MODELS = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"]
ANSWER_TIMEOUT = 30_000  # milliseconds to wait for one model

MAX_CITATIONS = 3

# Copied word for word from the brief.
SYSTEM_PROMPT = """You are OptiBot, the customer-support bot for OptiSigns.com.
• Tone: helpful, factual, concise.
• Only answer using the uploaded docs.
• Max 5 bullet points; else link to the doc.
• Cite up to 3 "Article URL:" lines per reply."""


def ask(question):
    """Return the assistant's answer and the names of the files it was based on."""
    client = connect()
    store = find_store(client)
    if store is None:
        raise SystemExit("There is no store yet. Run python upload.py first.")

    # File Search finds the chunks closest in meaning and gives them to the model.
    search = types.Tool(file_search=types.FileSearch(file_search_store_names=[store.name]))
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        tools=[search],
        # Don't retry a busy model, because the next one in the list can answer now.
        http_options=types.HttpOptions(
            timeout=ANSWER_TIMEOUT, retry_options=types.HttpRetryOptions(attempts=1)
        ),
    )
    response = generate(client, question, config)
    return add_citations(response), source_files(response)


def generate(client, question, config):
    """Ask each model in turn until one answers."""
    for model in MODELS:
        try:
            return client.models.generate_content(model=model, contents=question, config=config)
        except errors.APIError as error:
            # 429 is "over your limit" and 5xx is "busy". Anything else is a real mistake.
            if error.code != 429 and error.code < 500:
                raise
        except httpx2.TimeoutException:
            pass  # too slow counts as busy
        print(f"{model} is busy or over its limit.", file=sys.stderr)
    raise SystemExit("Gemini can't answer right now. Please try again in a few minutes.")


def add_citations(response):
    """Return the answer, adding "Article URL:" lines if the model left them out.

    Smaller models sometimes forget them. Only the articles that Gemini reports it
    based the answer on are added, so an answer without sources stays as it is.
    """
    answer = response.text or "Gemini returned an empty answer. Please ask again."
    grounding = response.candidates[0].grounding_metadata if response.candidates else None
    # Models also write "Article URLs:" above a list, or put the words in bold.
    if re.search(r"Article URLs?\b", answer) or not grounding:
        return answer
    chunks = grounding.grounding_chunks or []
    urls = []
    for support in grounding.grounding_supports or []:
        for index in support.grounding_chunk_indices or []:
            source = chunks[index].retrieved_context
            # Gemini returns a chunk as one long line, so the address can be anywhere in it.
            match = re.search(r"Article URL: (\S+)", (source and source.text) or "")
            if match and match[1] not in urls:
                urls.append(match[1])
    lines = [f"Article URL: {url}" for url in urls[:MAX_CITATIONS]]
    return "\n\n".join([answer, *lines])


def source_files(response):
    """List the files behind the answer, as reported by Gemini rather than by the model's text."""
    grounding = response.candidates[0].grounding_metadata if response.candidates else None
    chunks = (grounding.grounding_chunks if grounding else None) or []
    names = [chunk.retrieved_context.title for chunk in chunks if chunk.retrieved_context]
    return list(dict.fromkeys(names))  # removes repeats and keeps the order


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].strip():  # a blank question would waste a request
        raise SystemExit('Usage: python assistant.py "How do I add a YouTube video?"')
    answer, files = ask(sys.argv[1])
    print(answer)
    print("\nFiles found by search:")
    for name in files:
        print(f"- {name}")
