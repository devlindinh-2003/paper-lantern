"""Ask the assistant a question. It answers from the uploaded articles.

Run it with:  python assistant.py "How do I add a YouTube video?"
"""

import sys

from google.genai import types

from gemini import connect, find_store

MODEL = "gemini-3.8-flash"  # has a free tier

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
    response = client.models.generate_content(
        model=MODEL,
        contents=question,
        config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT, tools=[search]),
    )
    return response.text, source_files(response)


def source_files(response):
    """List the files behind the answer, as reported by Gemini rather than by the model's text."""
    grounding = response.candidates[0].grounding_metadata
    chunks = (grounding.grounding_chunks if grounding else None) or []
    names = [chunk.retrieved_context.title for chunk in chunks if chunk.retrieved_context]
    return list(dict.fromkeys(names))  # removes repeats and keeps the order


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit('Usage: python assistant.py "How do I add a YouTube video?"')
    answer, files = ask(sys.argv[1])
    print(answer)
    print("\nFiles found by search:")
    for name in files:
        print(f"- {name}")
