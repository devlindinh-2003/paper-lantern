# Paper Lantern

Downloads help center articles and saves them as clean Markdown, ready for an AI assistant to search.

## What the scraper does

It reads the Zendesk Help Center API, which returns only each article's body, so site menus are never downloaded. Headings, links (exactly as written) and code blocks are kept. Videos become links, note boxes become quotes, and a repeated sales sentence is removed. Each file starts with its `Article URL:` so the assistant can cite it.

## Setup

You need Python 3.10 or newer.

```bash
python3 -m venv .venv            # a private folder for this project's packages
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Run locally

```bash
python scraper.py                # saves every article to articles/
python scraper.py --limit 5      # saves only the first 5
```

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```
