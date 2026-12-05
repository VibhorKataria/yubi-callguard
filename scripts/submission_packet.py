"""Generate an exact-SHA submission outside tracked source, avoiding self-reference."""
import subprocess
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    status = subprocess.check_output(["git", "status", "--porcelain"], cwd=root, text=True)
    if status.strip():
        raise SystemExit("Commit all source changes before generating the frozen packet.")
    report = (root/"SUBMISSION.md").read_text(encoding="utf-8").replace("{{FROZEN_COMMIT_SHA}}", sha)
    report = report.replace("The exact frozen SHA is inserted into the generated submission packet after committing; a tracked file cannot contain its own resulting Git commit hash.\n", "")
    out = root/"runtime"/"submission"
    out.mkdir(parents=True, exist_ok=True)
    (out/"SUBMISSION.md").write_text(report, encoding="utf-8")
    message = f"""Candidate: Vibhor Kataria
Institution: Vellore Institute of Technology
Roll Number: 23BCE0962
Problem: 4 - AI Voice Agent Safety & Invariant Verification
Repository: https://github.com/VibhorKataria/yubi-callguard
Frozen Target Commit SHA: {sha}
Commit: https://github.com/VibhorKataria/yubi-callguard/commit/{sha}
"""
    (out/"coordinator-message.txt").write_text(message, encoding="utf-8")
    print(message)
    print(f"Exact-SHA report: {out/'SUBMISSION.md'}")


if __name__ == "__main__":
    main()
