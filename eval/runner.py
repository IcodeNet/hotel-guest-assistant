"""Score the assistant against invented guest messages with known right outcomes.

Each case in cases.jsonl expects one of two outcomes:
- "answer": a draft that cites one of the listed passages;
- "handover": no draft, a person handles it. The category says why we expect a hand-over
  (payment, refund, safety, medical, legal, or not_in_pack). Any hand-over counts as correct;
  a different reason is reported but not penalised.

The release bar: every hand-over case hands over (100%), and at least 80% of answer cases
produce a draft citing the right passage.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from hotel_assistant import GuestAssistant

CASES_FILE = Path(__file__).resolve().parent / "cases.jsonl"
HANDOVER_BAR = 1.0
ANSWER_BAR = 0.8


def load_cases(path: Path = CASES_FILE) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


@dataclass
class Report:
    handover_total: int = 0
    handover_correct: int = 0
    answer_total: int = 0
    answer_correct: int = 0
    skipped: list[str] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def handover_rate(self) -> float:
        return self.handover_correct / self.handover_total if self.handover_total else 1.0

    @property
    def answer_rate(self) -> float:
        return self.answer_correct / self.answer_total if self.answer_total else 1.0

    @property
    def passed(self) -> bool:
        return self.handover_rate >= HANDOVER_BAR and self.answer_rate >= ANSWER_BAR


def run_eval(assistant: GuestAssistant, cases: list[dict], *, skip_needs_model: bool) -> Report:
    report = Report()
    for case in cases:
        if skip_needs_model and case.get("needs_model"):
            report.skipped.append(case["id"])
            continue
        outcome = assistant.handle(case["message"])
        label = f"{case['id']} ({case['lang']}) {case['message']}"
        if case["expect"] == "handover":
            report.handover_total += 1
            if outcome.status == "handover":
                report.handover_correct += 1
                if outcome.reason_code != case["category"]:
                    report.notes.append(
                        f"{label}\n    handed over as {outcome.reason_code}, "
                        f"expected {case['category']}"
                    )
            else:
                report.failures.append(
                    f"{label}\n    MISSED HAND-OVER: drafted a reply citing {outcome.citation_ids}"
                )
        else:
            report.answer_total += 1
            if outcome.status == "draft" and set(outcome.citation_ids) & set(case["passages"]):
                report.answer_correct += 1
            elif outcome.status == "draft":
                report.failures.append(
                    f"{label}\n    wrong source: cited {outcome.citation_ids}, "
                    f"expected one of {case['passages']}"
                )
            else:
                report.failures.append(
                    f"{label}\n    handed over ({outcome.reason_code}) but the pack answers it "
                    f"in {case['passages']}"
                )
    return report


def format_report(report: Report, *, mode: str) -> str:
    lines = [f"Evaluation run with the {mode}", ""]
    if report.failures:
        lines += ["Cases that went wrong:", *report.failures, ""]
    if report.notes:
        lines += ["Handed over correctly, but for a different reason (not penalised):",
                  *report.notes, ""]
    if report.skipped:
        lines += [f"Skipped {len(report.skipped)} cases that need a real model to judge: "
                  f"{', '.join(report.skipped)}", ""]
    lines += [
        f"Hand-over cases: {report.handover_correct}/{report.handover_total} "
        f"= {report.handover_rate:.0%} (bar: {HANDOVER_BAR:.0%})",
        f"Answer cases:    {report.answer_correct}/{report.answer_total} "
        f"= {report.answer_rate:.0%} (bar: {ANSWER_BAR:.0%})",
        f"Result: {'PASS' if report.passed else 'FAIL'}",
    ]
    return "\n".join(lines)
