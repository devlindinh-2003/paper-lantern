"""Upload the Markdown articles to a Gemini File Search store (a vector store).

Run it with:  python upload.py      (after python scraper.py)

Gemini splits each file into chunks, turns every chunk into numbers that capture
its meaning (an "embedding"), and saves them so the assistant can search by meaning.
Files that are already in the store and haven't changed are skipped.
"""

import hashlib
import io
import math
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

from gemini import STORE_NAME, connect, find_store
from scraper import ARTICLES_FOLDER

EMBEDDING_MODEL = "models/gemini-embedding-001"  # made for text
CHUNK_TOKENS = 400  # about 200 words of these articles: roughly one short section
OVERLAP_TOKENS = 40  # repeated between neighbours, so a sentence cut in two isn't lost
WORDS_BETWEEN_URLS = 100  # see repeat_article_url
UPLOADS_AT_ONCE = 4
UPLOAD_TIMEOUT = 300  # seconds to wait for Gemini to finish one file


def repeat_article_url(markdown):
    """Repeat the "Article URL:" line through the text.

    The assistant only sees the chunks that match a question. The address is at the
    top of the file, so without this most chunks would have no address to cite.
    """
    url_line = next(line for line in markdown.splitlines() if line.startswith("Article URL: "))
    result = []
    words = 0
    in_code_block = False
    for paragraph in markdown.split("\n\n"):
        if words >= WORDS_BETWEEN_URLS and not in_code_block:
            result.append(url_line)
            words = 0
        result.append(paragraph)
        words += len(paragraph.split())
        if paragraph.count("```") % 2 == 1:  # a code block starts or ends here
            in_code_block = not in_code_block
    return "\n\n".join(result)


def estimate_chunks(text):
    """Estimate the number of chunks. Gemini does the splitting but doesn't report a count."""
    tokens = len(text) / 4  # Google's rule of thumb: a token is about 4 characters
    new_tokens_per_chunk = CHUNK_TOKENS - OVERLAP_TOKENS
    return max(1, math.ceil((tokens - OVERLAP_TOKENS) / new_tokens_per_chunk))


def fingerprint(text):
    """Return a short code that changes whenever the text changes."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def stored_fingerprint(document):
    """Read back the fingerprint that upload_text saved with a document."""
    if document.state == "STATE_FAILED":
        return None  # never matches, so the file is uploaded again
    for item in document.custom_metadata or []:
        if item.key == "fingerprint":
            return item.string_value
    return None


def upload_text(client, store, filename, text):
    """Upload one file and wait until Gemini has embedded it."""
    operation = client.file_search_stores.upload_to_file_search_store(
        file_search_store_name=store.name,
        file=io.BytesIO(text.encode("utf-8")),
        config={
            "display_name": filename,
            "mime_type": "text/markdown",
            # Kept in the store itself, so no local record of past uploads is needed.
            "custom_metadata": [{"key": "fingerprint", "string_value": fingerprint(text)}],
            "chunking_config": {
                "white_space_config": {
                    "max_tokens_per_chunk": CHUNK_TOKENS,
                    "max_overlap_tokens": OVERLAP_TOKENS,
                }
            },
        },
    )
    deadline = time.monotonic() + UPLOAD_TIMEOUT
    while not operation.done:
        if time.monotonic() > deadline:
            raise TimeoutError("Gemini took too long to embed the file")
        time.sleep(2)
        operation = client.operations.get(operation)
    if operation.error:
        raise RuntimeError(operation.error)


def sync_file(client, store, path, stored):
    """Bring one file up to date. Return what happened and about how many chunks the file has.

    `stored` is the list of documents in the store that have this file's name.
    """
    text = repeat_article_url(path.read_text(encoding="utf-8"))
    current = [doc for doc in stored if stored_fingerprint(doc) == fingerprint(text)]
    outdated = [doc for doc in stored if doc not in current]
    try:
        if not current:
            upload_text(client, store, path.name, text)
        # The old version goes last, so the article is never missing from the store.
        for document in outdated:
            client.file_search_stores.documents.delete(name=document.name, config={"force": True})
    except Exception as error:  # one bad file shouldn't stop the others
        print(f"FAILED {path.name}: {error}")
        return "failed", 0

    if current:
        return "skipped", estimate_chunks(text)
    return ("updated" if stored else "added"), estimate_chunks(text)


def upload(paths):
    """Upload new and changed files. Return the counts of added, updated, skipped and failed."""
    client = connect()
    store = find_store(client) or client.file_search_stores.create(
        config={"display_name": STORE_NAME, "embedding_model": EMBEDDING_MODEL}
    )
    stored = defaultdict(list)
    for document in client.file_search_stores.documents.list(parent=store.name):
        stored[document.display_name].append(document)

    # Upload a few files at a time, because each one mostly waits for Gemini.
    with ThreadPoolExecutor(UPLOADS_AT_ONCE) as pool:
        results = list(pool.map(lambda path: sync_file(client, store, path, stored[path.name]), paths))

    counts = Counter(outcome for outcome, _ in results)
    embedded = sum(chunks for outcome, chunks in results if outcome in ("added", "updated"))
    total = sum(chunks for _, chunks in results)
    print(f"Store: {store.name}")
    print(f"Files embedded: {counts['added'] + counts['updated']}, chunks embedded: about {embedded} (estimate)")
    print(f"Up to date in the store: {len(results) - counts['failed']} articles, about {total} chunks (estimate)")
    print(", ".join(f"{name}: {counts[name]}" for name in ["added", "updated", "skipped", "failed"]))
    return counts


if __name__ == "__main__":
    files = sorted(ARTICLES_FOLDER.glob("*.md"))
    if not files:
        raise SystemExit("No articles found. Run python scraper.py first.")
    if upload(files)["failed"]:
        raise SystemExit("Some files failed. Run this again to retry only those.")
