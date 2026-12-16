import argparse
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

from bs4 import BeautifulSoup
from scholarly.author_parser import AuthorParser


def read_page(path):
    with urlopen("https://scholar.google.com" + path, timeout=20) as response:
        html = response.read().decode(response.headers.get_content_charset("utf-8"))
    soup = BeautifulSoup(html.replace("\xa0", " "), "html.parser")
    if not soup.select_one("#gsc_prf_in") or not soup.select_one("#gsc_rsb_st"):
        raise ValueError("Google Scholar did not return a public profile")
    return soup


class ProfilePages:
    """Use scholarly's parser without its interactive browser and retry loop."""

    logger = logging.getLogger(__name__)

    def __init__(self, scholar_id):
        self.profile = read_page("/citations?" + urlencode({"user": scholar_id, "hl": "en"}))

    def _get_soup(self, path):
        # Most profiles here fit on one page. Keep the parser's pagination
        # when Scholar indicates that the public page has more publications.
        if self.profile.select_one("#gsc_bpf_more[disabled]"):
            return self.profile
        return read_page(path)


def fetch_author(scholar_id):
    if not scholar_id:
        raise ValueError("GOOGLE_SCHOLAR_ID is missing")

    parser = AuthorParser(ProfilePages(scholar_id))
    author = parser.fill(
        parser.get_author(scholar_id),
        sections=["basics", "indices", "counts", "publications"],
    )
    if author["scholar_id"] != scholar_id or not author.get("publications"):
        raise ValueError("Unexpected or empty Google Scholar profile")
    if not isinstance(author.get("citedby"), int) or author["citedby"] < 0:
        raise ValueError("Invalid total citation count")

    publications = {}
    for paper in author["publications"]:
        paper_id = paper["author_pub_id"]
        count = paper.get("num_citations")
        if not paper_id.startswith(scholar_id + ":") or paper_id in publications:
            raise ValueError(f"Unexpected or duplicate publication ID: {paper_id}")
        if not isinstance(count, int) or count < 0:
            raise ValueError(f"Invalid citation count for {paper_id}")
        publications[paper_id] = paper
    author["publications"] = publications
    author["updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return author


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--if-needed", action="store_true", help="Skip an existing snapshot from today (UTC)")
    args = cli.parse_args()
    results = Path("results")
    snapshot = results / "gs_data.json"
    scholar_id = os.environ.get("GOOGLE_SCHOLAR_ID", "").strip()
    if args.if_needed and snapshot.is_file():
        previous = json.loads(snapshot.read_text(encoding="utf-8"))
        if not scholar_id:
            scholar_id = previous["scholar_id"]
        updated = datetime.fromisoformat(previous["updated"])
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=timezone.utc)
        today = datetime.now(timezone.utc).date()
        if previous["scholar_id"] == scholar_id and updated.astimezone(timezone.utc).date() == today:
            print("Today's citations are already published. Skipping the Scholar request.")
            return

    author = fetch_author(scholar_id)
    badge = {"schemaVersion": 1, "label": "citations", "message": str(author["citedby"])}
    results.mkdir(exist_ok=True)
    for filename, data in [("gs_data.json", author), ("gs_data_shieldsio.json", badge)]:
        with (results / filename).open("w", encoding="utf-8") as output:
            json.dump(data, output, ensure_ascii=False)
    print(f"Fetched {author['citedby']} citations across {len(author['publications'])} papers")


if __name__ == "__main__":
    main()
