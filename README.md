# Paper Lantern

A small copy of OptiBot, the OptiSigns support bot. It saves the help center articles as Markdown, uploads them to a Gemini File Search store (a vector store), and answers questions using only those articles.

## Setup

You need Python 3.10+ and a free [Gemini API key](https://aistudio.google.com/apikey).

```bash
python3 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.sample .env        # then put your key in .env (git ignores this file)
```

## Run locally

```bash
python scraper.py          # 1. save every article to articles/ (--limit 5 for a quick try)
python upload.py           # 2. upload the new and changed articles
python assistant.py "How do I add a YouTube video?"   # 3. ask a question
python main.py             # steps 1 and 2 in one go (this is the daily job)
pip install -r requirements-dev.txt && python -m pytest   # run the tests
```

## Daily job

GitHub Actions runs the Docker container once a day and logs how many articles were added, updated and skipped.

- **[Daily job logs](https://github.com/devlindinh-2003/paper-lantern/actions/workflows/daily.yml)**, and [a run that uploaded only the 195 changed articles](https://github.com/devlindinh-2003/paper-lantern/actions/runs/51551258409)
- Run it yourself: `docker build -t main.py . && docker run -e API_KEY=your-key main.py`

## How it works

- **Scraping:** the Zendesk API returns only the article, without menus. Headings, links and code blocks are kept.
- **Chunking:** up to 400 tokens each, about one short section. Neighbouring chunks share 40 tokens, so a sentence cut in two isn't lost. The `Article URL:` line is repeated through the text, so most chunks can be cited.
- **Uploading only changes:** each file's SHA-256 hash is saved in the store. If it hasn't changed, the file is skipped.
- **Counts:** the log shows files and chunks. Gemini doesn't report chunks, so that number is an estimate.

## Sample answer

AI Studio's Playground has no File Search option, so I made this chat page in AI Studio's Build mode ([prompt](ai_studio_prompt.md)). It uses the same store and system prompt.

<img src="docs/assistant.png" width="300" alt="OptiBot answering 'How do I add a YouTube video?' in five bullets with an Article URL line">
