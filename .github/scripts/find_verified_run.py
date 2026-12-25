#!/usr/bin/env python3
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Decide whether a recent full CI run already verified exactly the checked-out files.
JA: チェックアウト中のファイル一式が、直近の全件 CI で検証済みかどうかを判定する。

EN: A git tree hash covers every tracked file including the workflows, so an equal hash means equal checks.
    Any doubt (API failure, unexpected data) results in a full run, never in a skipped one.
JA: Git の tree ハッシュはワークフローを含む全追跡ファイルを対象とするため、一致すれば検査内容も等しい。
    API 障害や想定外のデータなど疑わしい場合は、省略せず必ず全件実行とする。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Any

# EN: Dependencies without exact pins and base images can change over time, so a result is trusted only briefly.
# JA: 版を固定していない依存やベースイメージは時間とともに変わるため、結果を信頼する期間は短く保つ。
MAX_AGE = timedelta(hours=1)
GATE_JOB = "CI gate"


def _parse_time(value: str) -> datetime:
    """
    EN: Parse a GitHub API timestamp.
    JA: GitHub API の日時文字列を解析する。
    """
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def is_recent_full_run(jobs: list[dict[str, Any]], now: datetime) -> bool:
    """
    EN: Accept only runs in which every job really ran and succeeded within MAX_AGE.
        A run that itself reused a result contains skipped jobs, so trust can never be passed along.
    JA: 全ジョブが実際に実行されて成功し、かつ MAX_AGE 以内に開始した実行だけを認める。
        結果を再利用した実行にはスキップされたジョブが含まれるため、信頼が連鎖することはない。
    """
    if GATE_JOB not in {job["name"] for job in jobs}:
        return False
    if any(job["conclusion"] != "success" for job in jobs):
        return False
    return now - min(_parse_time(job["started_at"]) for job in jobs) <= MAX_AGE


def find_verified_run(tree: str, fetch: Callable[[str], dict[str, Any]], now: datetime) -> str | None:
    """
    EN: Return the URL of a push run of ci.yml that fully verified the given tree, or None.
    JA: 指定した tree を全件検証した ci.yml の push 実行の URL を返す。なければ None を返す。
    """
    query = urllib.parse.urlencode({"event": "push", "status": "success", "per_page": 100})
    for run in fetch(f"actions/workflows/ci.yml/runs?{query}")["workflow_runs"]:
        if run["head_commit"]["tree_id"] != tree:
            continue
        listing = fetch(f"actions/runs/{run['id']}/jobs?per_page=100")
        if listing["total_count"] == len(listing["jobs"]) and is_recent_full_run(listing["jobs"], now):
            return run["html_url"]
    return None


def _fetch(path: str) -> dict[str, Any]:
    """
    EN: Read one repository resource from the GitHub REST API.
    JA: GitHub REST API からリポジトリのリソースを 1 件取得する。
    """
    request = urllib.request.Request(
        f"{os.environ['GITHUB_API_URL']}/repos/{os.environ['GITHUB_REPOSITORY']}/{path}",
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {os.environ['GH_TOKEN']}",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def main() -> int:
    """
    EN: Write the decision to GITHUB_OUTPUT as `reuse`.
    JA: 判定結果を `reuse` として GITHUB_OUTPUT へ書き出す。
    """
    sys.stdout.reconfigure(encoding="utf-8")
    url = None
    try:
        tree = subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], text=True, encoding="utf-8").strip()
        url = find_verified_run(tree, _fetch, datetime.now(timezone.utc))
    except (OSError, subprocess.CalledProcessError, KeyError, TypeError, ValueError) as exc:
        print(f"::warning::Could not look up earlier CI runs; running every check ({type(exc).__name__}).")
    print(f"Already verified by {url}" if url else "No recent full run for these files; running every check.")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as handle:
        handle.write(f"reuse={'true' if url else 'false'}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
