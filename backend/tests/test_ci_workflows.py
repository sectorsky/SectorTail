# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Contract tests for the CI and release workflows and the lookup of reusable CI results.
JA: CI・リリースワークフローと、再利用できる CI 結果の検索に関する契約テスト。
"""

from __future__ import annotations

import importlib.util
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"
NOW = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
HEAVY_JOBS = {"backend", "frontend", "e2e", "docker"}

_spec = importlib.util.spec_from_file_location("find_verified_run", ROOT / ".github" / "scripts" / "find_verified_run.py")
assert _spec is not None and _spec.loader is not None
lookup = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lookup)


def _workflow(name: str) -> dict:
    """
    EN: Load one workflow definition.
    JA: ワークフロー定義を 1 件読み込む。
    """
    return yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))


def _job(name: str, conclusion: str = "success", age: timedelta = timedelta(minutes=10)) -> dict:
    """
    EN: Build a job entry as returned by the GitHub API.
    JA: GitHub API が返す形式のジョブ情報を作成する。
    """
    return {"name": name, "conclusion": conclusion, "started_at": (NOW - age).strftime("%Y-%m-%dT%H:%M:%SZ")}


def _fetcher(jobs: list[dict], tree: str = "tree-a", total: int | None = None):
    """
    EN: Return a stand-in for the GitHub API serving a single run.
    JA: 実行 1 件だけを返す GitHub API の代役を返す。
    """

    def fetch(path: str) -> dict:
        if path.startswith("actions/workflows/ci.yml/runs?"):
            return {"workflow_runs": [{"id": 1, "html_url": "run-url", "head_commit": {"tree_id": tree}}]}
        assert path.startswith("actions/runs/1/jobs")
        return {"total_count": len(jobs) if total is None else total, "jobs": jobs}

    return fetch


def test_result_is_reused_only_for_identical_recent_full_runs():
    """
    EN: Verify that only a complete, recent run of the same tree counts as evidence.
    JA: 同じ tree を対象とした、全件かつ直近の実行だけが根拠になることを検証する。
    """
    full = [_job("Backend (windows-latest, Python 3.13)"), _job("CI gate")]
    assert lookup.find_verified_run("tree-a", _fetcher(full), NOW) == "run-url"

    assert lookup.find_verified_run("tree-b", _fetcher(full), NOW) is None
    assert lookup.find_verified_run("tree-a", _fetcher(full, total=3), NOW) is None
    assert lookup.find_verified_run("tree-a", _fetcher([_job("Backend")]), NOW) is None
    assert lookup.find_verified_run("tree-a", _fetcher([_job("Backend", "skipped"), _job("CI gate")]), NOW) is None


@pytest.mark.parametrize(("minutes", "reused"), [(60, True), (61, False)])
def test_result_expires_one_hour_after_the_first_job_started(minutes: int, reused: bool):
    """
    EN: Verify that the age is measured from the earliest job of the run.
    JA: 経過時間が、その実行で最初に開始したジョブから測られることを検証する。
    """
    jobs = [_job("Backend", age=timedelta(minutes=minutes)), _job("CI gate", age=timedelta(minutes=1))]
    assert (lookup.find_verified_run("tree-a", _fetcher(jobs), NOW) is not None) is reused


def test_lookup_failure_falls_back_to_a_full_run(monkeypatch, tmp_path):
    """
    EN: Verify that an unavailable API leads to running every check.
    JA: API を利用できない場合に、全検査の実行へ戻ることを検証する。
    """

    def unavailable(_path: str) -> dict:
        raise OSError("offline")

    output = tmp_path / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setattr(lookup, "_fetch", unavailable)
    monkeypatch.setattr(lookup.subprocess, "check_output", lambda *_a, **_kw: "tree-a\n")
    monkeypatch.setattr(lookup.sys, "stdout", open(tmp_path / "log", "w", encoding="utf-8"))
    try:
        assert lookup.main() == 0
    finally:
        lookup.sys.stdout.close()
    assert output.read_text(encoding="utf-8") == "reuse=false\n"


def test_gate_covers_every_job_and_only_heavy_jobs_can_be_skipped():
    """
    EN: Verify that the required check waits for all jobs, and that audits run every time.
    JA: 必須チェックが全ジョブを待つこと、および監査が毎回実行されることを検証する。
    """
    jobs = _workflow("ci.yml")["jobs"]
    gate = jobs["gate"]
    assert gate["name"] == lookup.GATE_JOB
    assert gate["if"] == "always()"
    assert set(gate["needs"]) == set(jobs) - {"gate"}

    conditional = {name for name, job in jobs.items() if "if" in job and name != "gate"}
    assert conditional == HEAVY_JOBS
    for name in HEAVY_JOBS:
        assert jobs[name]["needs"] == "plan"
        assert jobs[name]["if"] == "needs.plan.outputs.reuse != 'true'"


def test_windows_steps_cannot_hide_a_failing_command():
    """
    EN: Verify that Windows steps with several checks use bash, because PowerShell may report only the last exit code.
    JA: 複数の検査を含む Windows のステップが bash を使うことを検証する。PowerShell は最後の終了コードしか
        報告しない場合があるためである。
    """
    jobs = _workflow("ci.yml")["jobs"]
    for name in ("backend", "frontend"):
        for step in jobs[name]["steps"]:
            commands = str(step.get("run", "")).strip().splitlines()
            if len(commands) > 1 and step.get("if") != "runner.os != 'Windows'" and step.get("shell") != "pwsh":
                assert step.get("shell") == "bash", step["name"]


def test_release_publishes_only_after_the_full_ci():
    """
    EN: Verify that publishing depends on ci.yml and that only the publishing job may write.
    JA: 公開が ci.yml の合格を前提とし、書き込み権限が公開ジョブだけにあることを検証する。
    """
    release = _workflow("release.yml")
    assert release["permissions"] == {"contents": "read"}
    assert release["jobs"]["verify"]["uses"] == "./.github/workflows/ci.yml"
    assert "write" not in release["jobs"]["verify"]["permissions"].values()
    assert release["jobs"]["build-and-release"]["needs"] == "verify"
    assert release["jobs"]["build-and-release"]["permissions"] == {"contents": "write"}
