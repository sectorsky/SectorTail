/**
 * サーバー権限 (permission key) 定数とスコープ判定ヘルパー。
 *
 * [今回拡張: サーバー機能単位の詳細権限制御]
 *   - server.console.* / server.file.* / server.backup.* / server.scheduler.* /
 *     server.player.* / server.settings.* の機能単位キーを追加。
 *   - menu.* (サイドメニュー / 画面の表示権限) を追加。
 *
 * バックエンド backend/services/permission_service.py の INITIAL_PERMISSIONS と
 * 1:1 で対応する。キーを直書きせず本ファイルの定数経由で参照することで、
 * フロント側の UI 制御とバックエンドの API 認可の対応関係を明確にする。
 *
 * なお UI 制御はあくまで見た目の話であり、最終的な強制は
 * バックエンド (require_permission / require_server_permission) が行う。
 */

export const PERM = {
  /** サーバーの閲覧 (一覧/詳細/アイコン/起動コマンドプレビュー) */
  SERVER_READ: 'server.read',
  /** サーバーの新規作成 / インポート */
  SERVER_CREATE: 'server.create',
  /** サーバー設定の更新 (EULA 同意 / JAR 再ダウンロード含む) */
  SERVER_UPDATE: 'server.update',
  /** サーバーの削除 */
  SERVER_DELETE: 'server.delete',
  /** サーバー稼働状態の参照 (ステータス API) */
  LIFECYCLE_READ: 'server.lifecycle.read',
  /** サーバーの起動 */
  LIFECYCLE_START: 'server.lifecycle.start',
  /** サーバーの停止 */
  LIFECYCLE_STOP: 'server.lifecycle.stop',
  /** サーバーの再起動 */
  // [F-018] ブロードキャスト (say) は server.console.write 権限に移設済み
  LIFECYCLE_RESTART: 'server.lifecycle.restart',
  /** サーバーの強制停止 */
  LIFECYCLE_FORCE_STOP: 'server.lifecycle.force_stop',

  // ── [今回追加] サーバー機能単位の詳細権限 ─────────────────────
  /** コンソール (ログ) の閲覧 */
  CONSOLE_READ: 'server.console.read',
  /** コンソールへのコマンド送信 / ログクリア */
  CONSOLE_WRITE: 'server.console.write',
  /** ファイルの閲覧 / ダウンロード */
  FILE_READ: 'server.file.read',
  /** ファイルの作成 / 編集 / アップロード / 移動 / コピー / 圧縮 / 展開 */
  FILE_WRITE: 'server.file.write',
  /** ファイルの削除 */
  FILE_DELETE: 'server.file.delete',
  /** バックアップ履歴の閲覧 / ダウンロード */
  BACKUP_READ: 'server.backup.read',
  /** バックアップの実行 / プロファイル管理 / アップロード */
  BACKUP_CREATE: 'server.backup.create',
  /** バックアップ / プロファイルの削除 */
  BACKUP_DELETE: 'server.backup.delete',
  /** バックアップのリストア */
  BACKUP_RESTORE: 'server.backup.restore',
  /** スケジューラの閲覧 */
  SCHEDULER_READ: 'server.scheduler.read',
  /** スケジューラの作成 / 編集 / 削除 / 有効切替 */
  SCHEDULER_WRITE: 'server.scheduler.write',
  /** スケジューラの即時実行 */
  SCHEDULER_EXECUTE: 'server.scheduler.execute',
  /** プレイヤー情報 (オンライン / WL / BAN リスト) の閲覧 */
  PLAYER_READ: 'server.player.read',
  /** プレイヤーのキック */
  PLAYER_KICK: 'server.player.kick',
  /** プレイヤーの BAN / BAN 解除 */
  PLAYER_BAN: 'server.player.ban',
  /** OP 付与 / 剥奪 */
  PLAYER_OP: 'server.player.op',
  /** ホワイトリスト編集 */
  PLAYER_WHITELIST: 'server.player.whitelist',
  /** サーバー設定の閲覧 */
  SERVER_SETTINGS_READ: 'server.settings.read',
  /** サーバー設定の変更 */
  SERVER_SETTINGS_WRITE: 'server.settings.write',
  /** [今回追加: 監査 改修10] メトリクス (分析) の閲覧 */
  SERVER_METRICS_READ: 'server.metrics.read',
  /** [F-009] サーバー単位の Discord Bot 連携の設定 / テスト送信 */
  DISCORD_MANAGE: 'server.discord.manage',

  // ── [第4回追加: 監査 Phase2] アラート運用権限 ──────────────────
  /** アラート運用画面の表示 */
  MENU_ALERTS_READ: 'menu.alerts.read',
  /** アラートルールの閲覧 */
  ALERT_RULE_READ: 'alert.rule.read',
  /** アラートルールの作成 / 編集 / 有効化 / 無効化 */
  ALERT_RULE_WRITE: 'alert.rule.write',
  /** インシデント履歴の閲覧 */
  ALERT_INCIDENT_READ: 'alert.incident.read',
  /** インシデントの状態更新 / コメント */
  ALERT_INCIDENT_UPDATE: 'alert.incident.update',
  /** 承認済み自動対応の実行 (再起動を含む。サーバースコープ評価) */
  ALERT_ACTION_EXECUTE: 'alert.action.execute',
  /** 自動対応の承認 */
  ALERT_ACTION_APPROVE: 'alert.action.approve',

  // ── [今回追加] メニュー (画面) 単位の表示権限 ──────────────────
  MENU_DASHBOARD_READ: 'menu.dashboard.read',
  MENU_SERVERS_READ: 'menu.servers.read',
  MENU_METRICS_READ: 'menu.metrics.read',
  MENU_MODS_READ: 'menu.mods.read',
  // [今回改修⑦] menu.plugins.read (プラグイン管理画面の表示) は
  // 対応画面が存在しないため廃止 (バックエンドの権限マスタからも削除済み)。
  MENU_FILES_READ: 'menu.files.read',
  // [今回改修] MENU_TRANSFER_READ (menu.transfer.read) は「サーバー間転送」
  // 画面の廃止に伴い削除 (バックエンドの権限マスタからも DEPRECATED として除去済み)。
  MENU_NOTIFICATIONS_READ: 'menu.notifications.read',
  MENU_AUDIT_READ: 'menu.audit.read',
  MENU_SCHEDULER_READ: 'menu.scheduler.read',
  MENU_SETTINGS_READ: 'menu.settings.read',
  /** 全体設定の変更 (更新 API 用) */
  MENU_SETTINGS_WRITE: 'menu.settings.write',
} as const

export type ServerPermissionKey = (typeof PERM)[keyof typeof PERM]

/**
 * [今回追加] サーバー依存 permission key 一覧。
 *
 * これらのキーは「ロール × サーバー」単位で評価され、ロールごとの
 * 「アクセス可能なサーバー」の範囲内でのみ有効となる。
 * それ以外のキー (menu.* / user.* / role.* / server.create 等) は
 * サーバー非依存として従来通りロール間 OR で評価される。
 *
 * バックエンド backend/services/permission_service.py の
 * SERVER_SCOPED_PERMISSION_KEYS と 1:1 で対応させること。
 * ロール作成 / 編集画面ではこのセットを使って権限を
 * 「サーバー関連権限」「その他の権限」の 2 セクションに分けて表示する。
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
  'server.scheduler.read',
  'server.scheduler.write',
  'server.scheduler.execute',
  'server.player.read',
  'server.player.kick',
  'server.player.ban',
  'server.player.op',
  'server.player.whitelist',
  'server.settings.read',
  'server.settings.write',
  'server.metrics.read',
  // [F-009] バックエンド permission_service.SERVER_SCOPED_PERMISSION_KEYS と 1:1 対応
  'server.discord.manage',
  // [第4回追加: 監査 Phase2] 承認済み自動対応の実行は対象サーバー単位で評価する。
  'alert.action.execute',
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
