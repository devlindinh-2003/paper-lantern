"""The daily job: download the articles again and upload only what changed.

Run it with:  python main.py

It runs once and stops. The exit code is 0 if everything worked and 1 if not,
which is how GitHub Actions knows whether to mark the day's run as failed.
"""

from datetime import datetime, timezone

from scraper import scrape
from upload import upload


def main():
    print(f"Started: {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC")
    paths = scrape()
    print(f"Articles scraped: {len(paths)}")
    if not paths:
        raise SystemExit("The help center returned no articles, so something is wrong.")

    if upload(paths)["failed"]:
        raise SystemExit("Some files failed. The next run will try them again.")


if __name__ == "__main__":
    main()
