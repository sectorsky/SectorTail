#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Page shown while SectorTail starts, before the web application itself can answer. It is one self-contained file:
    the logo is embedded, and the texts come from the same dictionaries as the application.
JA: Web アプリ本体が応答できるようになる前の、起動中の画面。1 つのファイルで完結させるためロゴを埋め込み、
    文言はアプリと同じ辞書から読み込む。
"""

from __future__ import annotations

import base64
import html
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parent.parent
_DEFAULT_LANG = "ja_JP"
_PHASES = ("starting", "building_frontend", "rebuilding_frontend", "restarting", "rolling_back", "health_check")
# EN: Used only when the dictionaries cannot be read. JA: 辞書を読み込めない場合だけ使う文言。
_FALLBACK_TEXTS = {
    "starting_title": "SectorTail",
    "starting_desc": "",
    "phase_starting": "Starting",
    "check_now_btn": "Reload",
    "recovery_attempt": "{count} / {max}",
}


@lru_cache(maxsize=1)
def load_logo_data_uri() -> str:
    """
    EN: Return the application logo as a data URI, or an empty string when the image is not available.
    JA: アプリのロゴをデータ URI で返す。画像がない場合は空文字を返す。
    """
    try:
        info = json.loads((_ROOT / "data" / "app-info.json").read_text(encoding="utf-8"))
        public = (_ROOT / "frontend" / "public").resolve()
        logo = (public / str(info["logo"]).lstrip("/")).resolve()
        if logo.suffix != ".svg" or not logo.is_relative_to(public):
            return ""
        return "data:image/svg+xml;base64," + base64.b64encode(logo.read_bytes()).decode("ascii")
    except (OSError, ValueError, KeyError):
        return ""


@lru_cache(maxsize=1)
def load_texts() -> dict[str, dict[str, str]]:
    """
    EN: Collect the startup texts of every installed language, including ones added by the user.
    JA: 利用者が追加したものを含む、すべての言語の起動画面の文言を集める。
    """
    keys = ("starting_title", "starting_desc", "check_now_btn", "recovery_attempt", *(f"phase_{p}" for p in _PHASES))
    texts: dict[str, dict[str, str]] = {}
    for path in sorted((_ROOT / "data" / "lang").glob("*.json")):
        try:
            section = json.loads(path.read_text(encoding="utf-8")).get("system_status")
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(section, dict):
            texts[path.stem] = {key: str(section[key]) for key in keys if key in section}
    return texts


def render_gate_html(status: dict[str, Any]) -> str:
    """
    EN: Render the waiting page. It reloads itself as soon as the application reports that it is ready.
    JA: 起動中の画面を生成する。アプリの準備ができると、自動で読み込み直す。
    """
    phase = str(status.get("phase") or "starting")
    retry_count = int(status.get("retry_count") or 0)
    max_retries = int(status.get("max_retries") or 3)
    version = html.escape(str(status.get("version") or ""))
    detail = html.escape(str(status.get("detail") or ""))

    texts = load_texts()
    english = {**_FALLBACK_TEXTS, **texts.get("en_US", {})}
    messages: dict[str, dict[str, str]] = {}
    for code, found in {"en_US": english, **texts}.items():
        merged = {**english, **found}
        messages[code] = {
            "title": merged["starting_title"],
            "desc": merged["starting_desc"],
            "phase": merged.get(f"phase_{phase}") or merged["phase_starting"],
            "button": merged["check_now_btn"],
            "retry": merged["recovery_attempt"].replace("{count}", str(retry_count)).replace("{max}", str(max_retries)),
        }
    first = {key: html.escape(value) for key, value in messages.get(_DEFAULT_LANG, messages["en_US"]).items()}
    # EN: "<" is escaped so that no text can end the script element. JA: 文言が script 要素を閉じないよう「<」を変換する。
    messages_json = json.dumps(messages, ensure_ascii=False).replace("<", "\\u003c")

    logo = load_logo_data_uri()
    logo_html = f'<img class="logo" src="{logo}" alt="">' if logo else ""
    retry_html = f'<p data-text="retry">{first["retry"]}</p>' if retry_count > 0 else ""
    detail_html = f'<p class="detail">{detail}</p>' if detail else ""

    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SectorTail</title>
<style>
  :root {{
    color-scheme: light dark;
    --bg: linear-gradient(135deg, #bde0fe 0%, #ffc8dd 100%);
    --card: linear-gradient(180deg, #ffffff 0%, #f6faff 100%);
    --border: rgba(189, 224, 254, 0.75);
    --text: #1f2937; --muted: #4b5563;
  }}
  html.dark {{
    --bg: linear-gradient(135deg, #2b2d42 0%, #3d3f5a 100%);
    --card: linear-gradient(180deg, #43455e 0%, #34364c 100%);
    --border: rgba(132, 193, 255, 0.25);
    --text: #f8fafc; --muted: #d1d5db;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 20px;
    font-family: "Nunito", "Hiragino Maru Gothic ProN", "Hiragino Sans", "Yu Gothic UI", system-ui, sans-serif;
    background: var(--bg); color: var(--text);
  }}
  .card {{
    width: 100%; max-width: 448px; border-radius: 28px; border: 1px solid var(--border);
    background: var(--card); box-shadow: 0 12px 36px rgba(100, 130, 180, 0.22);
    padding: 40px 28px; text-align: center;
  }}
  .logo {{ display: block; width: 80px; height: 80px; margin: 0 auto 20px; }}
  h1 {{ font-size: 24px; font-weight: 900; margin-bottom: 8px; word-break: auto-phrase; }}
  p {{ font-size: 15px; line-height: 1.6; color: var(--muted); margin-bottom: 6px; }}
  .phase {{ color: var(--text); font-weight: 700; }}
  .detail {{ font-size: 13px; font-family: monospace; overflow-wrap: anywhere; }}
  .version {{ font-size: 13px; margin: 16px 0 0; }}
  .dots {{ display: flex; justify-content: center; gap: 8px; margin: 0 0 20px; }}
  .dots span {{
    width: 10px; height: 10px; border-radius: 50%; background: linear-gradient(135deg, #bde0fe, #ffc8dd);
    animation: pulse 1.2s infinite ease-in-out both;
  }}
  .dots span:nth-child(2) {{ animation-delay: 0.2s; }}
  .dots span:nth-child(3) {{ animation-delay: 0.4s; }}
  @keyframes pulse {{ 0%, 80%, 100% {{ opacity: 0.4; transform: scale(0.75); }} 40% {{ opacity: 1; transform: scale(1); }} }}
  @media (prefers-reduced-motion: reduce) {{ .dots span {{ animation: none; }} }}
  button {{
    min-height: 48px; margin-top: 18px; border: none; border-radius: 16px; padding: 12px 24px;
    font: inherit; font-size: 16px; font-weight: 700; cursor: pointer; color: #1f2937;
    background: linear-gradient(135deg, #bde0fe, #a0d4fc); box-shadow: 0 4px 14px rgba(0, 0, 0, 0.12);
  }}
</style>
</head>
<body>
  <main class="card">
    {logo_html}
    <div class="dots" aria-hidden="true"><span></span><span></span><span></span></div>
    <div role="status" aria-live="polite">
      <h1 data-text="title">{first["title"]}</h1>
      <p data-text="desc">{first["desc"]}</p>
      <p class="phase" data-text="phase">{first["phase"]}</p>
      {retry_html}{detail_html}
    </div>
    <button type="button" onclick="window.location.reload()" data-text="button">{first["button"]}</button>
    <p class="version">v{version}</p>
  </main>
<script>
  (function() {{
    var texts = {messages_json};
    try {{
      var theme = localStorage.getItem('theme');
      if (theme === 'dark' || (!theme && window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches)) {{
        document.documentElement.classList.add('dark');
      }}
      var wanted = String(localStorage.getItem('sector-tail-lang') || navigator.language || '').replace('-', '_');
      var short = wanted.split('_')[0].toLowerCase();
      var code = texts[wanted] ? wanted : Object.keys(texts).filter(function(key) {{ return key.toLowerCase().indexOf(short + '_') === 0; }})[0] || 'en_US';
      document.documentElement.lang = code.replace('_', '-');
      document.querySelectorAll('[data-text]').forEach(function(el) {{ el.textContent = texts[code][el.getAttribute('data-text')]; }});
    }} catch (e) {{}}
    setInterval(function() {{
      fetch('/api/system/health?_t=' + Date.now(), {{ cache: 'no-store' }})
        .then(function(r) {{ return r.ok ? r.json() : null; }})
        .then(function(d) {{ if (d && d.status === 'ok' && d.ready !== false) window.location.reload(); }})
        .catch(function() {{}});
    }}, 2000);
  }})();
</script>
</body>
</html>"""
