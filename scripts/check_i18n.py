#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Internationalization (i18n) parity, placeholder, fallback, and key reference verifier.
JA: 国際化（i18n）辞書の対称性・プレースホルダー・フォールバック・静的キー参照の検証スクリプト。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z0-9_]+)(?::[^}]*)?\}")
FRONTEND_T_CALL_RE = re.compile(r"""(?<![\w.])t\(\s*(['"])([a-zA-Z0-9_.-]+)\1\s*(?:,|\))""")
BACKEND_I18N_LITERAL_RE = re.compile(r"""(?<![fFrRbBuU])(['"])i18n:([a-zA-Z0-9_.-]+)(?:\?[^'"{}]*)?\1""")
BACKEND_I18N_FSTRING_QUERY_RE = re.compile(r"""[fF](['"])i18n:([a-zA-Z0-9_.-]+)\?""")


def _flatten_dict(data: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    """
    EN: Flatten nested translation dictionaries into dot-separated key paths.
    JA: ネストされた翻訳辞書をドット区切りのキーパスマップへ平坦化する。
    """
    flat: dict[str, Any] = {}
    for key, value in data.items():
        dotted = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(value, dict):
            flat.update(_flatten_dict(value, dotted))
        else:
            flat[dotted] = value
    return flat


def _find_keys_defined_twice(data: dict[str, Any]) -> list[str]:
    """
    EN: Find texts stored both nested and under a dotted key. Only one of the two is ever shown, so a correction made to
        the other one has no effect.
    JA: 入れ子のキーとドット付きのキーの両方に定義された文言を探す。画面に出るのは一方だけのため、もう一方を直しても
        反映されない。
    """
    seen: set[str] = set()
    twice: set[str] = set()

    def walk(node: dict[str, Any], prefix: str) -> None:
        for key, value in node.items():
            dotted = f"{prefix}.{key}" if prefix else str(key)
            if isinstance(value, dict):
                walk(value, dotted)
            elif dotted in seen:
                twice.add(dotted)
            else:
                seen.add(dotted)

    walk(data, "")
    return sorted(twice)


def _extract_placeholders(text: str) -> set[str]:
    """
    EN: Extract named format placeholders such as `{name}` or `{month:02d}` from a template string.
    JA: `{name}` や `{month:02d}` などのフォーマット用プレースホルダー変数名集合を抽出する。
    """
    return set(PLACEHOLDER_RE.findall(text))


class _JsObjectParser:
    """
    EN: Minimal recursive-descent parser extracting TypeScript/JavaScript object literals without Node.
    JA: Node.js に依存せず TypeScript/JavaScript のオブジェクトリテラルを解析する軽量パーサー。
    """

    def __init__(self, src: str, pos: int = 0) -> None:
        self.src = src
        self.n = len(src)
        self.pos = pos

    def _skip_ws_and_comments(self) -> None:
        while self.pos < self.n:
            ch = self.src[self.pos]
            if ch.isspace():
                self.pos += 1
            elif self.src.startswith("//", self.pos):
                nl = self.src.find("\n", self.pos)
                self.pos = self.n if nl == -1 else nl + 1
            elif self.src.startswith("/*", self.pos):
                end = self.src.find("*/", self.pos + 2)
                self.pos = self.n if end == -1 else end + 2
            else:
                break

    def _read_string(self) -> str:
        quote = self.src[self.pos]
        self.pos += 1
        chars: list[str] = []
        escapes = {"n": "\n", "r": "\r", "t": "\t", "\\": "\\", "'": "'", '"': '"', "`": "`"}
        while self.pos < self.n:
            ch = self.src[self.pos]
            self.pos += 1
            if ch == "\\" and self.pos < self.n:
                nxt = self.src[self.pos]
                self.pos += 1
                chars.append(escapes.get(nxt, nxt))
                continue
            if ch == quote:
                return "".join(chars)
            chars.append(ch)
        raise ValueError("Unterminated string literal in TypeScript fallback dictionary")

    def _read_key(self) -> str:
        self._skip_ws_and_comments()
        if self.pos >= self.n:
            raise ValueError("Unexpected end of input reading object key")
        ch = self.src[self.pos]
        if ch in ("'", '"', "`"):
            return self._read_string()
        start = self.pos
        while self.pos < self.n and (self.src[self.pos].isalnum() or self.src[self.pos] in ("_", "$", "-")):
            self.pos += 1
        if self.pos == start:
            raise ValueError(f"Expected object key at offset {self.pos}")
        return self.src[start : self.pos]

    def _read_value(self) -> Any:
        self._skip_ws_and_comments()
        if self.pos >= self.n:
            raise ValueError("Unexpected end of input reading value")
        ch = self.src[self.pos]
        if ch == "{":
            return self.parse_object()
        if ch == "[":
            return self._read_array()
        if ch in ("'", '"', "`"):
            return self._read_string()
        start = self.pos
        while self.pos < self.n and self.src[self.pos] not in (",", "}", "]"):
            if self.src.startswith("//", self.pos) or self.src.startswith("/*", self.pos):
                break
            self.pos += 1
        return self.src[start : self.pos].strip()

    def _read_array(self) -> list[Any]:
        assert self.src[self.pos] == "{" or self.src[self.pos] == "["
        self.pos += 1
        items: list[Any] = []
        while True:
            self._skip_ws_and_comments()
            if self.pos >= self.n or self.src[self.pos] == "]":
                if self.pos < self.n:
                    self.pos += 1
                return items
            items.append(self._read_value())
            self._skip_ws_and_comments()
            if self.pos < self.n and self.src[self.pos] == ",":
                self.pos += 1

    def parse_object(self) -> dict[str, Any]:
        """
        EN: Parse a `{ ... }` object literal starting at the current cursor position.
        JA: 現在位置の `{` から始まるオブジェクトリテラルを辞書へ解析する。
        """
        self._skip_ws_and_comments()
        if self.pos >= self.n or self.src[self.pos] != "{":
            raise ValueError(f"Expected '{{' at offset {self.pos}")
        self.pos += 1
        result: dict[str, Any] = {}
        while True:
            self._skip_ws_and_comments()
            if self.pos >= self.n:
                raise ValueError("Unterminated object literal in fallback dictionary")
            if self.src[self.pos] == "}":
                self.pos += 1
                return result
            key = self._read_key()
            self._skip_ws_and_comments()
            if self.pos >= self.n or self.src[self.pos] != ":":
                raise ValueError(f"Expected ':' after key {key!r} at offset {self.pos}")
            self.pos += 1
            result[key] = self._read_value()
            self._skip_ws_and_comments()
            if self.pos < self.n and self.src[self.pos] == ",":
                self.pos += 1


def _extract_named_object(ts_text: str, symbol: str) -> dict[str, Any]:
    """
    EN: Locate an exported TypeScript constant object by name and parse its object literal.
    JA: 指定されたエクスポート定数名のオブジェクトリテラル位置を特定して解析する。
    """
    pattern = re.compile(rf"export\s+const\s+{re.escape(symbol)}(?:\s*:[^=]+)?\s*=\s*\{{")
    match = pattern.search(ts_text)
    if not match:
        raise ValueError(f"Could not find exported object {symbol!r}")
    brace_pos = match.end() - 1
    return _JsObjectParser(ts_text, brace_pos).parse_object()


def _strip_ts_comments_preserving_strings(text: str) -> str:
    """
    EN: Blank line and block comments from TypeScript code while keeping string literals intact.
    JA: 文字列リテラルを破壊せずに TypeScript ソースから単行・ブロックコメントのみを除去する。
    """
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch in ("'", '"', "`"):
            quote = ch
            out.append(ch)
            i += 1
            while i < n:
                c = text[i]
                out.append(c)
                i += 1
                if c == "\\" and i < n:
                    out.append(text[i])
                    i += 1
                elif c == quote:
                    break
            continue
        if text.startswith("//", i):
            while i < n and text[i] != "\n":
                i += 1
            continue
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            if end == -1:
                break
            out.extend("\n" for c in text[i : end + 2] if c == "\n")
            i = end + 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _scan_frontend_static_keys(frontend_src: Path, valid_keys: set[str], root: Path) -> list[str]:
    """
    EN: Check static `t('...')` calls under frontend/src against loaded translation keys.
    JA: frontend/src 配下の静的 `t('...')` キー参照が翻訳辞書に存在するか検査する。
    """
    errors: list[str] = []
    if not frontend_src.is_dir():
        return errors
    for path in sorted(frontend_src.rglob("*")):
        if path.suffix not in (".ts", ".tsx"):
            continue
        if "__tests__" in path.parts:
            continue
        raw = path.read_text(encoding="utf-8", errors="replace")
        cleaned = _strip_ts_comments_preserving_strings(raw)
        for match in FRONTEND_T_CALL_RE.finditer(cleaned):
            key = match.group(2)
            if key not in valid_keys:
                rel = path.relative_to(root).as_posix()
                errors.append(f"[frontend static t()] missing i18n key {key!r} in {rel}")
    return sorted(set(errors))


DYNAMIC_T_TEMPLATE_RE = re.compile(r"\bt\s*\(\s*`([^`]*)`")
RAW_LAST_ERROR_JSX_RE = re.compile(r"\{\s*[a-zA-Z_][a-zA-Z0-9_?.]*\.last_error\s*\}")
RAW_LAST_ERROR_TOAST_RE = re.compile(r"\btoast(?:\.(?:error|success))?\(\s*[a-zA-Z_][a-zA-Z0-9_?.]*\.last_error\b")
EXTRACT_ERR_CALL_RE = re.compile(r"\bextractErrorMessage\s*\(")


def _count_call_arguments(text: str, open_paren_idx: int) -> int:
    """
    EN: Count top-level comma-separated arguments inside a balanced function call expression.
    JA: 括弧・文字列リテラルを考慮しながら関数呼び出しの最上位引数の個数を数える。
    """
    n = len(text)
    paren_depth = 0
    bracket_depth = 0
    brace_depth = 0
    in_quote: str | None = None
    arg_count = 1
    has_non_ws = False
    i = open_paren_idx

    while i < n:
        ch = text[i]
        if in_quote is not None:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == in_quote:
                in_quote = None
            i += 1
            continue

        if ch in ("'", '"', "`"):
            in_quote = ch
            has_non_ws = True
        elif ch == "(":
            paren_depth += 1
            if paren_depth > 1:
                has_non_ws = True
        elif ch == ")":
            paren_depth -= 1
            if paren_depth == 0:
                return arg_count if has_non_ws else 0
            has_non_ws = True
        elif ch == "[":
            bracket_depth += 1
            has_non_ws = True
        elif ch == "]":
            bracket_depth = max(0, bracket_depth - 1)
            has_non_ws = True
        elif ch == "{":
            brace_depth += 1
            has_non_ws = True
        elif ch == "}":
            brace_depth = max(0, brace_depth - 1)
            has_non_ws = True
        elif ch == "," and paren_depth == 1 and bracket_depth == 0 and brace_depth == 0:
            arg_count += 1
        elif not ch.isspace() and paren_depth >= 1:
            has_non_ws = True
        i += 1
    return arg_count


def _scan_frontend_extract_error_t_arg(src_dir: Path, root: Path) -> list[str]:
    """
    EN: Verify every UI call to extractErrorMessage passes the third translator argument `t`.
    JA: フロントエンド上の extractErrorMessage 呼び出しが第3引数の翻訳関数 `t` を渡しているか検査する。
    """
    errors: list[str] = []
    if not src_dir.is_dir():
        return errors
    for path in sorted(src_dir.rglob("*.ts*")):
        if "__tests__" in path.parts:
            continue
        rel = path.relative_to(root).as_posix()
        if rel == "frontend/src/lib/utils.ts":
            continue
        raw = path.read_text(encoding="utf-8", errors="replace")
        cleaned = _strip_ts_comments_preserving_strings(raw)
        for match in EXTRACT_ERR_CALL_RE.finditer(cleaned):
            # Ignore function definitions and imports when scanning invocations.
            prefix = cleaned[max(0, match.start() - 20):match.start()]
            if "function " in prefix or "import " in prefix:
                continue
            open_idx = match.end() - 1
            if _count_call_arguments(cleaned, open_idx) < 3:
                line_no = cleaned[:match.start()].count("\n") + 1
                errors.append(
                    f"[frontend extractErrorMessage] missing 3rd translator arg `t` in {rel}:{line_no}"
                )
    return sorted(set(errors))


def _scan_frontend_raw_error_exposure(src_dir: Path, root: Path) -> list[str]:
    """
    EN: Flag direct JSX or toast rendering of `.last_error` values not wrapped with translateI18nText.
    JA: translateI18nText を通さず `.last_error` を JSX や toast へ直接描画する箇所を検出する。
    """
    errors: list[str] = []
    if not src_dir.is_dir():
        return errors
    for path in sorted(src_dir.rglob("*.ts*")):
        if "__tests__" in path.parts:
            continue
        rel = path.relative_to(root).as_posix()
        if rel == "frontend/src/lib/utils.ts" or rel.startswith("frontend/src/lib/api"):
            continue
        raw = path.read_text(encoding="utf-8", errors="replace")
        cleaned = _strip_ts_comments_preserving_strings(raw)
        for pat in (RAW_LAST_ERROR_JSX_RE, RAW_LAST_ERROR_TOAST_RE):
            for match in pat.finditer(cleaned):
                line_no = cleaned[:match.start()].count("\n") + 1
                errors.append(
                    f"[frontend raw error] direct .last_error rendering without translateI18nText in {rel}:{line_no}"
                )
    return sorted(set(errors))


def _scan_dynamic_key_templates(src_dir: Path, valid_keys: set[str], root: Path) -> list[str]:
    """
    EN: Ensure dynamic template literals passed to `t(...)` match at least one defined dictionary key.
    JA: `t(...)` に渡される動的テンプレート文字列が辞書内の実在キーに1件以上一致するか検査する。
    """
    errors: list[str] = []
    if not src_dir.is_dir() or not valid_keys:
        return errors
    interp_re = re.compile(r"\$\{[^}]+\}")
    for path in sorted(src_dir.rglob("*.ts*")):
        if "__tests__" in path.parts:
            continue
        rel = path.relative_to(root).as_posix()
        raw = path.read_text(encoding="utf-8", errors="replace")
        cleaned = _strip_ts_comments_preserving_strings(raw)
        for match in DYNAMIC_T_TEMPLATE_RE.finditer(cleaned):
            tmpl = match.group(1)
            if "${" not in tmpl:
                continue
            parts = interp_re.split(tmpl)
            regex_src = "^" + "[A-Za-z0-9_.-]+".join(re.escape(p) for p in parts) + "$"
            compiled = re.compile(regex_src)
            if not any(compiled.match(k) for k in valid_keys):
                line_no = cleaned[:match.start()].count("\n") + 1
                errors.append(
                    f"[frontend dynamic i18n] template `{tmpl}` matches 0 keys in {rel}:{line_no}"
                )
    return sorted(set(errors))


def _scan_backend_static_keys(backend_dir: Path, valid_keys: set[str], root: Path) -> list[str]:
    """
    EN: Check static `i18n:<key>` strings under backend/ (excluding tests) against loaded translation keys.
    JA: backend/（tests 除外）配下の静的 `i18n:<key>` 参照が翻訳辞書に存在するか検査する。
    """
    errors: list[str] = []
    if not backend_dir.is_dir():
        return errors
    for path in sorted(backend_dir.rglob("*.py")):
        if "tests" in path.parts:
            continue
        raw = path.read_text(encoding="utf-8", errors="replace")
        rel = path.relative_to(root).as_posix()
        for pat in (BACKEND_I18N_LITERAL_RE, BACKEND_I18N_FSTRING_QUERY_RE):
            for match in pat.finditer(raw):
                key = match.group(2)
                if key not in valid_keys:
                    errors.append(f"[backend i18n:] missing i18n key {key!r} in {rel}")
    return sorted(set(errors))


def run_checks(root: Path) -> tuple[list[str], dict[str, int]]:
    """
    EN: Execute all i18n parity, placeholder, fallback, and code reference validations under root.
    JA: 指定ルート配下の全 i18n 辞書対称性・プレースホルダー・フォールバック・静的キー参照検査を実行する。
    """
    errors: list[str] = []
    en_path = root / "data" / "lang" / "en_US.json"
    ja_path = root / "data" / "lang" / "ja_JP.json"

    for lang_file in (en_path, ja_path):
        if not lang_file.is_file():
            errors.append(f"Missing language dictionary: {lang_file.relative_to(root).as_posix()}")

    if errors:
        return errors, {"en_keys": 0, "ja_keys": 0, "fallback_keys": 0}

    en_data = json.loads(en_path.read_text(encoding="utf-8-sig"))
    ja_data = json.loads(ja_path.read_text(encoding="utf-8-sig"))
    for lang_file, data in ((en_path, en_data), (ja_path, ja_data)):
        for key in _find_keys_defined_twice(data):
            errors.append(f"[dict duplicate] key {key!r} is defined twice in {lang_file.name}")

    en_flat = _flatten_dict(en_data)
    ja_flat = _flatten_dict(ja_data)

    en_keys = set(en_flat.keys())
    ja_keys = set(ja_flat.keys())

    for missing in sorted(en_keys - ja_keys):
        errors.append(f"[dict parity] key {missing!r} exists in en_US.json but is missing in ja_JP.json")
    for missing in sorted(ja_keys - en_keys):
        errors.append(f"[dict parity] key {missing!r} exists in ja_JP.json but is missing in en_US.json")

    for key in sorted(en_keys & ja_keys):
        en_val = en_flat[key]
        ja_val = ja_flat[key]
        if isinstance(en_val, str) and isinstance(ja_val, str):
            en_blank = not en_val.strip()
            ja_blank = not ja_val.strip()
            if en_blank != ja_blank:
                empty_side = "en_US.json" if en_blank else "ja_JP.json"
                errors.append(f"[dict empty] asymmetric empty value in {empty_side} for key {key!r}")
            en_ph = _extract_placeholders(en_val)
            ja_ph = _extract_placeholders(ja_val)
            if en_ph != ja_ph:
                errors.append(
                    f"[placeholder mismatch] key {key!r}: en_US={sorted(en_ph)} vs ja_JP={sorted(ja_ph)}"
                )

    fallback_keys_count = 0
    fallback_path = root / "frontend" / "src" / "contexts" / "i18nFallbacks.ts"
    if fallback_path.is_file():
        ts_text = fallback_path.read_text(encoding="utf-8")
        try:
            fb_ja = _flatten_dict(_extract_named_object(ts_text, "BUILTIN_FALLBACK_JA"))
            fb_en = _flatten_dict(_extract_named_object(ts_text, "BUILTIN_FALLBACK_EN"))
            fb_ja_keys = set(fb_ja.keys())
            fb_en_keys = set(fb_en.keys())
            fallback_keys_count = len(fb_ja_keys)
            for missing in sorted(fb_ja_keys - fb_en_keys):
                errors.append(
                    f"[fallback parity] key {missing!r} in BUILTIN_FALLBACK_JA is missing from BUILTIN_FALLBACK_EN"
                )
            for missing in sorted(fb_en_keys - fb_ja_keys):
                errors.append(
                    f"[fallback parity] key {missing!r} in BUILTIN_FALLBACK_EN is missing from BUILTIN_FALLBACK_JA"
                )
            for key in sorted(fb_ja_keys & fb_en_keys):
                jv, ev = fb_ja[key], fb_en[key]
                if isinstance(jv, str) and isinstance(ev, str):
                    jp, ep = _extract_placeholders(jv), _extract_placeholders(ev)
                    if jp != ep:
                        errors.append(
                            f"[fallback placeholder] key {key!r}: JA={sorted(jp)} vs EN={sorted(ep)}"
                        )
        except Exception as exc:  # noqa: BLE001
            errors.append(f"[fallback parse] failed to inspect i18nFallbacks.ts: {exc}")

    common_keys = en_keys & ja_keys
    src_dir = root / "frontend" / "src"
    errors.extend(_scan_frontend_static_keys(src_dir, common_keys, root))
    errors.extend(_scan_frontend_extract_error_t_arg(src_dir, root))
    errors.extend(_scan_frontend_raw_error_exposure(src_dir, root))
    errors.extend(_scan_dynamic_key_templates(src_dir, common_keys, root))
    errors.extend(_scan_backend_static_keys(root / "backend", common_keys, root))

    stats = {
        "en_keys": len(en_keys),
        "ja_keys": len(ja_keys),
        "fallback_keys": fallback_keys_count,
    }
    return errors, stats


def main(argv: list[str] | None = None) -> int:
    """
    EN: CLI entrypoint validating bilingual dictionaries, placeholders, fallbacks, and code references.
    JA: 日英辞書対称性、プレースホルダー、フォールバック辞書、静的キー参照を検証する CLI エントリーポイント。
    """
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Verify SectorTail i18n parity and references.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Repository root directory to inspect.",
    )
    args = parser.parse_args(argv)
    root = args.root.resolve()

    errors, stats = run_checks(root)
    if errors:
        print(f"FAILED: {len(errors)} i18n consistency error(s) detected:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(
        f"[check_i18n] OK: en_US={stats['en_keys']} keys, ja_JP={stats['ja_keys']} keys, "
        f"fallbacks={stats['fallback_keys']} paired keys, 0 missing static code references."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
