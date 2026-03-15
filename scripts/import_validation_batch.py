#!/usr/bin/env python3
"""Batch import fetched validation docs into the memory agent API."""

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Optional

import requests


DEFAULT_MANIFEST = Path("validation/first_batch_import_manifest.csv")
DEFAULT_DOCS_DIR = Path("validation/raw_docs")
DEFAULT_RESULTS = Path("validation/import_results.csv")
DEFAULT_AGENT_URL = "http://127.0.0.1:8890"


def read_manifest(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "-", value)
    value = re.sub(r"-+", "-", value).strip("-")
    return value or "doc"


def build_doc_path(row: dict, docs_dir: Path) -> Path:
    return docs_dir / f"{row['batch_order']}-{row['doc_id']}-{slugify(row['title'])}.md"


def post_ingest(agent_url: str, row: dict, file_path: Path) -> dict:
    payload = {
        "file_path": str(file_path.resolve()),
        "source": f"{row['doc_id']} {row['title']}",
    }
    response = requests.post(
        f"{agent_url}/ingest",
        json=payload,
        timeout=180,
    )
    response.raise_for_status()
    return response.json()


def lookup_memory_by_source(agent_url: str, file_path: Path) -> Optional[dict]:
    response = requests.get(f"{agent_url}/memories", timeout=60)
    response.raise_for_status()
    memories = response.json()
    source_name = file_path.name
    for memory in memories:
        if memory.get("source") == source_name:
            return memory
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Import validation batch into memory agent.")
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--docs-dir", default=str(DEFAULT_DOCS_DIR))
    parser.add_argument("--agent-url", default=DEFAULT_AGENT_URL)
    parser.add_argument("--results", default=str(DEFAULT_RESULTS))
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    manifest = Path(args.manifest)
    docs_dir = Path(args.docs_dir)
    rows = read_manifest(manifest)
    if args.limit > 0:
        rows = rows[: args.limit]

    results = []
    for row in rows:
        path = build_doc_path(row, docs_dir)
        if not path.exists():
            raise FileNotFoundError(f"missing fetched doc: {path}")
        result = post_ingest(args.agent_url, row, path)
        memory = result.get("memory") or {}
        if result.get("status") == "duplicate" and not memory:
            memory = lookup_memory_by_source(args.agent_url, path) or {}
        results.append(
            {
                "doc_id": row["doc_id"],
                "title": row["title"],
                "path": str(path),
                "status": result.get("status", ""),
                "memory_id": memory.get("id", ""),
                "summary": memory.get("summary", ""),
                "raw_result": json.dumps(result, ensure_ascii=False),
            }
        )
        print(f"imported {row['doc_id']} -> {result.get('status')} memory={memory.get('id')}")

    results_path = Path(args.results)
    results_path.parent.mkdir(parents=True, exist_ok=True)
    with results_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=["doc_id", "title", "path", "status", "memory_id", "summary", "raw_result"],
        )
        writer.writeheader()
        writer.writerows(results)
    print(f"saved results -> {results_path}")


if __name__ == "__main__":
    main()
