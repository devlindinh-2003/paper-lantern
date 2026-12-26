"""Download the help center articles and save each one as a clean Markdown file.

Run it with:  python scraper.py
Try a few:    python scraper.py --limit 5
"""

import argparse
import re
from html import escape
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
# A sales sentence that ends many articles. It would only distract the assistant.
AD_SENTENCE = re.compile(r"OptiSigns is (?:the|a) leader in \[digital signage software\]\([^)]*\)\.[ \t]*")
HEADING = re.compile(r"h[1-6]")
# Two characters that never appear in an article. See mark_jump_targets.
MARKER_START, MARKER_END = "\ue000", "\ue001"
MARKER = re.compile(f"{MARKER_START}([0-9a-f]+){MARKER_END}")
# The tags an image can sit in. See html_to_markdown.
INLINE_IMAGE_PARENTS = [
    "h1", "h2", "h3", "h4", "h5", "h6", "td", "th",
    "a", "p", "li", "div", "figure", "strong", "em", "u",
]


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


def replace_videos_with_links(soup):
    """Markdown can't embed a video, so turn each one into a normal link."""
    for video in soup(["iframe", "video"]):
        source = video.find("source")
        address = video.get("src") or (source.get("src") if source else None)
        if not address:
            video.decompose()
            continue
        if address.startswith("//"):
            address = "https:" + address
        link = soup.new_tag("a", href=address)
        link.string = video.get("title") or "Embedded video"
        paragraph = soup.new_tag("p")
        paragraph.append(link)
        video.replace_with(paragraph)


def mark_jump_targets(soup):
    """Keep the places that "jump to section" links such as "#Setup" point to.

    The converter drops these invisible targets, so leave a marker for each one.
    html_to_markdown swaps the markers for real targets at the end.
    """
    names = {unquote(link["href"][1:]) for link in soup.select('a[href^="#"]')} - {""}
    for name in sorted(names):
        target = soup.find(id=name) or soup.find("a", attrs={"name": name})
        if target is None:  # the link is broken on the website too
            continue
        marker = f"{MARKER_START}{name.encode().hex()}{MARKER_END}"
        heading = target if HEADING.fullmatch(target.name) else target.find_parent(HEADING)
        if heading:  # keep the heading's own text clean
            paragraph = soup.new_tag("p")
            paragraph.string = marker
            heading.insert_before(paragraph)
        else:
            target.insert_before(marker)


def tidy_bold_and_italics(soup):
    """Join neighbouring bold or italic pieces, which would print as "**a****b**"."""
    # <span> only carries colours and fonts, and it hides which pieces are neighbours.
    for span in soup("span"):
        span.unwrap()
    for names in (["strong", "b"], ["em", "i"]):
        for tag in soup(names):
            if tag.find_parent(names):  # bold inside bold
                tag.unwrap()
        for tag in soup(names):
            if tag.parent is None:  # already joined to an earlier piece
                continue
            while getattr(tag.next_sibling, "name", None) in names:
                neighbour = tag.next_sibling
                tag.extend(list(neighbour.contents))
                neighbour.decompose()


def turn_callout_boxes_into_quotes(soup):
    """Note and tip boxes are one-column tables. A quote block reads much better."""
    for table in soup("table"):
        rows = table.find_all("tr")
        cells = [row.find_all(["td", "th"], recursive=False) for row in rows]
        if not rows or table.find("th") or any(len(row_cells) != 1 for row_cells in cells):
            continue  # a real table with columns, so leave it alone
        quote = soup.new_tag("blockquote")
        for row_cells in cells:
            row_cells[0].name = "div"
            quote.append(row_cells[0].extract())
        (table.find_parent("figure") or table).replace_with(quote)


def clean_html(html):
    """Remove what readers don't see, and tidy what would convert badly."""
    # Make non-breaking spaces normal first. The converter would drop one at the end
    # of bold text and print "**Note:**The", where the bold no longer works.
    html = (html or "").replace("&nbsp;", " ").replace("\u00a0", " ")
    soup = BeautifulSoup(html, "html.parser")

    for tag in soup(["script", "style", "nav", "noscript", "button", "form"]):
        tag.decompose()

    mark_jump_targets(soup)

    # Inside code, a <br> is a plain new line.
    for line_break in soup.select("pre br"):
        line_break.replace_with("\n")

    replace_videos_with_links(soup)
    tidy_bold_and_italics(soup)
    turn_callout_boxes_into_quotes(soup)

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
                language = class_name.removeprefix("language-")
                return "" if language == "auto" else language
    return ""


def jump_target(marker):
    """Turn a marker into the HTML target that Markdown uses for "#Setup" links."""
    name = bytes.fromhex(marker[1]).decode()
    return f'<a id="{escape(name)}"></a>'


def html_to_markdown(html):
    """Convert an article body from HTML to Markdown. Links are kept as written."""
    markdown = markdownify(
        clean_html(html),
        heading_style="ATX",  # "## Title" instead of an underlined title
        bullets="-",
        escape_underscores=False,
        code_language_callback=code_language,
        # Without this, images inside headings and table cells are reduced to text.
        keep_inline_images_in=INLINE_IMAGE_PARENTS,
    )
    markdown = markdown.replace("\u200b", "")  # invisible zero-width spaces
    markdown = AD_SENTENCE.sub("", markdown)
    markdown = MARKER.sub(jump_target, markdown)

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
