#!/usr/bin/env python3
"""Auto-score imported validation docs using heuristics."""

import argparse
import csv
import json
import re
from pathlib import Path


APP_DIR = Path(__file__).resolve().parent.parent
MANIFEST_PATH = APP_DIR / "validation" / "first_batch_import_manifest.csv"
CIDATE_PATH = APP_DIR / "validation" / "aliyun_candidate_docs.csv"
CUSTOM_CASES_PATH = APP_DIR / "validation" / "custom_cases.csv"
RESULTS_PATH = APP_DIR / "validation" / "import_results.csv"
SCORING_PATH = APP_DIR / "validation" / "scoring_sheet.csv"


def read_csv_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def write_csv_rows(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def normalize(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[\s（）()\-_/、,.;:：；]+", "", text)
    return text


def is_meaningful_token(token: str) -> bool:
    banned_substrings = [
        "能够",
        "抽出",
        "识别",
        "区分",
        "给出",
        "清晰关系",
        "这类",
        "并",
        "等",
        "关系",
        "文档中",
        "一篇",
    ]
    if len(token) < 2:
        return False
    return not any(item in token for item in banned_substrings)


def score_from_ratio(ratio: float) -> int:
    if ratio >= 0.9:
        return 5
    if ratio >= 0.7:
        return 4
    if ratio >= 0.45:
        return 3
    if ratio >= 0.2:
        return 2
    return 1


def main() -> None:
    parser = argparse.ArgumentParser(description="Auto score imported validation docs.")
    parser.add_argument("--manifest", default=str(MANIFEST_PATH))
    parser.add_argument("--candidates", default=str(CIDATE_PATH))
    parser.add_argument("--custom-cases", default=str(CUSTOM_CASES_PATH))
    parser.add_argument("--results", default=str(RESULTS_PATH))
    parser.add_argument("--output", default=str(SCORING_PATH))
    args = parser.parse_args()

    manifest_rows = read_csv_rows(Path(args.manifest))
    candidate_rows = read_csv_rows(Path(args.candidates))
    custom_case_rows = read_csv_rows(Path(args.custom_cases))
    result_rows = read_csv_rows(Path(args.results))
    manifest_index = {row["doc_id"]: row for row in (manifest_rows + custom_case_rows)}
    candidate_index = {row["doc_id"]: row for row in (candidate_rows + custom_case_rows)}

    output_rows = []
    for row in result_rows:
        doc_id = row["doc_id"]
        manifest = manifest_index.get(doc_id)
        candidate = candidate_index.get(doc_id, {})
        if manifest is None:
            continue

        raw_result = json.loads(row.get("raw_result") or "{}")
        memory = raw_result.get("memory") or {}
        summary = memory.get("summary", "") or row.get("summary", "")
        entities = memory.get("entities") or []
        topics = memory.get("topics") or []
        source_text = " ".join(
            [
                summary,
                memory.get("raw_text", ""),
                " ".join(entities),
                " ".join(topics),
            ]
        )
        normalized_source = normalize(source_text)

        expected_entity_tokens = []
        success_tokens = []
        raw_expected_entities = candidate.get("expected_entities", "")
        raw_expected_relations = candidate.get("expected_relations", "")

        for token in re.split(r"[;；]+", raw_expected_entities):
            token = token.strip("“”\"'。,.，；;（）() ")
            if is_meaningful_token(token):
                expected_entity_tokens.append(token)

        for token in re.split(r"[、，,；; ]+", manifest.get("success_criteria", "")):
            token = token.strip("“”\"'。,.，；;（）() ")
            if is_meaningful_token(token):
                success_tokens.append(token)
        if not expected_entity_tokens:
            for token in success_tokens:
                if any(ch.isalpha() or "\u4e00" <= ch <= "\u9fff" for ch in token):
                    expected_entity_tokens.append(token)

        entity_hits = [token for token in expected_entity_tokens if normalize(token) in normalized_source]
        entity_ratio = len(entity_hits) / len(expected_entity_tokens) if expected_entity_tokens else 0.5
        entity_score = score_from_ratio(entity_ratio)

        expected_relation_tokens = []
        for token in re.split(r"[;；|]+", raw_expected_relations):
            token = token.strip("“”\"'。,.，；;（）() ")
            if is_meaningful_token(token):
                expected_relation_tokens.append(token)
        relation_keywords = ["属于", "部署于", "位于", "通过", "管理", "集成", "支持", "连接", "绑定", "提供", "包含", "实现", "授予", "访问"]
        relation_hits = [token for token in expected_relation_tokens if normalize(token) in normalized_source]
        if expected_relation_tokens:
            relation_ratio = len(relation_hits) / len(expected_relation_tokens)
        else:
            relation_hits = [keyword for keyword in relation_keywords if keyword in source_text]
            relation_ratio = min(len(relation_hits) / 4, 1.0)
        relation_score = score_from_ratio(relation_ratio)

        readability_penalty = 0
        if len(summary) < 40:
            readability_penalty += 1
        if "本文" not in summary and len(summary) < 80:
            readability_penalty += 1
        readability_score = max(1, min(5, 4 - readability_penalty))

        helpfulness_score = max(1, min(5, round((entity_score + relation_score + readability_score) / 3)))
        keep_candidate = "yes" if helpfulness_score >= 3 else "no"

        missing_entities = [token for token in expected_entity_tokens[:8] if token not in entity_hits]
        notes = [
            f"自动评分：术语命中 {len(entity_hits)}/{len(expected_entity_tokens) or 0}",
            f"检测到关系关键词：{', '.join(relation_hits[:6]) or '无'}",
        ]
        if missing_entities:
            notes.append(f"可能遗漏术语：{', '.join(missing_entities[:6])}")

        output_rows.append(
            {
                "doc_id": doc_id,
                "title": row["title"],
                "entity_extraction_score_1_to_5": str(entity_score),
                "relation_signal_score_1_to_5": str(relation_score),
                "readability_score_1_to_5": str(readability_score),
                "helpfulness_for_term_bank_1_to_5": str(helpfulness_score),
                "major_errors": "；".join(missing_entities[:6]),
                "keep_as_candidate_yes_no": keep_candidate,
                "reviewer_notes": " | ".join(notes),
            }
        )

    write_csv_rows(
        Path(args.output),
        output_rows,
        [
            "doc_id",
            "title",
            "entity_extraction_score_1_to_5",
            "relation_signal_score_1_to_5",
            "readability_score_1_to_5",
            "helpfulness_for_term_bank_1_to_5",
            "major_errors",
            "keep_as_candidate_yes_no",
            "reviewer_notes",
        ],
    )
    print(f"auto scored {len(output_rows)} docs -> {args.output}")


if __name__ == "__main__":
    main()
