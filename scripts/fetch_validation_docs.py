#!/usr/bin/env python3
"""Fetch and normalize official Aliyun docs for validation batches."""

import argparse
import csv
import re
from pathlib import Path

import requests
from bs4 import BeautifulSoup


DEFAULT_MANIFEST = Path("validation/first_batch_import_manifest.csv")
DEFAULT_OUTPUT_DIR = Path("validation/raw_docs")
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36"
)


def slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "-", value)
    value = re.sub(r"-+", "-", value).strip("-")
    return value or "doc"


def read_manifest(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def fetch_html(url: str) -> str:
    response = requests.get(url, timeout=60, headers={"User-Agent": USER_AGENT})
    response.raise_for_status()
    response.encoding = response.apparent_encoding or response.encoding
    return response.text


def extract_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")

    for selector in [
        "script",
        "style",
        "noscript",
        "header",
        "footer",
        "nav",
        ".toc-container",
        ".right-side",
        ".nav-wrapper",
        ".breadcrumb",
        ".helpful-area",
    ]:
        for node in soup.select(selector):
            node.decompose()

    candidates = []
    for selector in [
        "main",
        "article",
        ".markdown-body",
        ".article",
        ".doc-content",
        ".content-wrapper",
        ".content",
        ".topic-content",
        "body",
    ]:
        for node in soup.select(selector):
            text = node.get_text("\n", strip=True)
            if len(text) > 600:
                candidates.append(text)
        if candidates:
            break

    if not candidates:
        candidates.append(soup.get_text("\n", strip=True))

    text = max(candidates, key=len)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def save_doc(output_dir: Path, row: dict, text: str) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    name = f"{row['batch_order']}-{row['doc_id']}-{slugify(row['title'])}.md"
    target = output_dir / name
    content = "\n".join(
        [
            f"# {row['title']}",
            "",
            f"- doc_id: {row['doc_id']}",
            f"- domain: {row['domain']}",
            f"- url: {row['url']}",
            "",
            "## 正文",
            "",
            text,
            "",
        ]
    )
    target.write_text(content, encoding="utf-8")
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch validation docs from Aliyun official docs.")
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    manifest = Path(args.manifest)
    output_dir = Path(args.output_dir)
    rows = read_manifest(manifest)
    if args.limit > 0:
        rows = rows[: args.limit]

    for row in rows:
        target_name = f"{row['batch_order']}-{row['doc_id']}-{slugify(row['title'])}.md"
        target = output_dir / target_name
        if target.exists() and not args.overwrite:
            print(f"skip {row['doc_id']} -> {target}")
            continue

        print(f"fetch {row['doc_id']} {row['url']}")
        html = fetch_html(row["url"])
        text = extract_text(html)
        saved = save_doc(output_dir, row, text)
        print(f"saved {saved}")


if __name__ == "__main__":
    main()
