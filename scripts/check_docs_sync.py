#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Bilingual documentation symmetry, bidirectional switcher, link integrity, and diff parity verifier.
JA: 日英バイリンガル文書のファイル対称性・相互リンク・相対リンク整合性・片側更新検出を行う検証スクリプト。
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

from doc_facts import check_doc_facts, check_index_rows

GOVERNED_ROOT_PAIRS: tuple[str, ...] = (
    "README",
    "AGENTS",
    "DESIGN",
    "CONTRIBUTING",
    "SECURITY",
    "CODE_OF_CONDUCT",
    "CHANGELOG",
)

GOVERNED_SUBDIR_PAIRS: tuple[tuple[str, str], ...] = (
    ("backend", "AGENTS"),
    ("frontend", "AGENTS"),
    ("frontend/public/images/cast", "LICENSE"),
)

LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")


class DocPair(NamedTuple):
    label: str
    en_path: Path
    ja_path: Path
    is_historical_snapshot: bool = False


class DocMetrics(NamedTuple):
    h1_count: int
    h2_count: int
    fence_count: int


def _strip_frontmatter(text: str) -> str:
    """
    EN: Strip an optional leading YAML frontmatter block delimited by '---' lines.
    JA: 文書先頭の '---' で囲まれた任意の YAML フロントマター領域を取り除く。
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return text
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            return "\n".join(lines[idx + 1 :])
    return text


def _strip_fenced_blocks(text: str) -> tuple[str, int]:
    """
    EN: Remove Markdown fenced code blocks from text and return remaining prose plus block count.
    JA: Markdown テキストからコードフェンスブロックを除去し、残余本文とブロック数を返す。
    """
    kept: list[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    fence_count = 0

    for line in text.splitlines():
        stripped = line.lstrip()
        if not in_fence:
            m = re.match(r"^(`{3,}|~{3,})", stripped)
            if m:
                in_fence = True
                fence_char = m.group(1)[0]
                fence_len = len(m.group(1))
                fence_count += 1
                continue
            kept.append(line)
        else:
            m = re.match(rf"^({re.escape(fence_char)}{{{fence_len},}})\s*$", stripped)
            if m:
                in_fence = False
                fence_char = ""
                fence_len = 0
            continue
    return "\n".join(kept), fence_count


def _measure_markdown(text: str) -> DocMetrics:
    """
    EN: Count H1 headings, H2 headings, and fenced code blocks in a Markdown document.
    JA: Markdown 文書内の H1 見出し数、H2 見出し数、およびコードブロック数を計測する。
    """
    prose, fence_count = _strip_fenced_blocks(_strip_frontmatter(text))
    h1_count = 0
    h2_count = 0
    for line in prose.splitlines():
        if re.match(r"^#\s+\S", line):
            h1_count += 1
        elif re.match(r"^##\s+\S", line):
            h2_count += 1
    return DocMetrics(h1_count=h1_count, h2_count=h2_count, fence_count=fence_count)


def _extract_relative_links(text: str) -> list[str]:
    """
    EN: Extract relative file link targets outside code blocks and inline code spans.
    JA: コードブロックおよびインラインコード外の相対リンク先パス一覧を抽出する。
    """
    prose, _ = _strip_fenced_blocks(_strip_frontmatter(text))
    targets: list[str] = []
    for line in prose.splitlines():
        clean_line = INLINE_CODE_RE.sub("", line)
        for m in LINK_RE.finditer(clean_line):
            raw_target = m.group(1).strip()
            if not raw_target:
                continue
            if raw_target.startswith("<") and ">" in raw_target:
                raw_target = raw_target[1 : raw_target.index(">")].strip()
            else:
                raw_target = raw_target.split()[0]
            if not raw_target or raw_target.startswith(("http://", "https://", "mailto:", "tel:", "#")):
                continue
            path_part = raw_target.split("#", 1)[0].split("?", 1)[0].strip()
            if path_part:
                targets.append(path_part)
    return targets


def _discover_pairs(root: Path, require_full_tree: bool) -> tuple[list[DocPair], list[str]]:
    """
    EN: Collect expected bilingual EN/JA document pairs and report asymmetric missing files.
    JA: EN/JA ペア文書群を検出し、片側のみ欠落している不整合エラーを報告する。
    """
    errors: list[str] = []
    pairs: list[DocPair] = []

    # 1. Versioned release engineering documents under docs/release/*
    release_root = root / "docs" / "release"
    if release_root.is_dir():
        for ver_dir in sorted(p for p in release_root.iterdir() if p.is_dir()):
            md_files = sorted(ver_dir.glob("*.md"))
            en_stems = {p.stem: p for p in md_files if not p.name.endswith(".ja.md")}
            ja_stems = {p.name[:-6]: p for p in md_files if p.name.endswith(".ja.md")}
            for stem in sorted(set(en_stems) | set(ja_stems)):
                en_p = en_stems.get(stem, ver_dir / f"{stem}.md")
                ja_p = ja_stems.get(stem, ver_dir / f"{stem}.ja.md")
                if stem not in en_stems:
                    errors.append(f"[pair missing] missing English release doc: {en_p.relative_to(root).as_posix()}")
                elif stem not in ja_stems:
                    errors.append(f"[pair missing] missing Japanese release doc: {ja_p.relative_to(root).as_posix()}")
                else:
                    pairs.append(
                        DocPair(
                            label=en_p.relative_to(root).as_posix(),
                            en_path=en_p,
                            ja_path=ja_p,
                            is_historical_snapshot=True,
                        )
                    )

    # 2. Symmetric docs/en and docs/ja topic guides
    docs_en = root / "docs" / "en"
    docs_ja = root / "docs" / "ja"
    if docs_en.exists() or docs_ja.exists() or require_full_tree:
        if not docs_en.is_dir():
            errors.append("[tree missing] docs/en directory is required")
        if not docs_ja.is_dir():
            errors.append("[tree missing] docs/ja directory is required")
        if docs_en.is_dir() and docs_ja.is_dir():
            en_rel = {p.relative_to(docs_en).as_posix(): p for p in sorted(docs_en.rglob("*.md"))}
            ja_rel = {p.relative_to(docs_ja).as_posix(): p for p in sorted(docs_ja.rglob("*.md"))}
            for rel in sorted(set(en_rel) | set(ja_rel)):
                en_p = en_rel.get(rel, docs_en / rel)
                ja_p = ja_rel.get(rel, docs_ja / rel)
                if rel not in en_rel:
                    errors.append(f"[pair missing] missing English doc: {en_p.relative_to(root).as_posix()}")
                elif rel not in ja_rel:
                    errors.append(f"[pair missing] missing Japanese doc: {ja_p.relative_to(root).as_posix()}")
                else:
                    pairs.append(DocPair(label=f"docs/{{en,ja}}/{rel}", en_path=en_p, ja_path=ja_p))

    # 3. Repository root and subdirectory governance pairs
    scope_dirs: list[tuple[Path, list[str], bool]] = [
        (root, list(GOVERNED_ROOT_PAIRS), True),
        *[(root / sub, [stem], False) for sub, stem in GOVERNED_SUBDIR_PAIRS],
    ]
    for base_dir, stems, _ in scope_dirs:
        if not base_dir.is_dir():
            if require_full_tree:
                errors.append(f"[tree missing] expected directory {base_dir.relative_to(root).as_posix()}")
            continue
        discovered_ja = {p.name[:-6] for p in base_dir.glob("*.ja.md")}
        candidate_stems = sorted(set(stems) | discovered_ja)
        for stem in candidate_stems:
            en_p = base_dir / f"{stem}.md"
            ja_p = base_dir / f"{stem}.ja.md"
            if ja_p.is_file() and not en_p.is_file():
                errors.append(f"[pair missing] missing English counterpart: {en_p.relative_to(root).as_posix()}")
            elif en_p.is_file() and ja_p.is_file():
                pairs.append(DocPair(label=en_p.relative_to(root).as_posix(), en_path=en_p, ja_path=ja_p))
            elif require_full_tree and stem in stems:
                if not en_p.is_file():
                    errors.append(f"[pair missing] required English doc missing: {en_p.relative_to(root).as_posix()}")
                if not ja_p.is_file():
                    errors.append(f"[pair missing] required Japanese doc missing: {ja_p.relative_to(root).as_posix()}")

    return pairs, errors


def _has_counterpart_switcher(doc_path: Path, counterpart_path: Path) -> bool:
    """
    EN: Verify the top 25 body lines (excluding YAML frontmatter) link directly to the bilingual counterpart.
    JA: YAML フロントマターを除く文書本文の先頭 25 行以内にバイリンガル対訳ファイルへのリンクが含まれているかを検証する。
    """
    body_text = _strip_frontmatter(doc_path.read_text(encoding="utf-8"))
    top_text = "\n".join(body_text.splitlines()[:25])
    target_resolved = counterpart_path.resolve()
    for rel in _extract_relative_links(top_text):
        try:
            if (doc_path.parent / rel).resolve() == target_resolved:
                return True
        except OSError:
            continue
    return False


def _validate_pair(pair: DocPair, root: Path, strict: bool) -> list[str]:
    """
    EN: Validate switcher links, relative link resolution, and optional structural parity for one pair.
    JA: 1組の対訳文書について相互切替リンク、相対リンク実在性、および構造対称性を検証する。
    """
    errors: list[str] = []
    en_text = pair.en_path.read_text(encoding="utf-8")
    ja_text = pair.ja_path.read_text(encoding="utf-8")
    en_rel = pair.en_path.relative_to(root).as_posix()
    ja_rel = pair.ja_path.relative_to(root).as_posix()

    if not _has_counterpart_switcher(pair.en_path, pair.ja_path):
        errors.append(f"[switcher missing] {en_rel} lacks top language link to {ja_rel}")
    if not _has_counterpart_switcher(pair.ja_path, pair.en_path):
        errors.append(f"[switcher missing] {ja_rel} lacks top language link to {en_rel}")

    release_root = (root / "docs" / "release").resolve()
    for doc_path, doc_rel, doc_text in ((pair.en_path, en_rel, en_text), (pair.ja_path, ja_rel, ja_text)):
        for target in _extract_relative_links(doc_text):
            resolved = (doc_path.parent / target).resolve()
            # EN: Source files cited by old records may be gone, but links to documentation must stay valid.
            # JA: 過去の記録が参照するソースは消えていてもよいが、文書へのリンクは有効でなければならない。
            if (
                pair.is_historical_snapshot
                and not resolved.is_relative_to(release_root)
                and resolved.suffix != ".md"
            ):
                continue
            if not resolved.exists():
                errors.append(f"[broken link] {doc_rel} -> {target}")

    if strict:
        m_en = _measure_markdown(en_text)
        m_ja = _measure_markdown(ja_text)
        if m_en.h1_count != 1:
            errors.append(f"[structure h1] {en_rel} has {m_en.h1_count} H1 headings (expected 1)")
        if m_ja.h1_count != 1:
            errors.append(f"[structure h1] {ja_rel} has {m_ja.h1_count} H1 headings (expected 1)")
        if m_en.h2_count != m_ja.h2_count:
            errors.append(
                f"[structure h2] {en_rel} ({m_en.h2_count} H2) != {ja_rel} ({m_ja.h2_count} H2)"
            )
        if m_en.fence_count != m_ja.fence_count:
            errors.append(
                f"[structure code blocks] {en_rel} ({m_en.fence_count}) != {ja_rel} ({m_ja.fence_count})"
            )

    return errors


def _counterpart_for_rel(root: Path, rel_posix: str) -> str | None:
    """
    EN: Resolve the expected bilingual counterpart relative path for a changed Markdown file, if paired.
    JA: 変更された Markdown 相対パスが対訳対象である場合、対となる相手側ファイルの相対パスを返す。
    """
    cleaned = rel_posix.strip("/")
    if not cleaned.endswith(".md"):
        return None
    if cleaned.startswith("docs/en/"):
        return "docs/ja/" + cleaned[len("docs/en/") :]
    if cleaned.startswith("docs/ja/"):
        return "docs/en/" + cleaned[len("docs/ja/") :]
    if cleaned.endswith(".ja.md"):
        return cleaned[:-6] + ".md"
    candidate_ja = cleaned[:-3] + ".ja.md"
    if (root / candidate_ja).exists():
        return candidate_ja
    return None


def _check_one_sided_diff(
    root: Path,
    changed_files: list[str],
    commit_msg: str = "",
) -> list[str]:
    """
    EN: Fail when one side of an active bilingual document pair changed without its counterpart.
    JA: バイリンガル対訳文書の片側のみが変更され対訳側が未更新の場合にエラーを報告する。
    """
    if "[docs-sync-exempt]" in commit_msg:
        return []
    changed_set = {f.strip().lstrip("./") for f in changed_files if f.strip()}
    errors: list[str] = []
    for rel in sorted(changed_set):
        partner = _counterpart_for_rel(root, rel)
        if partner and partner not in changed_set:
            if (root / rel).exists() or (root / partner).exists():
                errors.append(
                    f"[one-sided diff] {rel} was modified without updating counterpart {partner} "
                    "(include both or mark commit '[docs-sync-exempt]')"
                )
    return errors


def _collect_git_diff(root: Path, base_ref: str) -> tuple[list[str], str]:
    """
    EN: Collect changed file paths since base_ref and the latest commit message via git CLI.
    JA: git CLI を用いて base_ref からの変更ファイル一覧および最新コミットメッセージを取得する。
    """
    diff_range = f"{base_ref}...HEAD" if base_ref else "HEAD~1..HEAD"
    try:
        out = subprocess.check_output(
            ["git", "diff", "--name-only", diff_range],
            cwd=root,
            stderr=subprocess.STDOUT,
            text=True,
        )
        msg = subprocess.check_output(
            ["git", "log", "-1", "--pretty=%B"],
            cwd=root,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        return [line.strip() for line in out.splitlines() if line.strip()], msg
    except subprocess.CalledProcessError:
        return [], ""


def run_checks(
    root: Path,
    *,
    strict: bool = False,
    require_full_tree: bool = False,
    check_git_diff: bool = False,
    base_ref: str = "",
    diff_files: list[str] | None = None,
) -> tuple[list[str], int]:
    """
    EN: Run bilingual doc symmetry, link, structure, source-derived fact, and optional git diff parity validations.
    JA: バイリンガル文書の対称性、リンク、構造整合性、ソース由来の記載値、および任意の差分対称性検証を実行する。
    """
    pairs, errors = _discover_pairs(root, require_full_tree=require_full_tree)
    for pair in pairs:
        errors.extend(_validate_pair(pair, root, strict=strict))

    if require_full_tree:
        labels = [(p.en_path.relative_to(root).as_posix(), p.ja_path.relative_to(root).as_posix()) for p in pairs]
        try:
            errors.extend(check_index_rows(root, labels))
            errors.extend(check_doc_facts(root))
        except (OSError, ValueError, KeyError, AttributeError, IndexError, SyntaxError) as exc:
            errors.append(f"[doc fact] source layout changed; update scripts/doc_facts.py: {exc!r}")

    if check_git_diff:
        if diff_files is not None:
            changed, msg = diff_files, ""
        else:
            changed, msg = _collect_git_diff(root, base_ref)
        errors.extend(_check_one_sided_diff(root, changed, msg))

    return errors, len(pairs)


def main(argv: list[str] | None = None) -> int:
    """
    EN: CLI entrypoint verifying bilingual EN/JA documentation parity and link integrity.
    JA: 日英バイリンガル文書の対称性およびリンク整合性を検証する CLI エントリーポイント。
    """
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Verify SectorTail bilingual documentation sync.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Repository root directory to inspect.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Also verify H1/H2 heading and code-block count parity across EN/JA pairs.",
    )
    parser.add_argument(
        "--require-full-tree",
        action="store_true",
        help="Require all governed pairs on disk and verify source-derived facts stated in the documentation.",
    )
    parser.add_argument(
        "--check-git-diff",
        nargs="?",
        const="HEAD~1",
        default=None,
        help="Reject one-sided updates between an optional base git ref and HEAD.",
    )
    args = parser.parse_args(argv)

    root = args.root.resolve()
    errors, pair_count = run_checks(
        root,
        strict=args.strict,
        require_full_tree=args.require_full_tree,
        check_git_diff=args.check_git_diff is not None,
        base_ref=args.check_git_diff or "",
    )
    if errors:
        print(f"FAILED: {len(errors)} bilingual doc sync issue(s) found:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(f"[check_docs_sync] OK: Verified {pair_count} bilingual documentation pair(s) with 0 issues.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
