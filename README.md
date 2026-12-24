# Paper Lantern

Downloads help center articles and saves them as clean Markdown, uploads them to a Gemini File Search store (Google's vector store), and answers support questions from them.

## What the scraper does

It reads the Zendesk Help Center API, which returns only each article's body, so site menus are never downloaded. Headings, links (exactly as written) and code blocks are kept. Videos become links, note boxes become quotes, and a repeated sales sentence is removed. Each file starts with its `Article URL:` so the assistant can cite it.

## How the upload works

- **Chunking:** Gemini splits each article into chunks of up to 400 tokens (roughly one short section), with 40 tokens repeated between neighbours so a sentence cut in two isn't lost. The `Article URL:` line is repeated about every 100 words, so most chunks carry the address the assistant has to cite.
- **Counts:** the script logs how many files and chunks were embedded. Gemini doesn't report its chunk count, so that number is an estimate from the text length (about 4 characters per token).
- **Only changes are uploaded:** a fingerprint (SHA-256 hash) of each article is saved in the store next to it. The next run compares fingerprints, so it needs no files from the last run.
- **Answering:** the assistant asks Gemini 3.8 Flash. If that model is busy or over its limit, it asks an older or lighter Flash model.

## Setup

You need Python 3.10 or newer.

```bash
python3 -m venv .venv            # a private folder for this project's packages
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.sample .env             # then put your free Gemini key in .env
```

Get a free key at [aistudio.google.com/apikey](https://aistudio.google.com/apikey). `.env` is ignored by git, so the key stays private.

## Run locally

```bash
python scraper.py                # saves every article to articles/
python scraper.py --limit 5      # or saves only the first 5
python upload.py                 # uploads new and changed articles
python assistant.py "How do I add a YouTube video?"
```

## Daily job

`main.py` scrapes everything again and uploads only the changes. With Docker, it runs once and exits with 0:

```bash
docker build -t main.py .
docker run -e API_KEY=your-key main.py
```

GitHub Actions runs that same container every day at 02:17 UTC ([daily.yml](.github/workflows/daily.yml)), with the key kept in the repo's secrets. Each run logs how many articles were added, updated and skipped: **[see the daily job logs](https://github.com/devlindinh-2003/paper-lantern/actions/workflows/daily.yml)**.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```
