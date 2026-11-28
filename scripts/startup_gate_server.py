#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Temporary HTTP waiting server occupying the frontend port while starting, building, or recovering.
JA: アプリ起動・ビルド・再起動復旧の待機中にフロントエンドポートで「起動中・ヘルスチェック中」画面を配信する軽量待機サーバー。
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Optional

try:
    from scripts.startup_gate_template import render_gate_html
except ImportError:
    from startup_gate_template import render_gate_html


class _ReusableThreadingHTTPServer(ThreadingHTTPServer):
    """
    EN: Threading HTTP server configured with immediate socket address reuse across quick handoffs.
    JA: 本番フロントエンドプロセスへのポート引き継ぎを即座に行うためアドレス再利用を有効化した HTTP サーバー。
    """

    allow_reuse_address = True
    daemon_threads = True


class StartupGateServer:
    """
    EN: Lifecycle wrapper running the temporary startup waiting HTTP server on a background daemon thread.
    JA: 起動準備や自動復旧の待機画面を別スレッドで配信・制御する一時待機 HTTP サーバーラッパー。
    """

    def __init__(self, host: str = "127.0.0.1", port: int = 3000, version: str = "0.0.1") -> None:
        self.host = host
        self.port = port
        self.version = version
        self._lock = threading.Lock()
        self._state: dict[str, Any] = {
            "phase": "starting",
            "retry_count": 0,
            "max_retries": 3,
            "detail": "",
            "version": version,
        }
        self._server: Optional[_ReusableThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self.bound_port: Optional[int] = None

    def update_status(
        self,
        phase: str,
        *,
        retry_count: int = 0,
        max_retries: int = 3,
        detail: str = "",
    ) -> None:
        """
        EN: Update the live startup/recovery phase exposed via HTML and health endpoints.
        JA: HTML 画面およびヘルス JSON へ反映する現在フェーズとリトライ状態を更新します。
        """
        with self._lock:
            self._state["phase"] = phase
            self._state["retry_count"] = retry_count
            self._state["max_retries"] = max_retries
            self._state["detail"] = detail

    def snapshot(self) -> dict[str, Any]:
        """
        EN: Return a thread-safe copy of the current gate server state.
        JA: 現在の待機サーバー状態のスレッドセーフなコピーを返します。
        """
        with self._lock:
            return dict(self._state)

    def start(self) -> bool:
        """
        EN: Bind the target port and begin serving waiting responses in a background thread.
        JA: 対象ポートをバインドしてバックグラウンドスレッドで待機応答を開始します。
        """
        if self._server is not None:
            return True
        parent = self

        class _GateHandler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                return

            def _send(self, code: int, content_type: str, body: bytes) -> None:
                self.send_response(code)
                self.send_header("Content-Type", content_type)
                self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)

            def do_HEAD(self) -> None:  # noqa: N802
                self.do_GET()

            def do_GET(self) -> None:  # noqa: N802
                clean_path = self.path.split("?", 1)[0]
                snap = parent.snapshot()
                if clean_path in ("/api/system/health", "/api/system/health/", "/api/health", "/api/health/"):
                    payload = json.dumps(
                        {
                            "status": "starting",
                            "ready": False,
                            "phase": snap["phase"],
                            "retry_count": snap["retry_count"],
                            "max_retries": snap["max_retries"],
                            "detail": snap["detail"],
                            "version": snap["version"],
                            "checks": {"database": "starting", "services": "starting"},
                        }
                    ).encode("utf-8")
                    self._send(200, "application/json; charset=utf-8", payload)
                    return
                if clean_path.startswith("/api/"):
                    payload = json.dumps({"detail": "Service is starting", "status": "starting"}).encode("utf-8")
                    self._send(503, "application/json; charset=utf-8", payload)
                    return
                html_bytes = render_gate_html(snap).encode("utf-8")
                self._send(200, "text/html; charset=utf-8", html_bytes)

        try:
            self._server = _ReusableThreadingHTTPServer((self.host, self.port), _GateHandler)
            self.bound_port = int(self._server.server_address[1])
            self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
            self._thread.start()
            return True
        except OSError:
            self._server = None
            self.bound_port = None
            return False

    def stop(self) -> None:
        """
        EN: Shut down the waiting server immediately so Next.js can bind the same port.
        JA: Next.js 本番サーバーがポートを引き継げるよう待機サーバーを即時停止・解放します。
        """
        if self._server is not None:
            try:
                self._server.shutdown()
                self._server.server_close()
            except Exception:  # noqa: BLE001
                pass
            self._server = None
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
        self.bound_port = None
