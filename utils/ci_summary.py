"""Write a Markdown summary of JUnit XML results (for the GitHub Actions run page).

    python -m utils.ci_summary reports/junit.xml reports/known-bugs.xml >> "$GITHUB_STEP_SUMMARY"

Only test names and counts are written, never failure messages: messages can
quote student names and phones from the dev server, and this repository is public.
"""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def _cases(path: Path) -> list[tuple[str, str]]:
    """[(test name, 'passed' | 'failed' | 'skipped')]"""
    found = []
    for case in ET.parse(path).getroot().iter("testcase"):
        name = f"{case.get('classname', '')}::{case.get('name', '')}".strip(":")
        if case.find("failure") is not None or case.find("error") is not None:
            outcome = "failed"
        elif case.find("skipped") is not None:
            outcome = "skipped"
        else:
            outcome = "passed"
        found.append((name, outcome))
    return found


def summarise(path: Path) -> str:
    known_bugs = "known" in path.stem
    cases = _cases(path)
    count = {k: sum(1 for _, o in cases if o == k) for k in ("passed", "failed", "skipped")}
    title = "Known v3 bugs (test_bug_*)" if known_bugs else "Tests"
    lines = [f"### {title}", "", "| Passed | Failed | Skipped |", "| --- | --- | --- |",
             f"| {count['passed']} | {count['failed']} | {count['skipped']} |", ""]
    if known_bugs:
        fixed = [n for n, o in cases if o == "passed"]
        lines.append("Each failing test here is a v3 bug that is still open; this does not fail the build.")
        if fixed:
            lines += ["", "**Now passing — the bug may be fixed, retest it by hand:**", ""]
            lines += [f"- `{n}`" for n in fixed]
    else:
        failed = [n for n, o in cases if o == "failed"]
        if failed:
            lines += ["**Failed:**", ""] + [f"- `{n}`" for n in failed[:100]]
            if len(failed) > 100:
                lines.append(f"- … and {len(failed) - 100} more")
    return "\n".join(lines) + "\n"


def main(paths: list[str]) -> None:
    for p in map(Path, paths):
        print(summarise(p) if p.exists() else f"### {p.name}\n\nNo results (the step did not run).\n")


if __name__ == "__main__":
    main(sys.argv[1:])
