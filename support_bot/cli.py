"""CLI: answer a single question or run materials/questions.txt."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from support_bot.answerer import SupportAnswerer
from support_bot.types import Reply

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MATERIALS = ROOT / "materials"


def parse_questions_file(path: Path) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "|" not in line:
            continue
        customer_id, question = line.split("|", 1)
        pairs.append((customer_id.strip(), question.strip()))
    return pairs


def format_reply(customer_id: str, question: str, reply: Reply) -> str:
    header = f"[{reply.outcome.value.upper()}] {customer_id} | {question}"
    meta = []
    if reply.escalate_reason:
        meta.append(f"reason={reply.escalate_reason}")
    if reply.knowledge_ids:
        meta.append(f"knowledge={','.join(reply.knowledge_ids)}")
    if reply.used_safe_fields:
        meta.append(f"safe_fields={','.join(reply.used_safe_fields)}")
    meta_line = f"  ({'; '.join(meta)})" if meta else ""
    return f"{header}{meta_line}\n{reply.message}\n"


def reply_to_dict(customer_id: str, question: str, reply: Reply) -> dict:
    return {
        "customer_id": customer_id,
        "question": question,
        "outcome": reply.outcome.value,
        "intent": reply.intent.value,
        "message": reply.message,
        "knowledge_ids": list(reply.knowledge_ids),
        "used_safe_fields": list(reply.used_safe_fields),
        "escalate_reason": reply.escalate_reason,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PayWallet grounded support answerer")
    parser.add_argument(
        "--materials",
        type=Path,
        default=DEFAULT_MATERIALS,
        help="Path to materials/ directory",
    )
    parser.add_argument("--customer", help="Customer id for a single question")
    parser.add_argument("--question", help="Question text for a single ask")
    parser.add_argument(
        "--questions-file",
        type=Path,
        help="Run a batch file (default: materials/questions.txt when no --question)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON instead of text",
    )
    args = parser.parse_args(argv)

    answerer = SupportAnswerer.from_materials(args.materials)

    if args.customer and args.question:
        jobs = [(args.customer, args.question)]
    else:
        questions_path = args.questions_file or (args.materials / "questions.txt")
        jobs = parse_questions_file(questions_path)

    results: list[tuple[str, str, Reply]] = [
        (cid, q, answerer.answer(cid, q)) for cid, q in jobs
    ]

    if args.json:
        json.dump(
            [reply_to_dict(cid, q, reply) for cid, q, reply in results],
            sys.stdout,
            indent=2,
            ensure_ascii=False,
        )
        sys.stdout.write("\n")
    else:
        for cid, q, reply in results:
            sys.stdout.write(format_reply(cid, q, reply))
            sys.stdout.write("-" * 60 + "\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
