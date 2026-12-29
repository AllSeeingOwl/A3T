#!/usr/bin/env python3
"""Generate a report-only audit of the complete A3T question bank."""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT))
sys.path.insert(0, str(REPOSITORY_ROOT / "scripts"))

from src.csv_parser import load_questions_from_csv
from validate_questions_pr import (
    analyze_difficulty_balance,
    check_changed_decks,
    find_duplicates,
    load_config,
    validate_question,
)


def markdown_cell(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def build_report() -> Dict[str, Any]:
    questions = load_questions_from_csv(str(REPOSITORY_ROOT / "data" / "questions.csv"))
    config = load_config(str(REPOSITORY_ROOT / "config" / "validation_rules.yaml"))

    question_failures: List[Dict[str, Any]] = []
    question_warnings: List[Dict[str, Any]] = []
    for row_number, question in enumerate(questions, start=2):
        result = validate_question(question, config)
        if result["violations"]:
            question_failures.append({
                "row": row_number,
                "question": question.get("Question", ""),
                "findings": result["violations"],
            })
        if result["warnings"]:
            question_warnings.append({
                "row": row_number,
                "question": question.get("Question", ""),
                "findings": result["warnings"],
            })

    threshold = config.get("duplicate_detection", {}).get(
        "fuzzy_match_threshold", 0.85
    ) * 100
    duplicates = find_duplicates(questions, questions, threshold)
    deck_warnings = check_changed_decks(questions, questions)
    difficulty = analyze_difficulty_balance(
        questions, targets=config.get("difficulty_target")
    )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "question_count": len(questions),
        "question_failures": question_failures,
        "question_warnings": question_warnings,
        "duplicates": duplicates,
        "deck_warnings": deck_warnings,
        "difficulty_analysis": difficulty,
    }


def render_markdown(report: Dict[str, Any]) -> str:
    lines = [
        "# Weekly Question Quality Report",
        "",
        f"Generated: {report['generated_at']}",
        "",
        f"- Questions checked: **{report['question_count']}**",
        f"- Questions with validation failures: **{len(report['question_failures'])}**",
        f"- Questions with validation warnings: **{len(report['question_warnings'])}**",
        f"- Potential duplicate pairs: **{len(report['duplicates'])}**",
        f"- Deck balance warnings: **{len(report['deck_warnings'])}**",
        f"- Difficulty balance: **{report['difficulty_analysis']['status']}**",
        "",
    ]

    sections = [
        ("Validation failures", report["question_failures"], "findings"),
        ("Validation warnings", report["question_warnings"], "findings"),
        ("Potential duplicates", report["duplicates"], None),
    ]
    for title, entries, findings_key in sections:
        lines.extend([f"## {title}", ""])
        if not entries:
            lines.extend(["None found.", ""])
            continue
        for entry in entries[:20]:
            if findings_key:
                details = "; ".join(entry[findings_key])
                lines.append(
                    f"- CSV row {entry['row']}: "
                    f"{markdown_cell(entry['question'])} - {markdown_cell(details)}"
                )
            else:
                lines.append(
                    f"- {markdown_cell(entry['new_question'])} vs. "
                    f"{markdown_cell(entry['existing_match'])} "
                    f"(similarity {entry['similarity']:.0%})"
                )
        if len(entries) > 20:
            lines.append(f"- ...and {len(entries) - 20} more; see the JSON artifact.")
        lines.append("")

    lines.extend(["## Deck balance", ""])
    if report["deck_warnings"]:
        lines.extend(f"- {markdown_cell(warning)}" for warning in report["deck_warnings"])
    else:
        lines.append("No warnings.")
    lines.append("")

    lines.extend(["## Difficulty distribution", ""])
    for tier, percentage in report["difficulty_analysis"]["current"].items():
        target = report["difficulty_analysis"]["target"][tier]
        lines.append(f"- {tier}: {percentage:.0%} (target {target:.0%})")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()

    report = build_report()
    markdown = render_markdown(report)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "question-quality-report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    markdown_path = args.output_dir / "question-quality-report.md"
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as summary:
            summary.write(markdown)
    else:
        print(markdown)


if __name__ == "__main__":
    main()
