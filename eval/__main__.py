"""python -m eval          runs the evaluation set against the real local model (Ollama)
python -m eval --fake   runs it offline with the fake model and embeddings, as CI does"""

from __future__ import annotations

import argparse
import os
import sys

from hotel_assistant import build_assistant

from .runner import format_report, load_cases, run_eval


def main() -> int:
    parser = argparse.ArgumentParser(description="Score the assistant on the evaluation set.")
    parser.add_argument("--fake", action="store_true",
                        help="use the offline fake model and embeddings (no Ollama needed)")
    args = parser.parse_args()

    if args.fake:
        mode = "fake model and keyword embeddings (checks the plumbing, not the model)"
    else:
        model = os.getenv("HOTEL_CHAT_MODEL", "llama3.2")
        embed = os.getenv("HOTEL_EMBED_MODEL", "nomic-embed-text")
        mode = f"local model {model} and embeddings {embed}"
    assistant = build_assistant(fake=args.fake)
    report = run_eval(assistant, load_cases(), skip_needs_model=args.fake)
    print(format_report(report, mode=mode))
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
