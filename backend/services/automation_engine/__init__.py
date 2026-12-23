# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: SectorTail automation engine (When / If / Then).
    This package stays import-free so request schemas can use its types without loading task handlers.
JA: SectorTail オートメーションエンジン（When / If / Then）。
    リクエストスキーマがタスクハンドラを読み込まずに型を利用できるよう、本ファイルでは何も import しない。

Modules:
  - models / definitions: Typed definitions and the catalog of events, conditions, and operators.
  - loader: Loading, server scoping, validation, and run-context availability.
  - event_matching / event_dispatcher: Event filters and one-run-per-occurrence dispatching (When).
  - condition_eval / runtime_resolver: State and recent-event condition evaluation (If).
  - task_executor / task_handler_*: Task pipeline and handlers (Then).
  - state_tracker / log_event_bridge / server_status_bridge: Event recording sources.
  - dry_run_simulator: Side-effect-free simulation.
"""
