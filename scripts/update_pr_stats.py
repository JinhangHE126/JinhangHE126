#!/usr/bin/env python3
"""Refresh the PR stats block in the profile READMEs.

- Authored PRs: `gh search prs author:<user>`
- Reviewed count: GraphQL `totalPullRequestReviewContributions`

Only the region between the PR-STATS markers is rewritten.
Requires the `gh` CLI, authenticated via GH_TOKEN (CI) or `gh auth login` (local).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

USER = os.environ.get("GH_USER", "JinhangHE126")
ROOT = Path(__file__).resolve().parent.parent
START = "<!-- PR-STATS:START -->"
END = "<!-- PR-STATS:END -->"

LABELS = {
    "README.md": {
        "summary": "**Pull requests** · Authored: {authored} · Reviewed: {reviewed}",
        "cols": ("Status", "PR", "Title"),
    },
    "README.zh-CN.md": {
        "summary": "**Pull requests** · 提交：{authored} · 评审：{reviewed}",
        "cols": ("状态", "PR", "标题"),
    },
}

STATE_ORDER = {"merged": 0, "open": 1, "closed": 2}


def gh(*args: str) -> str:
    result = subprocess.run(["gh", *args], check=True, capture_output=True, text=True)
    return result.stdout


def fetch_reviewed_count() -> int:
    query = (
        "query($login: String!) { user(login: $login) { "
        "contributionsCollection { totalPullRequestReviewContributions } } }"
    )
    data = json.loads(gh("api", "graphql", "-f", f"query={query}", "-f", f"login={USER}"))
    return data["data"]["user"]["contributionsCollection"]["totalPullRequestReviewContributions"]


def fetch_authored_prs() -> list[dict]:
    raw = gh(
        "search", "prs", f"author:{USER}", "--limit", "100",
        "--json", "repository,number,title,state,url",
    )
    prs = json.loads(raw)
    prs.sort(
        key=lambda p: (
            STATE_ORDER.get(p["state"], 3),
            p["repository"]["nameWithOwner"],
            p["number"],
        )
    )
    return prs


def escape_cell(text: str) -> str:
    return text.replace("|", "\\|")


def render_block(filename: str, authored: list[dict], reviewed: int) -> str:
    labels = LABELS[filename]
    status_h, pr_h, title_h = labels["cols"]
    lines = [
        START,
        labels["summary"].format(authored=len(authored), reviewed=reviewed),
        "",
        f"| {status_h} | {pr_h} | {title_h} |",
        "|---|---|---|",
    ]
    for pr in authored:
        repo = pr["repository"]["nameWithOwner"]
        lines.append(
            f"| {pr['state']} | [{repo}#{pr['number']}]({pr['url']}) | {escape_cell(pr['title'])} |"
        )
    lines.append(END)
    return "\n".join(lines)


def update_file(path: Path, block: str) -> bool:
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
    if not pattern.search(text):
        raise SystemExit(f"PR-STATS markers not found in {path.name}")
    new_text = pattern.sub(lambda _: block, text, count=1)  # lambda: keep backslashes literal
    if new_text == text:
        return False
    path.write_text(new_text, encoding="utf-8")
    return True


def main() -> None:
    authored = fetch_authored_prs()
    reviewed = fetch_reviewed_count()
    changed = []
    for name in LABELS:
        if update_file(ROOT / name, render_block(name, authored, reviewed)):
            changed.append(name)
    print(f"Authored={len(authored)} Reviewed={reviewed} Updated={', '.join(changed) or 'none'}")


if __name__ == "__main__":
    main()
