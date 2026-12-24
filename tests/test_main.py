"""Tests for the daily job. Scraping and uploading are replaced, so nothing goes online."""

from collections import Counter

import pytest

import main


def run_job(monkeypatch, paths, counts):
    monkeypatch.setattr(main, "scrape", lambda: paths)
    monkeypatch.setattr(main, "upload", lambda uploaded: Counter(counts))
    main.main()


def test_job_finishes_when_everything_worked(monkeypatch, capsys):
    run_job(monkeypatch, ["a.md", "b.md"], {"added": 1, "skipped": 1})
    assert "Articles scraped: 2" in capsys.readouterr().out


def test_job_fails_when_a_file_failed(monkeypatch):
    with pytest.raises(SystemExit, match="Some files failed"):
        run_job(monkeypatch, ["a.md", "b.md"], {"added": 1, "failed": 1})


def test_job_fails_when_there_are_no_articles(monkeypatch):
    with pytest.raises(SystemExit, match="no articles"):
        run_job(monkeypatch, [], {})
