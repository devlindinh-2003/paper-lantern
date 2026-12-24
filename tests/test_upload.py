"""Tests for the upload. A fake Gemini stands in for the real one, so no key is needed."""

from types import SimpleNamespace

import pytest

import upload

ARTICLE = "# Title\n\nArticle URL: https://example.com/1\n\nHello\n"


class FakeGemini:
    """Remembers documents in a list, like a File Search store would."""

    def __init__(self):
        self.saved = []
        self.stores = []
        self.fail = False
        self.file_search_stores = SimpleNamespace(
            list=lambda: self.stores,
            create=self.create,
            upload_to_file_search_store=self.upload,
            documents=SimpleNamespace(list=lambda parent: list(self.saved), delete=self.delete),
        )

    def create(self, config):
        self.stores.append(SimpleNamespace(name="fileSearchStores/1", display_name=config["display_name"]))
        return self.stores[0]

    def upload(self, file_search_store_name, file, config):
        if self.fail:
            raise RuntimeError("Gemini is down")
        metadata = [SimpleNamespace(**item) for item in config["custom_metadata"]]
        self.saved.append(SimpleNamespace(
            name=f"documents/{len(self.saved)}-{file.read()[-9:]}",
            display_name=config["display_name"],
            state="STATE_ACTIVE",
            custom_metadata=metadata,
        ))
        return SimpleNamespace(done=True, error=None)

    def delete(self, name, config):
        self.saved = [document for document in self.saved if document.name != name]


@pytest.fixture
def gemini(monkeypatch):
    fake = FakeGemini()
    monkeypatch.setattr(upload, "connect", lambda: fake)
    return fake


@pytest.fixture
def article(tmp_path):
    path = tmp_path / "1-title.md"
    path.write_text(ARTICLE, encoding="utf-8")
    return path


def test_new_file_is_added_then_skipped(gemini, article, capsys):
    assert upload.upload([article]) == {"added": 1}
    assert "Files embedded: 1, chunks embedded: about 1 (estimate)" in capsys.readouterr().out
    assert upload.upload([article]) == {"skipped": 1}
    log = capsys.readouterr().out
    assert "Files embedded: 0, chunks embedded: about 0 (estimate)" in log
    assert "Up to date in the store: 1 articles, about 1 chunks (estimate)" in log
    assert len(gemini.saved) == 1
    assert len(gemini.stores) == 1


def test_changed_file_replaces_the_old_version(gemini, article):
    upload.upload([article])
    old = gemini.saved[0]
    article.write_text(ARTICLE + "More\n", encoding="utf-8")
    assert upload.upload([article]) == {"updated": 1}
    assert len(gemini.saved) == 1
    assert gemini.saved[0] is not old


def test_document_that_gemini_failed_to_embed_is_uploaded_again(gemini, article):
    upload.upload([article])
    gemini.saved[0].state = "STATE_FAILED"
    assert upload.upload([article]) == {"updated": 1}
    assert [document.state for document in gemini.saved] == ["STATE_ACTIVE"]


def test_failed_upload_is_counted_and_keeps_the_old_version(gemini, article):
    upload.upload([article])
    article.write_text(ARTICLE + "More\n", encoding="utf-8")
    gemini.fail = True
    assert upload.upload([article]) == {"failed": 1}
    assert len(gemini.saved) == 1


def test_article_url_is_repeated_in_long_articles():
    paragraph = "word " * 60
    markdown = ARTICLE + "\n" + "\n\n".join([paragraph] * 6)
    assert upload.repeat_article_url(markdown).count("Article URL: https://example.com/1") == 3
    assert upload.repeat_article_url(ARTICLE) == ARTICLE


def test_article_url_is_not_put_inside_a_code_block():
    code = "```\n" + "word " * 150 + "\n\nend of code\n```"
    text = upload.repeat_article_url(f"{ARTICLE}\n{code}\n\nAfter")
    assert code in text
    assert text.endswith("```\n\nArticle URL: https://example.com/1\n\nAfter")


def test_chunk_estimate_grows_with_length():
    assert upload.estimate_chunks("short") == 1
    assert upload.estimate_chunks("a" * 4 * 760) == 2  # 400 tokens, then 360 new ones
