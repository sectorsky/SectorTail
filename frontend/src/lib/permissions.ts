// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Permission constants, role hierarchies, scope checks, and UI visibility helpers.
 * JA: パーミッション定数、ロール階層、サーバースコープ検証、およびUI表示制御ヘルパー。
 */

export const PERM = {
  /**
 * EN: View server instances, status summaries, icons, and launch command previews.
 * JA: サーバー一覧、詳細、アイコン、および起動コマンドプレビューの閲覧権限。
 */
  SERVER_READ: 'server.read',
  /**
 * EN: Create or import new Minecraft server instances.
 * JA: 新規サーバー作成およびアーカイブインポート権限。
 */
  SERVER_CREATE: 'server.create',
  /**
 * EN: Update server properties, settings, EULA agreement, and jar runtime re-downloads.
 * JA: サーバー設定更新、EULA同意、およびJAR再ダウンロード権限。
 */
  SERVER_UPDATE: 'server.update',
  /** サーバーの削除 */
  SERVER_DELETE: 'server.delete',
  /**
 * EN: Query server running status.
 * JA: サーバー稼働状態の参照 (ステータス API)。
 */
  LIFECYCLE_READ: 'server.lifecycle.read',
  /** サーバーの起動 */
  LIFECYCLE_START: 'server.lifecycle.start',
  /** サーバーの停止 */
  LIFECYCLE_STOP: 'server.lifecycle.stop',
  /** サーバーの再起動 */
  //  ブロードキャスト (say) は server.console.write 権限に移設済み
  LIFECYCLE_RESTART: 'server.lifecycle.restart',
  /** サーバーの強制停止 */
  LIFECYCLE_FORCE_STOP: 'server.lifecycle.force_stop',

  // ──  サーバー機能単位の詳細権限 ─────────────────────
  /**
 * EN: View console process logs.
 * JA: コンソール (ログ) の閲覧。
 */
  CONSOLE_READ: 'server.console.read',
  /**
 * EN: Send console commands and clear logs.
 * JA: コンソールへのコマンド送信 / ログクリア。
 */
  CONSOLE_WRITE: 'server.console.write',
  /**
 * EN: Browse and download server files.
 * JA: ファイルの閲覧 / ダウンロード。
 */
  FILE_READ: 'server.file.read',
  /**
 * EN: File editing, uploading, copying, moving, archiving, and extraction.
 * JA: ファイルの作成 / 編集 / アップロード / 移動 / コピー / 圧縮 / 展開。
 */
  FILE_WRITE: 'server.file.write',
  /** ファイルの削除 */
  FILE_DELETE: 'server.file.delete',
  /**
 * EN: View backup history and download archive files.
 * JA: バックアップ履歴の閲覧 / ダウンロード。
 */
  BACKUP_READ: 'server.backup.read',
  /**
 * EN: Execute backup jobs, manage profiles, and upload archives.
 * JA: バックアップの実行 / プロファイル管理 / アップロード。
 */
  BACKUP_CREATE: 'server.backup.create',
  /**
 * EN: Delete backup archives and backup profiles.
 * JA: バックアップ / プロファイルの削除。
 */
  BACKUP_DELETE: 'server.backup.delete',
  /** バックアップのリストア */
  BACKUP_RESTORE: 'server.backup.restore',
  /** オートメーションの閲覧 */
  AUTOMATION_READ: 'server.automation.read',
  /**
 * EN: Create, edit, delete, and toggle automation profiles.
 * JA: オートメーションの作成 / 編集 / 削除 / 有効切替。
 */
  AUTOMATION_WRITE: 'server.automation.write',
  /** オートメーションの即時実行 */
  AUTOMATION_EXECUTE: 'server.automation.execute',
  /**
 * EN: View player records (online presence, whitelist, and ban lists).
 * JA: プレイヤー情報 (オンライン / WL / BAN リスト) の閲覧。
 */
  PLAYER_READ: 'server.player.read',
  /** プレイヤーのキック */
  PLAYER_KICK: 'server.player.kick',
  /**
 * EN: Ban or unban players.
 * JA: プレイヤーの BAN / BAN 解除。
 */
  PLAYER_BAN: 'server.player.ban',
  /** OP 付与 / 剥奪 */
  PLAYER_OP: 'server.player.op',
  /** ホワイトリスト編集 */
  PLAYER_WHITELIST: 'server.player.whitelist',
  /** サーバー設定の閲覧 */
  SERVER_SETTINGS_READ: 'server.settings.read',
  /** サーバー設定の変更 */
  SERVER_SETTINGS_WRITE: 'server.settings.write',
  /**
 * EN: View performance metrics and analytics.
 * JA: メトリクス (分析) の閲覧。
 */
  SERVER_METRICS_READ: 'server.metrics.read',
  /**
 * EN: Compare telemetry across multiple servers.
 * JA: 複数サーバー間のメトリクス比較。
 */
  SERVER_METRICS_COMPARE: 'server.metrics.compare',
  /**
 * EN: Export telemetry metrics.
 * JA: メトリクスのエクスポート。
 */
  SERVER_METRICS_EXPORT: 'server.metrics.export',
  /**
 * EN: Record telemetry marker events.
 * JA: メトリクス変更イベントの記録。
 */
  SERVER_METRICS_WRITE: 'server.metrics.write',
  /**  サーバー単位の Discord Bot 連携の設定 / テスト送信 */
  DISCORD_MANAGE: 'server.discord.manage',

  // ── アラート運用権限 / Alert Operation Permissions ──────────────────
  /** アラート運用画面の表示 */
  MENU_ALERTS_READ: 'menu.alerts.read',
  /** アラートルールの閲覧 */
  ALERT_RULE_READ: 'alert.rule.read',
  /**
 * EN: Create, edit, and toggle alert rules.
 * JA: アラートルールの作成 / 編集 / 有効化 / 無効化。
 */
  ALERT_RULE_WRITE: 'alert.rule.write',
  /** インシデント履歴の閲覧 */
  ALERT_INCIDENT_READ: 'alert.incident.read',
  /**
 * EN: Update incident statuses and append comments.
 * JA: インシデントの状態更新 / コメント。
 */
  ALERT_INCIDENT_UPDATE: 'alert.incident.update',
  /**
 * EN: Execute approved auto-remediation actions including server restarts.
 * JA: 承認済み自動対応の実行 (再起動を含む。サーバースコープ評価)。
 */
  ALERT_ACTION_EXECUTE: 'alert.action.execute',
  /** 自動対応の承認 */
  ALERT_ACTION_APPROVE: 'alert.action.approve',

  // ──  メニュー (画面) 単位の表示権限 ──────────────────
  MENU_DASHBOARD_READ: 'menu.dashboard.read',
  MENU_SERVERS_READ: 'menu.servers.read',
  MENU_METRICS_READ: 'menu.metrics.read',
  MENU_MODS_READ: 'menu.mods.read',
  MENU_FILES_READ: 'menu.files.read',
  MENU_NOTIFICATIONS_READ: 'menu.notifications.read',
  MENU_AUDIT_READ: 'menu.audit.read',
  MENU_AUTOMATION_READ: 'menu.automation.read',
  MENU_SETTINGS_READ: 'menu.settings.read',
  /**
 * EN: Update system-wide configuration settings.
 * JA: 全体設定の変更 (更新 API 用)。
 */
  MENU_SETTINGS_WRITE: 'menu.settings.write',
} as const

export type ServerPermissionKey = (typeof PERM)[keyof typeof PERM]

/**
 * EN: Server-scoped permission keys evaluated per `(role, server)` scope.
 *   Non-scoped keys (`menu.*`, `user.*`, `role.*`, `server.create`, etc.) are OR-evaluated globally.
 *   Keep 1:1 parity with `SERVER_SCOPED_PERMISSION_KEYS` in `backend/services/permission_service.py`.
 * JA: サーバー依存 permission key 一覧。ロールごとの「アクセス可能なサーバー」範囲内で評価される。
 *   それ以外のキーはロール間 OR で評価され、画面では「サーバー関連権限」「その他の権限」の 2 セクションに分けて表示する。
 *   `backend/services/permission_service.py` の `SERVER_SCOPED_PERMISSION_KEYS` と 1:1 対応を維持する。
 */
export const SERVER_SCOPED_PERMISSION_KEYS: ReadonlySet<string> = new Set([
  'server.read',
  'server.update',
  'server.delete',
  'server.lifecycle.read',
  'server.lifecycle.start',
  'server.lifecycle.stop',
  'server.lifecycle.restart',
  'server.lifecycle.force_stop',
  'server.console.read',
  'server.console.write',
  'server.file.read',
  'server.file.write',
  'server.file.delete',
  'server.backup.read',
  'server.backup.create',
  'server.backup.delete',
  'server.backup.restore',
  'server.automation.read',
  'server.automation.write',
  'server.automation.execute',
  'server.player.read',
  'server.player.kick',
  'server.player.ban',
  'server.player.op',
  'server.player.whitelist',
  'server.settings.read',
  'server.settings.write',
  'server.metrics.read',
  'server.metrics.compare',
  'server.metrics.export',
  'server.metrics.write',
  //  バックエンド permission_service.SERVER_SCOPED_PERMISSION_KEYS と 1:1 対応
  'server.discord.manage',
  // EN: Executing or approving automatic alert actions is evaluated per target server.
  // JA: アラート自動対応の承認・実行は対象サーバー単位で評価する。
  'alert.action.execute',
  'alert.action.approve',
])

/** 指定 permission key がサーバー依存 (スコープ評価対象) かを判定する。 */
export function isServerScopedPermission(key: string): boolean {
  return SERVER_SCOPED_PERMISSION_KEYS.has(key)
}

/**
 * サーバー ID がユーザーのスコープに含まれるかを判定する。
 *
 * @param allowed  /auth/me の server_scope_allowed。
 *                 undefined = 未取得 (fail-safe で false) /
 *                 null      = 全サーバー許可 /
 *                 string[]  = 許可されたサーバー ID 一覧 (空 = アクセスなし)
 * @param serverId 判定対象のサーバー ID
 */
export function isServerInScope(
  allowed: string[] | null | undefined,
  serverId: string,
): boolean {
  if (allowed === null) return true
  if (!allowed) return false
  return allowed.includes(serverId)
}
