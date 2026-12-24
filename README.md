# Paper Lantern

Saves help center articles as clean Markdown, uploads them to a Gemini File Search store (vector store), and answers support questions from them.

## Setup

Needs Python 3.10+ and a free [Gemini API key](https://aistudio.google.com/apikey).

```bash
python3 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.sample .env        # put your key in .env (git ignores it)
```

## Run locally

```bash
python scraper.py          # save every article to articles/ (--limit 5 for a quick try)
python upload.py           # upload new and changed articles
python assistant.py "How do I add a YouTube video?"
python main.py             # scrape and upload in one go (the daily job)
pip install -r requirements-dev.txt && python -m pytest   # tests
```

## How it works

- **Scraping:** the Zendesk API returns only article bodies, so menus are never downloaded. Headings, links and code blocks are kept, videos become links, and a repeated sales sentence is removed.
- **Chunking:** up to 400 tokens per chunk (about one short section) with 40 overlapping, so a cut sentence isn't lost. The `Article URL:` line is repeated about every 100 words so most chunks can be cited.
- **Counts:** files and chunks are logged. Gemini doesn't report chunks, so that number is estimated (about 4 characters per token).
- **Only changes are uploaded:** each file's SHA-256 hash is saved in the store, so no local state is needed.
- **Busy models:** if Gemini 3.8 Flash is busy or over its limit, another Flash model answers. `assistant.py` adds the `Article URL:` lines if a model forgets them.

## Daily job

GitHub Actions runs the Docker container every day at 02:17 UTC ([daily.yml](.github/workflows/daily.yml)) and logs added, updated and skipped counts: **[daily job logs](https://github.com/devlindinh-2003/paper-lantern/actions/workflows/daily.yml)**. To run it yourself (exits with 0):

```bash
docker build -t main.py . && docker run -e API_KEY=your-key main.py
```

## Sample answer

AI Studio's chat page (Playground) has no File Search option, so this is a small app made in AI Studio's Build mode from [this prompt](ai_studio_prompt.md), using the same store and system prompt.

<img src="docs/assistant.png" width="360" alt="OptiBot answering 'How do I add a YouTube video?' in five bullets with an Article URL line">
