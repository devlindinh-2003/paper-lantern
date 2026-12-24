"""Download the help center articles and save each one as a clean Markdown file.

Run it with:  python scraper.py
Try a few:    python scraper.py --limit 5
"""

import argparse
import re
from pathlib import Path
from urllib.parse import unquote

import requests
from bs4 import BeautifulSoup
from markdownify import markdownify
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Zendesk hosts the help center. Its public API returns the article body only,
# so the site's menus, header and footer are never downloaded.
ARTICLES_API = "https://support.optisigns.com/api/v2/help_center/en-us/articles.json"
ARTICLES_FOLDER = Path("articles")
PAGE_SIZE = 100  # the most Zendesk returns in one request


def fetch_articles(limit=None):
    """Return the articles as a list of dictionaries. No limit means all of them."""
    session = requests.Session()
    # If Zendesk is busy (429) or has a brief error (5xx), wait and try again.
    retry = Retry(total=5, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
    session.mount("https://", HTTPAdapter(max_retries=retry))

    articles = []
    url = f"{ARTICLES_API}?page[size]={PAGE_SIZE}"
    while url:
        response = session.get(url, timeout=30)
        response.raise_for_status()  # stop with an error if the request failed
        page = response.json()
        articles.extend(page["articles"])

        if limit and len(articles) >= limit:
            return articles[:limit]
        # Each page holds the address of the next one, until the last page.
        url = page["links"]["next"] if page["meta"]["has_more"] else None
    return articles


def clean_html(html):
    """Remove what readers don't see, and tidy what would convert badly."""
    soup = BeautifulSoup(html or "", "html.parser")

    for tag in soup(["script", "style", "nav", "noscript", "button", "form"]):
        tag.decompose()

    # Markdown has no embedded videos, so turn each one into a normal link.
    for iframe in soup("iframe"):
        address = iframe.get("src", "")
        if not address:
            iframe.decompose()
            continue
        if address.startswith("//"):
            address = "https:" + address
        link = soup.new_tag("a", href=address)
        link.string = iframe.get("title") or "Embedded video"
        paragraph = soup.new_tag("p")
        paragraph.append(link)
        iframe.replace_with(paragraph)

    for heading in soup(["h1", "h2", "h3", "h4", "h5", "h6"]):
        # Headings are already bold, so "## **Title**" becomes "## Title".
        for bold in heading(["strong", "b"]):
            bold.unwrap()
        # Editors often leave empty headings behind as spacing.
        if not heading.get_text(strip=True) and not heading.find("img"):
            heading.decompose()

    return str(soup)


def code_language(pre_tag):
    """Find a code block's language from a class such as "language-html"."""
    tags = [pre_tag, *pre_tag.find_all("code")]
    for tag in tags:
        for class_name in tag.get("class", []):
            if class_name.startswith("language-"):
                return class_name.removeprefix("language-")
    return ""


def html_to_markdown(html):
    """Convert an article body from HTML to Markdown. Links are kept as written."""
    markdown = markdownify(
        clean_html(html),
        heading_style="ATX",  # "## Title" instead of an underlined title
        bullets="-",
        escape_underscores=False,
        code_language_callback=code_language,
        keep_inline_images_in=["h1", "h2", "h3", "h4", "h5", "h6", "td", "th"],
    )
    markdown = markdown.replace("\u00a0", " ")  # non-breaking spaces
    markdown = markdown.replace("\u200b", "")  # invisible zero-width spaces

    # Outside code blocks, drop trailing spaces and repeated blank lines.
    lines = []
    in_code_block = False
    for line in markdown.splitlines():
        if line.lstrip().startswith("```"):
            in_code_block = not in_code_block
        if not in_code_block:
            line = line.rstrip()
            if not line and lines and not lines[-1]:
                continue
        lines.append(line)
    return "\n".join(lines).strip()


def article_to_markdown(article):
    """Build the full file: title, source address, then the body."""
    # The assistant must cite "Article URL:" lines, so every file includes its own.
    return (
        f"# {article['title'].strip()}\n\n"
        f"Article URL: {article['html_url']}\n\n"
        f"{html_to_markdown(article['body'])}\n"
    )


def article_filename(article):
    """Turn ".../articles/123-Add-a-Video" into "123-add-a-video.md"."""
    slug = unquote(article["html_url"].rstrip("/").split("/")[-1]).lower()
    slug = re.sub(r"[^\w-]+", "-", slug).strip("-")
    return f"{slug}.md"


def save_article(article, folder=ARTICLES_FOLDER):
    """Write one article to disk and return the path of the new file."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / article_filename(article)
    path.write_text(article_to_markdown(article), encoding="utf-8")
    return path


def scrape(limit=None, folder=ARTICLES_FOLDER):
    """Fetch and save the articles, and return the paths of the saved files."""
    return [save_article(article, folder) for article in fetch_articles(limit)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Save help center articles as Markdown.")
    parser.add_argument("--limit", type=int, help="only fetch this many articles")
    arguments = parser.parse_args()

    saved = scrape(arguments.limit)
    print(f"Saved {len(saved)} articles to {ARTICLES_FOLDER}/")
