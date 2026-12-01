#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Self-contained bilingual pastel HTML template renderer for the startup waiting server.
JA: 起動待機サーバーが Next.js 起動前に単体配信する日英対応のゆめかわ調パステル起動待機画面 HTML レンダラー。
"""

from __future__ import annotations

import html
from typing import Any

_PHASE_LABELS_JA: dict[str, str] = {
    "starting": "アプリケーションを起動しています...",
    "building_frontend": "Web UI をビルドしています...",
    "rebuilding_frontend": "フロントエンドを再ビルドして復旧しています...",
    "restarting": "ヘルスチェックに基づきサービスを再起動しています...",
    "rolling_back": "直前の安定バージョンへ自動ロールバックしています...",
    "health_check": "バックエンドとデータベースのヘルスチェックを実行しています...",
}

_PHASE_LABELS_EN: dict[str, str] = {
    "starting": "Starting application services...",
    "building_frontend": "Building Web UI production bundle...",
    "rebuilding_frontend": "Rebuilding frontend bundle for recovery...",
    "restarting": "Restarting services after health check failure...",
    "rolling_back": "Automatically rolling back to the previous stable version...",
    "health_check": "Running startup health checks for backend and database...",
}


def render_gate_html(status: dict[str, Any]) -> str:
    """
    EN: Render a standalone yumekawa-styled pastel startup/health-check waiting page with auto-polling reload.
    JA: 2 秒間隔の自動復帰ポーリングと手動再確認ボタンを備えた自己完結型のゆめかわ調パステル起動待機 HTML を生成します。
    """
    phase = str(status.get("phase") or "starting")
    retry_count = int(status.get("retry_count") or 0)
    max_retries = int(status.get("max_retries") or 3)
    version = html.escape(str(status.get("version") or "0.0.1"))
    detail = html.escape(str(status.get("detail") or ""))
    ja_msg = html.escape(_PHASE_LABELS_JA.get(phase, _PHASE_LABELS_JA["starting"]))
    en_msg = html.escape(_PHASE_LABELS_EN.get(phase, _PHASE_LABELS_EN["starting"]))
    retry_html = (
        f'<div class="pill" data-ja="自動復旧リトライ: {retry_count} / {max_retries}" '
        f'data-en="Recovery attempt: {retry_count} / {max_retries}">自動復旧リトライ: {retry_count} / {max_retries}</div>'
        if retry_count > 0
        else ""
    )
    detail_html = f'<p class="detail">{detail}</p>' if detail else ""

    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SectorTail v{version}</title>
<style>
  :root {{
    color-scheme: light dark;
    --bg: linear-gradient(135deg, #bde0fe 0%, #ffc8dd 100%);
    --card: linear-gradient(180deg, #ffffff 0%, #f6faff 100%);
    --border: rgba(189, 224, 254, 0.75);
    --text: #1f2937; --muted: #6b7280;
    --accent: linear-gradient(135deg, #bde0fe, #a0d4fc);
    --btn-text: #1f2937; --pill-bg: rgba(189, 224, 254, 0.28);
  }}
  html.dark {{
    --bg: linear-gradient(135deg, #2b2d42 0%, #3d3f5a 100%);
    --card: linear-gradient(180deg, #43455e 0%, #34364c 100%);
    --border: rgba(132, 193, 255, 0.25);
    --text: #f8fafc; --muted: #cbd5e1;
    --accent: linear-gradient(135deg, #85c1ff, #6aafff);
    --btn-text: #0f172a; --pill-bg: rgba(133, 193, 255, 0.16);
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 20px;
    font-family: "Nunito", "Hiragino Sans", "Yu Gothic UI", system-ui, sans-serif;
    background: var(--bg); color: var(--text);
  }}
  .card {{
    width: 100%; max-width: 460px; border-radius: 28px; border: 1px solid var(--border);
    background: var(--card); box-shadow: 0 12px 36px rgba(100, 130, 180, 0.22);
    padding: 36px 28px; text-align: center;
  }}
  .emblem {{
    width: 72px; height: 72px; margin: 0 auto 18px; border-radius: 22px;
    background: var(--pill-bg); border: 1px solid var(--border);
    display: flex; align-items: center; justify-content: center;
    animation: float 2.4s ease-in-out infinite;
  }}
  @keyframes float {{ 0%, 100% {{ transform: translateY(0); }} 50% {{ transform: translateY(-6px); }} }}
  .badge {{
    display: inline-block; padding: 5px 14px; border-radius: 999px; font-size: 12px;
    font-weight: 800; background: var(--pill-bg); border: 1px solid var(--border); margin-bottom: 12px;
  }}
  h1 {{ font-size: 22px; font-weight: 900; margin-bottom: 10px; }}
  p {{ font-size: 14px; line-height: 1.65; color: var(--muted); font-weight: 600; margin-bottom: 14px; }}
  .pill {{
    display: inline-block; padding: 6px 12px; border-radius: 12px;
    font-size: 12px; font-weight: 700; background: var(--pill-bg); margin-bottom: 16px;
  }}
  .detail {{ font-size: 12px; font-family: monospace; opacity: 0.85; }}
  .dots {{ display: inline-flex; gap: 6px; margin: 4px auto 20px; }}
  .dots span {{
    width: 8px; height: 8px; border-radius: 50%; background: #ff9ebb;
    animation: pulse 1.2s infinite ease-in-out both;
  }}
  .dots span:nth-child(2) {{ background: #8ecae6; animation-delay: 0.2s; }}
  .dots span:nth-child(3) {{ background: #b392e0; animation-delay: 0.4s; }}
  @keyframes pulse {{ 0%, 80%, 100% {{ opacity: 0.35; transform: scale(0.75); }} 40% {{ opacity: 1; transform: scale(1); }} }}
  button {{
    border: none; border-radius: 16px; padding: 12px 22px; font-size: 14px; font-weight: 800;
    cursor: pointer; background: var(--accent); color: var(--btn-text);
    box-shadow: 0 4px 14px rgba(0, 0, 0, 0.12);
  }}
</style>
</head>
<body>
  <main class="card" role="status" aria-live="polite">
    <div class="emblem" aria-hidden="true">
      <svg width="42" height="42" viewBox="0 0 24 24" fill="none">
        <defs><linearGradient id="st-g" x1="0" y1="0" x2="24" y2="24" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#8ecae6"/><stop offset="100%" stop-color="#ff9ebb"/>
        </linearGradient></defs>
        <path d="M12 2.8l2.5 5.4 5.9.8-4.3 4.1 1.1 5.9L12 16.2 6.8 19l1.1-5.9-4.3-4.1 5.9-.8z" fill="url(#st-g)"/>
      </svg>
    </div>
    <div class="badge" data-ja="起動・ヘルスチェック中 (v{version})" data-en="Starting & Health Check (v{version})">起動・ヘルスチェック中 (v{version})</div>
    <h1 data-ja="SectorTail を起動しています" data-en="Starting SectorTail">SectorTail を起動しています</h1>
    <p id="phase-msg" data-ja="{ja_msg}" data-en="{en_msg}">{ja_msg}</p>
    {retry_html}{detail_html}
    <div class="dots" aria-hidden="true"><span></span><span></span><span></span></div>
    <div><button type="button" onclick="window.location.reload()" data-ja="今すぐ再確認" data-en="Check Now">今すぐ再確認</button></div>
  </main>
<script>
  (function() {{
    try {{
      var t = localStorage.getItem('theme');
      if (t === 'dark' || (!t && window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches)) {{
        document.documentElement.classList.add('dark');
      }}
      var stored = localStorage.getItem('sector-tail-lang') || (navigator.language || 'ja');
      if (String(stored).toLowerCase().indexOf('en') === 0) {{
        document.documentElement.lang = 'en';
        document.querySelectorAll('[data-en]').forEach(function(el) {{ el.textContent = el.getAttribute('data-en'); }});
      }}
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
