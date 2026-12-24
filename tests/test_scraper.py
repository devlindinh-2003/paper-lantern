"""Tests for the scraper. They use made-up articles, so no internet is needed."""

import scraper

ARTICLE = {
    "title": "Add a Video",
    "html_url": "https://support.example.com/hc/en-us/articles/123-Add-a-Video%3F",
    "body": "<p>Hello</p>",
}


def test_headings_keep_their_level_and_lose_bold():
    markdown = scraper.html_to_markdown("<h2><strong>Setup</strong></h2><h3>Step</h3><h2>&nbsp;</h2>")
    assert markdown == "## Setup\n\n### Step"


def test_relative_links_stay_relative():
    markdown = scraper.html_to_markdown('<p><a href="/hc/en-us/articles/9">More</a></p>')
    assert markdown == "[More](/hc/en-us/articles/9)"


def test_code_block_keeps_language_and_spacing():
    html = '<pre><code class="language-python">def a():\n    x_y = 1\n\n\n    return x_y</code></pre>'
    assert scraper.html_to_markdown(html) == (
        "```python\ndef a():\n    x_y = 1\n\n\n    return x_y\n```"
    )


def test_scripts_and_menus_are_removed():
    html = "<nav>Menu</nav><script>track()</script><style>p{}</style><p>Text</p>"
    assert scraper.html_to_markdown(html) == "Text"


def test_embedded_video_becomes_a_link():
    markdown = scraper.html_to_markdown('<iframe src="//www.youtube.com/embed/abc"></iframe>')
    assert markdown == "[Embedded video](https://www.youtube.com/embed/abc)"


def test_nested_lists_tables_and_images():
    html = (
        "<ol><li>One<ul><li>Inner</li></ul></li><li>Two</li></ol>"
        "<table><tr><th>A</th></tr><tr><td><img src='/i.png' alt='Pic'></td></tr></table>"
    )
    markdown = scraper.html_to_markdown(html)
    assert "1. One\n   - Inner\n2. Two" in markdown
    assert "| A |\n| --- |\n| ![Pic](/i.png) |" in markdown


def test_empty_body_is_allowed():
    assert scraper.html_to_markdown(None) == ""


def test_saved_file_has_title_url_and_body(tmp_path):
    path = scraper.save_article(ARTICLE, tmp_path)
    assert path.name == "123-add-a-video.md"
    assert path.read_text(encoding="utf-8") == (
        f"# Add a Video\n\nArticle URL: {ARTICLE['html_url']}\n\nHello\n"
    )


class FakeSession:
    """Stands in for the real website and serves two pages of articles."""

    pages = {
        "first": {"articles": [1, 2], "meta": {"has_more": True}, "links": {"next": "second"}},
        "second": {"articles": [3], "meta": {"has_more": False}, "links": {"next": None}},
    }

    def mount(self, *args):
        pass

    def get(self, url, timeout):
        self.page = self.pages.get(url, self.pages["first"])
        return self

    def raise_for_status(self):
        pass

    def json(self):
        return self.page


def test_fetch_follows_pages_and_respects_limit(monkeypatch):
    monkeypatch.setattr(scraper.requests, "Session", FakeSession)
    assert scraper.fetch_articles() == [1, 2, 3]
    assert scraper.fetch_articles(limit=1) == [1]
