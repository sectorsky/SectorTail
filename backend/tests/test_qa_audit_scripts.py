# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Unit tests for repository audit scripts covering comment compliance, i18n parity,
    bilingual documentation synchronization, and GPL-3.0-or-later license validation.
JA: コメント規約検査、i18n 対称性検査、バイリンガル文書同期検査、
    および GPL-3.0-or-later ライセンス互換性検査スクリプトの単体テスト。
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import check_app_info_sync  # noqa: E402
import check_design  # noqa: E402
import check_docs_sync  # noqa: E402
import check_i18n  # noqa: E402
import check_spdx  # noqa: E402
import doc_facts  # noqa: E402
import pytest  # noqa: E402


def test_check_comments_strict_fails_on_monolingual_docstring(tmp_path: Path):
    """
    EN: Verify check_comments.py --strict rejects functions lacking bilingual EN/JA docstrings.
    JA: check_comments.py --strict が日英2言語未併記の Docstring をエラーとして検出することを検証する。
    """
    bad_file = tmp_path / "monolingual_sample.py"
    bad_file.write_text(
        '# Copyright (C) 2026 SectorSky\n'
        '# SPDX-License-Identifier: GPL-3.0-or-later\n'
        '"""\n'
        'EN: Bilingual module header.\n'
        'JA: 2言語モジュールヘッダー。\n'
        '"""\n\n\n'
        'def greet() -> str:\n'
        '    """English only docstring."""\n'
        '    return "hi"\n',
        encoding="utf-8",
    )
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "check_comments.py"), "--scope", str(bad_file), "--strict"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 1
    assert "monolingual" in proc.stderr.lower()

    good_file = tmp_path / "bilingual_sample.py"
    good_file.write_text(
        '# Copyright (C) 2026 SectorSky\n'
        '# SPDX-License-Identifier: GPL-3.0-or-later\n'
        '"""\n'
        'EN: Bilingual module header.\n'
        'JA: 2言語モジュールヘッダー。\n'
        '"""\n\n\n'
        'def greet() -> str:\n'
        '    """\n'
        '    EN: Return greeting text.\n'
        '    JA: 挨拶文字列を返す。\n'
        '    """\n'
        '    return "hi"\n',
        encoding="utf-8",
    )
    proc_ok = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "check_comments.py"), "--scope", str(good_file), "--strict"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_ok.returncode == 0


def test_check_i18n_detects_missing_keys_placeholders_fallbacks_and_code_refs(tmp_path: Path):
    """
    EN: Verify check_i18n catches dict asymmetry, placeholder mismatches, fallback drift, and missing code keys.
    JA: check_i18n が辞書キー不整合、プレースホルダー不一致、フォールバック乖離、静的コードキー欠落を検出することを検証する。
    """
    (tmp_path / "data" / "lang").mkdir(parents=True)
    (tmp_path / "frontend" / "src" / "contexts").mkdir(parents=True)
    (tmp_path / "backend" / "routers").mkdir(parents=True)

    en_dict = {
        "common": {"save": "Save", "greet": "Hello {name}", "only_en": "Only EN"},
    }
    ja_dict = {
        "common": {"save": "保存", "greet": "こんにちは {user}", "only_ja": "Only JA"},
    }
    (tmp_path / "data" / "lang" / "en_US.json").write_text(json.dumps(en_dict), encoding="utf-8")
    (tmp_path / "data" / "lang" / "ja_JP.json").write_text(json.dumps(ja_dict), encoding="utf-8")

    (tmp_path / "frontend" / "src" / "contexts" / "i18nFallbacks.ts").write_text(
        "export type LangData = Record<string, any>\n"
        "export const BUILTIN_FALLBACK_JA: LangData = {\n"
        "  common: { save: '保存', fb_only_ja: 'あ' },\n"
        "}\n"
        "export const BUILTIN_FALLBACK_EN: LangData = {\n"
        "  common: { save: 'Save' },\n"
        "}\n",
        encoding="utf-8",
    )
    (tmp_path / "frontend" / "src" / "page.tsx").write_text(
        "const s = t('common.nonexistent_frontend_key')\n",
        encoding="utf-8",
    )
    (tmp_path / "backend" / "routers" / "sample.py").write_text(
        'DETAIL = "i18n:common.nonexistent_backend_key"\n',
        encoding="utf-8",
    )

    errors, _stats = check_i18n.run_checks(tmp_path)
    joined = "\n".join(errors)
    assert "common.only_en" in joined
    assert "common.only_ja" in joined
    assert "placeholder mismatch" in joined
    assert "common.fb_only_ja" in joined
    assert "common.nonexistent_frontend_key" in joined
    assert "common.nonexistent_backend_key" in joined


def test_check_docs_sync_detects_missing_pair_switcher_links_structure_and_diff(tmp_path: Path):
    """
    EN: Verify check_docs_sync detects missing pairs, absent switchers, broken links, H2 mismatch, and one-sided diffs.
    JA: check_docs_sync が対訳欠落、切替リンク欠落、リンク切れ、H2 見出し数不整合、片側差分を検出することを検証する。
    """
    (tmp_path / "docs" / "en").mkdir(parents=True)
    (tmp_path / "docs" / "ja").mkdir(parents=True)

    (tmp_path / "docs" / "en" / "guide.md").write_text(
        "# Guide\n\n[Missing](nope.md)\n\n## One\n\n## Two\n",
        encoding="utf-8",
    )
    (tmp_path / "docs" / "ja" / "guide.md").write_text(
        "# ガイド\n\n**Language**: [English](../en/guide.md) | 日本語\n\n## 一つ目\n",
        encoding="utf-8",
    )
    (tmp_path / "docs" / "en" / "only_en.md").write_text(
        "# Only EN\n\n[日本語](../ja/only_en.md)\n",
        encoding="utf-8",
    )

    errors, _count = check_docs_sync.run_checks(
        tmp_path,
        strict=True,
        check_git_diff=True,
        diff_files=["docs/en/guide.md"],
    )
    joined = "\n".join(errors)
    assert "missing Japanese doc: docs/ja/only_en.md" in joined
    assert "switcher missing" in joined
    assert "broken link" in joined
    assert "structure h2" in joined
    assert "one-sided diff" in joined


def test_check_docs_sync_supports_yaml_frontmatter_before_top_switcher(tmp_path: Path):
    """
    EN: Verify check_docs_sync ignores leading YAML frontmatter when checking top switchers and H1 counts.
    JA: check_docs_sync が先頭 YAML フロントマターを除外して切替リンク位置と H1 数を判定することを検証する。
    """
    frontmatter_lines = ["---", "# Leading YAML comment that must not count as H1"]
    frontmatter_lines.extend(f"key_{i}: value_{i}" for i in range(1, 36))
    frontmatter_lines.append("---")
    frontmatter = "\n".join(frontmatter_lines)

    (tmp_path / "DESIGN.md").write_text(
        f"{frontmatter}\n\n# SectorTail UI Design Guidelines\n\n**Language**: **English** | [日本語](DESIGN.ja.md)\n\n## Colors\n",
        encoding="utf-8",
    )
    (tmp_path / "DESIGN.ja.md").write_text(
        f"{frontmatter}\n\n# SectorTail UI デザインガイドライン\n\n**Language**: [English](DESIGN.md) | **日本語**\n\n## カラー\n",
        encoding="utf-8",
    )

    errors, pair_count = check_docs_sync.run_checks(tmp_path, strict=True)
    assert errors == []
    assert pair_count >= 1


def test_validate_licenses_gpl3_compatibility_rules():
    """
    EN: Verify evaluateGpl3Compatibility enforces GPL-3.0-or-later rules for single and compound expressions.
    JA: evaluateGpl3Compatibility が単一および複合論理式の GPL-3.0-or-later 互換性判定を正しく行うことを検証する。
    """
    script_path = ROOT / "frontend" / "scripts" / "validate-licenses.js"
    probe = (
        f"const {{ evaluateGpl3Compatibility }} = require({json.dumps(str(script_path))});"
        "const samples = ['GPL-2.0-only', 'EPL-2.0', 'EPL-2.0 OR GPL-2.0-or-later', '(MPL-2.0 OR Apache-2.0)', 'MIT AND ISC', 'LGPL-2.1-only'];"
        "console.log(JSON.stringify(Object.fromEntries(samples.map(s => [s, evaluateGpl3Compatibility(s).status]))));"
    )
    proc = subprocess.run(["node", "-e", probe], capture_output=True, text=True, check=True)
    result = json.loads(proc.stdout)
    assert result == {
        "GPL-2.0-only": "incompatible",
        "EPL-2.0": "incompatible",
        "EPL-2.0 OR GPL-2.0-or-later": "compatible",
        "(MPL-2.0 OR Apache-2.0)": "compatible",
        "MIT AND ISC": "compatible",
        "LGPL-2.1-only": "incompatible",
    }


def test_check_i18n_detects_missing_extract_error_t_raw_last_error_and_zero_match_template(tmp_path: Path):
    """
    EN: Verify check_i18n catches extractErrorMessage calls without `t`, raw `.last_error` rendering, and unmatched dynamic templates.
    JA: check_i18n が `t` 欠落の extractErrorMessage、生の `.last_error` 描画、および0件一致動的テンプレートを検出することを検証する。
    """
    (tmp_path / "data" / "lang").mkdir(parents=True)
    (tmp_path / "frontend" / "src").mkdir(parents=True)
    (tmp_path / "backend").mkdir(parents=True)

    sample_dict = {"common": {"error": "Error", "fallback": "Fallback"}}
    (tmp_path / "data" / "lang" / "en_US.json").write_text(json.dumps(sample_dict), encoding="utf-8")
    (tmp_path / "data" / "lang" / "ja_JP.json").write_text(json.dumps(sample_dict), encoding="utf-8")

    (tmp_path / "frontend" / "src" / "bad.tsx").write_text(
        "const a = extractErrorMessage(err, t('common.error'))\n"
        "const b = () => {\n"
        "  toast.error(resp.last_error || t('common.fallback'))\n"
        "  return <div>{status.last_error}{t(`unknown.dynamic_${x}`)}</div>\n"
        "}\n",
        encoding="utf-8",
    )

    errors, _stats = check_i18n.run_checks(tmp_path)
    joined = "\n".join(errors)
    assert "missing 3rd translator arg `t` in frontend/src/bad.tsx:1" in joined
    assert "direct .last_error rendering without translateI18nText in frontend/src/bad.tsx:3" in joined
    assert "direct .last_error rendering without translateI18nText in frontend/src/bad.tsx:4" in joined
    assert "template `unknown.dynamic_${x}` matches 0 keys in frontend/src/bad.tsx:4" in joined


def test_check_spdx_collects_nested_servers_and_logs_dirs_in_non_git_tree(tmp_path: Path):
    """
    EN: Verify check_spdx audits nested frontend servers/logs source files even without .git
        while still excluding root and backend runtime directories.
    JA: .git の無い展開ツリーでも check_spdx が frontend/src 配下の servers/logs ソースを検査対象に含め、
        ルートおよび backend/ 直下の実行時ディレクトリは除外することを検証する。
    """
    expected_included = (
        "frontend/src/app/servers/page.tsx",
        "frontend/src/app/admin/logs/page.tsx",
        "frontend/src/components/logs/Panel.tsx",
    )
    expected_excluded = (
        "servers/my_world/plugin.js",
        "logs/app/sample.js",
        "backups/old.py",
        "java_runtimes/jdk/helper.sh",
        "backend/servers/stray.py",
        "backend/logs/stray.py",
        "backend/env/site.py",
        "data/generated.js",
    )
    for rel in expected_included + expected_excluded:
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("// stub\n", encoding="utf-8")

    collected = {p.relative_to(tmp_path).as_posix() for p in check_spdx.collect_target_files(tmp_path)}
    for rel in expected_included:
        assert rel in collected
    for rel in expected_excluded:
        assert rel not in collected


@pytest.fixture
def docs_tree(tmp_path: Path) -> Path:
    """
    EN: Copy the documentation and the source files that documentation facts are derived from.
    JA: ドキュメントと、その記載値の導出元となるソースファイルを一時ツリーへ複製する。
    """
    for rel in ("docs/en", "docs/ja", "backend/routers", "frontend/src/app", "frontend/src/hooks", "frontend/public/images"):
        shutil.copytree(ROOT / rel, tmp_path / rel, ignore=shutil.ignore_patterns("__pycache__"))
    for rel in (
        "README.md",
        "README.ja.md",
        "AGENTS.md",
        "AGENTS.ja.md",
        "DESIGN.md",
        "DESIGN.ja.md",
        "backend/AGENTS.md",
        "backend/AGENTS.ja.md",
        "backend/main.py",
        "backend/models.py",
        "backend/services/update_archive.py",
        "data/license/node-licenses.json",
        "data/license/python-licenses.json",
        ".github/workflows/ci.yml",
        ".github/ISSUE_TEMPLATE/bug_report.yml",
        "Dockerfile",
        "pyproject.toml",
        "setup-ubuntu.sh",
        "install-ubuntu-service.sh",
    ):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, tmp_path / rel)
    return tmp_path


def _replace(path: Path, old: str, new: str) -> None:
    """
    EN: Replace text in a copied file and fail when the text is absent.
    JA: 複製したファイル内の文字列を置換し、対象がなければ失敗させる。
    """
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{old!r} not found in {path.name}"
    path.write_text(text.replace(old, new), encoding="utf-8")


def test_doc_facts_pass_on_repository_and_detect_source_changes(docs_tree: Path):
    """
    EN: Verify doc facts pass as committed and fail when code, CI, Docker, or audit exemptions change alone.
    JA: 現状の記載が合格し、コード・CI・Docker・監査除外指定だけが変わった場合に失敗することを検証する。
    """
    assert doc_facts.check_doc_facts(docs_tree) == []

    (docs_tree / "frontend/src/app/new-page").mkdir()
    (docs_tree / "frontend/src/app/new-page/page.tsx").write_text("", encoding="utf-8")
    (docs_tree / "frontend/src/hooks/useNew.ts").write_text("", encoding="utf-8")
    with (docs_tree / "backend/models.py").open("a", encoding="utf-8") as handle:
        handle.write('\nclass Added(Base):\n    __tablename__ = "added"\n')
    _replace(docs_tree / "Dockerfile", "FROM node:22-", "FROM node:24-")
    ci = docs_tree / ".github/workflows/ci.yml"
    _replace(ci, "['3.11', '3.13']", "['3.11', '3.14']")
    _replace(ci, "--ignore-vuln CVE-2026-137940 ", "")

    joined = "\n".join(doc_facts.check_doc_facts(docs_tree))
    for expected in (
        "docs/ja/architecture.md: App Router pages",
        "docs/en/architecture.md: hook modules",
        "README.md: ORM models",
        "docs/en/getting-started.md: Docker Node.js version",
        "setup-ubuntu.sh: Docker Node.js version",
        "install-ubuntu-service.sh: Docker Node.js version",
        "AGENTS.ja.md: CI Python versions",
        "pyproject.toml: Python classifiers",
        "backend/AGENTS.md: pip-audit exemptions differ",
    ):
        assert expected in joined


def test_doc_facts_report_reworded_statement_and_index_mismatch(docs_tree: Path):
    """
    EN: Verify a reworded statement and missing or unequal index rows are reported instead of skipped.
    JA: 記載文の書き換えや、対応表の行の欠落・日付不一致が見逃されず報告されることを検証する。
    """
    guide = docs_tree / "docs/en/architecture.md"
    stated = re.search(r"\d+ hook/helper modules", guide.read_text(encoding="utf-8"))
    assert stated is not None
    _replace(guide, stated.group(0), "hook/helper modules")
    assert any("no statement found for hook modules" in e for e in doc_facts.check_doc_facts(docs_tree))

    index = docs_tree / "docs/ja/index.md"
    lines = index.read_text(encoding="utf-8").splitlines()
    lines = [line for line in lines if not line.startswith("| [`SECURITY.md`]")]
    lines = [line[:-12] + "2000-01-01 |" if line.startswith("| [`README.md`]") else line for line in lines]
    index.write_text("\n".join(lines) + "\n", encoding="utf-8")
    joined = "\n".join(
        doc_facts.check_index_rows(docs_tree, [("README.md", "README.ja.md"), ("SECURITY.md", "SECURITY.ja.md")])
    )
    assert "README.md: dates differ" in joined
    assert "docs/ja/index.md: missing correspondence row for SECURITY.md" in joined


def test_check_app_info_sync_detects_stale_documented_versions(docs_tree: Path):
    """
    EN: Verify a version bump without documentation updates is reported for every governed document.
    JA: 文書を更新せずにバージョンだけを上げた場合、全対象文書が報告されることを検証する。
    """
    version = json.loads((ROOT / "data" / "app-info.json").read_text(encoding="utf-8-sig"))["version"]
    assert check_app_info_sync.check_doc_versions(docs_tree, version) == []

    joined = "\n".join(check_app_info_sync.check_doc_versions(docs_tree, "99.0.0"))
    for files, _patterns in check_app_info_sync.DOC_VERSION_RULES:
        for rel in files:
            assert f"[{rel}:" in joined


def test_check_design_component_size_ratchet(monkeypatch: pytest.MonkeyPatch):
    """
    EN: Verify the component size limit blocks new oversized files, baseline growth, and outdated entries.
    JA: 行数上限が新規超過・登録済みファイルの増加・古い登録値を検出することを検証する。
    """
    monkeypatch.setattr(check_design, "OVERSIZED_COMPONENT_BASELINE", {"big.tsx": 500})
    assert check_design.check_component_size("new.tsx", 300) is None
    assert "exceeds the limit of 300" in (check_design.check_component_size("new.tsx", 301) or "")
    assert check_design.check_component_size("big.tsx", 500) is None
    assert "exceeds the limit of 500" in (check_design.check_component_size("big.tsx", 501) or "")
    assert "lower its entry to 400" in (check_design.check_component_size("big.tsx", 400) or "")
    assert "remove its entry" in (check_design.check_component_size("big.tsx", 300) or "")


def test_check_i18n_detects_texts_defined_twice():
    """
    EN: Verify that a text stored nested and under a dotted key is reported, wherever the dot is.
    JA: 入れ子のキーとドット付きのキーの両方にある文言を、ドットの位置によらず検出することを検証する。
    """
    data = {"a": {"b": {"c": "new"}, "x": "1"}, "a.b.c": "old", "a.y": "2"}
    assert check_i18n._find_keys_defined_twice(data) == ["a.b.c"]
    assert check_i18n._find_keys_defined_twice({"a": {"b.c": "1", "b": {"c": "2"}}}) == ["a.b.c"]
