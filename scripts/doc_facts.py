# -*- coding: utf-8 -*-
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Derive facts from source files and verify that the documentation states the same values.
JA: ソースファイルから事実を導出し、ドキュメントの記載値と一致するかを検証するモジュール。

EN: Called by check_docs_sync.py --require-full-tree. A rule whose pattern no longer matches is
    reported as an error, so rewording a sentence cannot silently disable its check.
JA: check_docs_sync.py --require-full-tree から呼び出される。文の書き換えで検査が黙って無効化
    されないよう、パターンが一致しなくなったルールもエラーとして報告する。
"""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple


class FactRule(NamedTuple):
    """
    EN: Expected value plus the documents and regex (one capture group) that state it.
    JA: 期待値と、その値を記載する文書群および抽出用正規表現（キャプチャグループ1個）の組。
    """

    label: str
    expected: str
    files: tuple[str, ...]
    pattern: str


def _read(root: Path, rel: str) -> str:
    """
    EN: Read a repository text file as UTF-8.
    JA: リポジトリ内のテキストファイルを UTF-8 で読み込む。
    """
    return (root / rel).read_text(encoding="utf-8-sig")


def _en_ja(topic: str) -> tuple[str, str]:
    """
    EN: Return the EN/JA paths of a permanent guide.
    JA: 常設ガイドの英語版・日本語版パスを返す。
    """
    return f"docs/en/{topic}.md", f"docs/ja/{topic}.md"


def _root_pair(stem: str) -> tuple[str, str]:
    """
    EN: Return the EN/JA paths of a governance document stored side by side.
    JA: 同じ階層に置かれるガバナンス文書の英語版・日本語版パスを返す。
    """
    return f"{stem}.md", f"{stem}.ja.md"


def _required_archive_count(root: Path) -> int:
    """
    EN: Count REQUIRED_ARCHIVE_FILES statically so that lint jobs need no backend dependencies.
    JA: Lint ジョブでバックエンド依存を不要にするため、REQUIRED_ARCHIVE_FILES の件数を静的に数える。
    """
    tuples: dict[str, ast.expr] = {}
    for node in ast.parse(_read(root, "backend/services/update_archive.py")).body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
            tuples[node.target.id] = node.value

    def count(expr: ast.expr) -> int:
        if isinstance(expr, ast.Tuple):
            return len(expr.elts)
        if isinstance(expr, ast.BinOp):
            return count(expr.left) + count(expr.right)
        if isinstance(expr, ast.Name):
            return count(tuples[expr.id])
        raise ValueError(f"unsupported expression: {ast.dump(expr)}")

    return count(tuples["REQUIRED_ARCHIVE_FILES"])


def _count_rules(root: Path) -> list[FactRule]:
    """
    EN: Build rules for numbers obtained by counting source files, definitions, and records.
    JA: ソースファイル・定義・レコードを数えて得られる件数のルールを構築する。
    """
    models = str(len(re.findall(r"^\s+__tablename__\s*=", _read(root, "backend/models.py"), re.MULTILINE)))
    pages = str(len(list((root / "frontend/src/app").rglob("page.tsx"))))
    hooks = str(len([p for p in (root / "frontend/src/hooks").iterdir() if p.suffix in {".ts", ".tsx"}]))
    router_files = len([p for p in (root / "backend/routers").glob("*.py") if p.name != "__init__.py"])
    # EN: sftp_router lives in backend/services, so the documented total is one above the file count.
    # JA: sftp_router は backend/services にあるため、文書上の総数はファイル数より 1 多い。
    routers = str(router_files + 1)
    mounts = str(len(re.findall(r"^\s*app\.include_router\(", _read(root, "backend/main.py"), re.MULTILINE)))
    svgs = str(len(list((root / "frontend/public/images").glob("*.svg"))))
    pngs = str(len(list((root / "frontend/public/images").glob("*.png"))))
    guides = str(len(list((root / "docs/en").glob("*.md"))))
    node_licenses = str(len(json.loads(_read(root, "data/license/node-licenses.json"))))
    python_licenses = str(len(json.loads(_read(root, "data/license/python-licenses.json"))))

    arch, api, index = _en_ja("architecture"), _en_ja("api-and-websocket"), _en_ja("index")
    testing, design = _en_ja("testing-and-licensing"), _root_pair("DESIGN")
    return [
        FactRule("ORM models", models, arch, r"SQLite WAL \((\d+)"),
        FactRule("ORM models", models, arch, r"models\.py\s+# (\d+)"),
        FactRule("ORM models", models, _root_pair("README"), r"SQLite WAL \((\d+)"),
        FactRule("ORM models", models, _root_pair("backend/AGENTS"), r"(\d+) (?:models in|モデル)"),
        FactRule("ORM models", models, _en_ja("database"), r"^## 2\..*?(\d+) ORM"),
        FactRule("ORM models", models, index, r"(\d+) ORM"),
        FactRule("App Router pages", pages, arch, r"app/\s+# (\d+)"),
        FactRule("App Router pages", pages, arch, r"`(\d+)` (?:App Router pages|画面)"),
        FactRule("App Router pages", pages, index, r"/ (\d+) (?:pages|画面)"),
        FactRule("hook modules", hooks, arch, r"hooks/\s+# [^\d\n]*(\d+)"),
        FactRule("router files", str(router_files), arch, r"routers/\s+# (\d+)"),
        FactRule("router files", str(router_files), api, r"`(\d+)` (?:files under|ファイル)"),
        FactRule("routers", routers, arch, r"sftp_router = (\d+)"),
        FactRule("routers", routers, api, r"\*\*(\d+) (?:router modules|ルーターモジュール)"),
        FactRule("routers", routers, index, r"(\d+) (?:routers|ルーター)"),
        FactRule("router mounts", mounts, arch, r"/ (\d+) (?:mounts|マウント)"),
        FactRule("router mounts", mounts, api, r"\*\*(\d+) (?:個の )?`include_router`"),
        FactRule("router mounts", mounts, api, r"^## 1\..*?(\d+)"),
        FactRule("router mounts", mounts, index, r"(\d+) (?:mounts|マウント)"),
        FactRule("SVG assets", svgs, arch, r"images/ # [^\d\n]*(\d+)"),
        FactRule("SVG assets", svgs, design, r"\*\*(\d+) (?:first-party vector SVGs|種の一次創作 SVG)"),
        FactRule("PNG assets", pngs, arch, r"(\d+) (?:PWA PNG icons|種$)"),
        FactRule("PNG assets", pngs, design, r"\*\*(\d+) (?:PNG PWA|種の PNG PWA)"),
        FactRule("permanent guides", guides, index, r"^## 2\. [^\d\n]*(\d+)"),
        FactRule("Node.js license records", node_licenses, testing, r"node-licenses\.json\).*?`(\d+)`"),
        FactRule("Python license records", python_licenses, testing, r"python-licenses\.json\).*?`(\d+)`"),
        FactRule(
            "mandatory archive files",
            str(_required_archive_count(root)),
            _en_ja("release-guide"),
            r"(?:all (\d+) `REQUIRED_ARCHIVE_FILES`|`REQUIRED_ARCHIVE_FILES` 全 (\d+) 点)",
        ),
    ]


def _toolchain_rules(root: Path) -> list[FactRule]:
    """
    EN: Build rules for runtime versions defined by ci.yml and the Dockerfile.
    JA: ci.yml と Dockerfile で定義されるランタイムバージョンのルールを構築する。
    """
    ci = _read(root, ".github/workflows/ci.yml")
    backend_job = ci[ci.index("\n  backend:") : ci.index("\n  frontend:")]
    pythons = sorted(set(re.findall(r"'(3\.\d+)'", backend_job[: backend_job.index("steps:")])))
    nodes = re.findall(r"'([\d.]+)'", re.search(r"node-version: \[([^\]]+)\]", ci).group(1))
    dockerfile = _read(root, "Dockerfile")
    docker_node = re.search(r"^FROM node:(\d+)", dockerfile, re.MULTILINE).group(1)
    docker_python = re.findall(r"^FROM python:(\d+\.\d+)", dockerfile, re.MULTILINE)[-1]

    agents, readme = _root_pair("AGENTS"), _root_pair("README")
    started, development = _en_ja("getting-started"), _en_ja("development")
    testing = _en_ja("testing-and-licensing")
    rules = [
        FactRule("CI Python versions", " / ".join(pythons), agents, r"Python \*\*([\d. /]+)\*\*"),
        FactRule("CI Node.js versions", " / ".join(nodes), agents, r"Node\.js \*\*([\d. /]+)\*\*"),
        FactRule("CI Python versions", "/".join(f"`{v}`" for v in pythons), development, r"Python (`3\.\d+`(?:/`3\.\d+`)+)"),
        FactRule("CI Node.js versions", "/".join(f"`{v}`" for v in nodes), development, r"Node\.js (`[\d.]+`/`[\d.]+`)"),
        FactRule("Docker Node.js version", docker_node, started, r"(?:Bundled|同梱) \(`3\.\d+`\) \| (?:Bundled|同梱) \(`(\d+)`\)"),
        FactRule("Docker Python version", docker_python, started, r"(?:Bundled|同梱) \(`(3\.\d+)`\)"),
        FactRule("Docker Node.js version", docker_node, agents, r"`node:(\d+)-bookworm-slim`"),
        # EN: Installers must provide the same Node.js major as the Docker image.
        # JA: 導入スクリプトは Docker イメージと同じ Node.js メジャー版を導入しなければならない。
        FactRule(
            "Docker Node.js version",
            docker_node,
            ("setup-ubuntu.sh", "install-ubuntu-service.sh"),
            r"deb\.nodesource\.com/setup_(\d+)\.x",
        ),
        FactRule("Docker Node.js version", docker_node, ("install-ubuntu-service.sh",), r"Node\.js (\d+) LTS"),
    ]
    # EN: Requirement notes list every verified version in prose, so check each one separately.
    # JA: 動作要件の注記は文中に検証済み版を列挙するため、版ごとに個別に確認する。
    for files, versions, anchor in (
        (readme, nodes, "CI"),
        (started, nodes, "CI"),
        (testing, [*pythons, *nodes], r"ci\.yml\)\*\*:"),
    ):
        for version in versions:
            rules.append(FactRule("CI-verified runtime", version, files, rf"{anchor}.*?`({re.escape(version)})`"))
    return rules


def _check_rule(root: Path, rule: FactRule) -> list[str]:
    """
    EN: Compare every match of one rule in every file with the expected value.
    JA: 1 件のルールについて、全対象ファイルの全一致箇所を期待値と比較する。
    """
    errors: list[str] = []
    for rel in rule.files:
        found = [
            next(group for group in m.groups() if group is not None)
            for m in re.finditer(rule.pattern, _read(root, rel), re.MULTILINE)
        ]
        if not found:
            errors.append(f"[doc fact] {rel}: no statement found for {rule.label} (expected {rule.expected})")
        for value in found:
            if value != rule.expected:
                errors.append(f"[doc fact] {rel}: {rule.label} is stated as {value}, but the source has {rule.expected}")
    return errors


def _check_python_classifiers(root: Path) -> list[str]:
    """
    EN: Require pyproject.toml classifiers to list exactly the Python versions tested in CI.
    JA: pyproject.toml の classifiers が CI でテストする Python 版と完全に一致することを要求する。
    """
    ci = _read(root, ".github/workflows/ci.yml")
    backend_job = ci[ci.index("\n  backend:") :]
    matrix = backend_job[: backend_job.index("steps:")]
    tested = set(re.findall(r"'(3\.\d+)'", matrix))
    declared = set(re.findall(r'"Programming Language :: Python :: (3\.\d+)"', _read(root, "pyproject.toml")))
    if tested != declared:
        return [f"[doc fact] pyproject.toml: Python classifiers {sorted(declared)} != CI matrix {sorted(tested)}"]
    return []


def _check_audit_exemptions(root: Path) -> list[str]:
    """
    EN: Require every documented pip-audit command to carry the same exemptions as ci.yml.
    JA: 文書内のすべての pip-audit コマンドが ci.yml と同じ除外指定を持つことを要求する。
    """
    command_re = re.compile(r"^.*\bpip-audit .*-r backend/requirements.*$", re.MULTILINE)
    ignore_re = re.compile(r"--ignore-vuln[ =](\S+)")
    ci_commands = command_re.findall(_read(root, ".github/workflows/ci.yml"))
    expected = {frozenset(ignore_re.findall(command)) for command in ci_commands}
    if len(expected) != 1:
        return ["[doc fact] .github/workflows/ci.yml: pip-audit commands must share one set of exemptions"]

    errors: list[str] = []
    documents = (
        *_root_pair("AGENTS"),
        *_root_pair("backend/AGENTS"),
        *_en_ja("testing-and-licensing"),
        *_en_ja("release-guide"),
    )
    for rel in documents:
        commands = command_re.findall(_read(root, rel))
        if not commands:
            errors.append(f"[doc fact] {rel}: no pip-audit command found")
        for command in commands:
            if frozenset(ignore_re.findall(command)) not in expected:
                errors.append(f"[doc fact] {rel}: pip-audit exemptions differ from ci.yml: {command.strip()}")
    return errors


def check_index_rows(root: Path, pairs: list[tuple[str, str]]) -> list[str]:
    """
    EN: Require both index matrices to list every pair with identical verification dates.
    JA: 日英双方の対応表に全ペアが掲載され、最終確認日が一致していることを要求する。
    """
    row_re = re.compile(r"^\| \[`([^`]+)`\].*\| (\d{4}-\d{2}-\d{2}) \|$", re.MULTILINE)
    en_rel, ja_rel = _en_ja("index")
    en_rows, ja_rows = dict(row_re.findall(_read(root, en_rel))), dict(row_re.findall(_read(root, ja_rel)))
    errors: list[str] = []
    for en_doc, _ja_doc in pairs:
        for rel, rows in ((en_rel, en_rows), (ja_rel, ja_rows)):
            if en_doc not in rows:
                errors.append(f"[index row] {rel}: missing correspondence row for {en_doc}")
        if en_doc in en_rows and en_doc in ja_rows and en_rows[en_doc] != ja_rows[en_doc]:
            errors.append(f"[index row] {en_doc}: dates differ (EN {en_rows[en_doc]}, JA {ja_rows[en_doc]})")
    return errors


def check_doc_facts(root: Path) -> list[str]:
    """
    EN: Run every source-derived documentation check and return all errors.
    JA: ソースから導出する全ドキュメント検査を実行し、全エラーを返す。
    """
    errors: list[str] = []
    checks: tuple[Callable[[Path], list[str]], ...] = (_check_python_classifiers, _check_audit_exemptions)
    for check in checks:
        errors.extend(check(root))
    for rule in [*_count_rules(root), *_toolchain_rules(root)]:
        errors.extend(_check_rule(root, rule))
    return errors
