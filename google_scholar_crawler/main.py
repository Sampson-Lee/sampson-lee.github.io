import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

from scholarly import scholarly


def fetch_author(scholar_id):
    if not scholar_id:
        raise ValueError("GOOGLE_SCHOLAR_ID is missing")

    logging.basicConfig(level=logging.INFO)
    scholarly.set_logger(True)
    scholarly.set_timeout(15)
    scholarly.set_retries(2)
    # Fill the profile in one request instead of fetching the basics twice.
    author = scholarly.fill(
        {
            "container_type": "Author",
            "source": "AUTHOR_PROFILE_PAGE",
            "scholar_id": scholar_id,
            "filled": [],
        },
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
    author = fetch_author(os.environ.get("GOOGLE_SCHOLAR_ID", "").strip())
    badge = {"schemaVersion": 1, "label": "citations", "message": str(author["citedby"])}
    results = Path("results")
    results.mkdir(exist_ok=True)
    for filename, data in [("gs_data.json", author), ("gs_data_shieldsio.json", badge)]:
        with (results / filename).open("w", encoding="utf-8") as output:
            json.dump(data, output, ensure_ascii=False)
    print(f"Fetched {author['citedby']} citations across {len(author['publications'])} papers")


if __name__ == "__main__":
    main()
