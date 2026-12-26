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


def test_line_breaks_in_code_add_no_trailing_spaces():
    assert scraper.html_to_markdown("<pre>a = 1<br/>b = 2</pre>") == "```\na = 1\nb = 2\n```"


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


def test_uploaded_video_becomes_a_link():
    markdown = scraper.html_to_markdown('<video src="/v/1" title="Demo"></video>')
    assert markdown == "[Demo](/v/1)"


def test_neighbouring_bold_pieces_are_joined():
    html = "<p><strong>Folder </strong><strong><span>Security</span></strong> page</p>"
    assert scraper.html_to_markdown(html) == "**Folder Security** page"


def test_callout_box_becomes_a_quote():
    html = (
        "<figure><table><tbody><tr><td><p><strong>NOTE</strong></p></td></tr>"
        "<tr><td><p>Save first.</p></td></tr></tbody></table></figure>"
    )
    markdown = scraper.html_to_markdown(html)
    assert markdown.startswith("> **NOTE**")
    assert "> Save first." in markdown
    assert "|" not in markdown


def test_sales_sentence_is_removed():
    html = (
        '<p>OptiSigns is the leader in <a href="https://example.com/">digital signage software</a>.'
        " Questions? Email us.</p>"
    )
    assert scraper.html_to_markdown(html) == "Questions? Email us."


def test_image_wrapped_inside_a_table_cell_is_kept():
    html = "<table><tr><th>A</th></tr><tr><td><figure><img src='/i.png'></figure></td></tr></table>"
    assert "![](/i.png)" in scraper.html_to_markdown(html)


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


def test_jump_links_keep_their_targets():
    html = (
        '<p><a href="#Set%20up">Setup</a> <a href="#Limits">Limits</a> <a href="#Gone">Gone</a></p>'
        '<p><a name="Set up"></a></p><h2>Setup</h2><h2 id="Limits"><strong>Limits</strong></h2>'
        '<h2 id="unused">Other</h2>'
    )
    assert scraper.html_to_markdown(html) == (
        "[Setup](#Set%20up) [Limits](#Limits) [Gone](#Gone)\n\n"
        '<a id="Set up"></a>\n\n## Setup\n\n<a id="Limits"></a>\n\n## Limits\n\n## Other'
    )


def test_space_at_the_end_of_bold_text_is_kept():
    assert scraper.html_to_markdown("<p><strong>Note:&nbsp;</strong>The app</p>") == "**Note:** The app"
    assert scraper.html_to_markdown("<p><strong>Note:\u00a0</strong>The app</p>") == "**Note:** The app"
