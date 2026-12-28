// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Index of the shared settings, including those kept on other pages, so each can be found by name.
 * JA: 全体の設定の索引。ほかの画面にある設定も含め、名前から探せるようにする。
 */
import { rankSettings, type SearchableSetting } from '@/lib/settingsSearch'

export type AdminSettingsTab = 'general' | 'integrations' | 'advanced'

export interface AdminSettingEntry extends SearchableSetting {
  place: AdminSettingsTab | 'security' | 'logs'
}

export const TAB_LABEL_KEYS: Record<AdminSettingsTab, string> = {
  general: 'settings.tab_general',
  integrations: 'settings.tab_integrations',
  advanced: 'settings.tab_advanced',
}

/** EN: Pages that hold the settings outside the tabs. JA: タブの外にある設定を置いている画面。 */
export const OTHER_PAGES: Record<'security' | 'logs', { href: string; labelKey: string }> = {
  security: { href: '/admin/security', labelKey: 'nav.security' },
  logs: { href: '/admin/logs', labelKey: 'admin_logs.title' },
}

const fromEnv = (place: AdminSettingEntry['place'], name: string, words = ''): AdminSettingEntry => ({
  id: name,
  place,
  labelKey: `runtime_settings.fields.${name}.label`,
  words: `${name} ${name.replaceAll('_', ' ')} ${words}`,
})

export const ADMIN_SETTING_ENTRIES: readonly AdminSettingEntry[] = [
  { id: 'language', place: 'general', labelKey: 'settings.language_label', words: 'language 言語 日本語 英語 english' },
  { id: 'timezone', place: 'general', labelKey: 'settings.timezone_section', words: 'timezone 時刻 時差' },
  { id: 'auto_restart', place: 'general', labelKey: 'settings.auto_restart', words: 'crash restart クラッシュ 再起動' },
  fromEnv('general', 'BACKUP_MAX_COUNT', '世代 数'),
  fromEnv('general', 'METRICS_INTERVAL_SECONDS', 'グラフ cpu メモリ 間隔'),
  fromEnv('general', 'METRICS_RETENTION_DAYS', 'グラフ 期間 日数 保持 削除'),
  fromEnv('general', 'BACKUP_ALLOW_PRIVATE_NETWORK', 'nas lan smb sftp webdav 家庭内'),
  fromEnv('general', 'BACKUP_COMMAND_HOOK_TIMEOUT_SECONDS', 'フック スクリプト hook'),
  { id: 'player_probe', place: 'general', labelKey: 'settings.metrics_player_probe_mode', words: 'player 人数 監視 list rcon tps' },
  { id: 'discord', place: 'integrations', labelKey: 'settings.discord_search', words: 'discord webhook bot token 通知' },
  { id: 'oauth', place: 'integrations', labelKey: 'settings.oauth_section.title', words: 'google drive onedrive dropbox oauth cloud バックアップ' },
  fromEnv('integrations', 'CURSEFORGE_API_KEY', 'mod modpack キー'),
  fromEnv('integrations', 'GITHUB_TOKEN', '更新 制限 rate limit トークン'),
  fromEnv('integrations', 'SFTP_ENABLED', 'filezilla ファイル'),
  fromEnv('integrations', 'SFTP_PORT', 'ポート'),
  fromEnv('integrations', 'SFTP_HOST', '公開 外部'),
  { id: 'privacy', place: 'advanced', labelKey: 'settings.privacy_section', words: 'privacy retention 削除 プレイヤー' },
  fromEnv('advanced', 'IMPORT_CHUNK_SIZE_BYTES', 'アップロード upload'),
  fromEnv('advanced', 'IMPORT_FOLDER_PARALLEL', 'アップロード upload 同時'),
  fromEnv('advanced', 'IMPORT_MAX_EXTRACT_BYTES', 'アップロード zip 容量 上限'),
  fromEnv('advanced', 'IMPORT_MAX_ENTRIES', 'zip 件数 上限'),
  fromEnv('advanced', 'IMPORT_MAX_COMPRESSION_RATIO', 'zip bomb 圧縮爆弾'),
  fromEnv('advanced', 'IMPORT_DECLARE_TOLERANCE_PERCENT'),
  fromEnv('advanced', 'IMPORT_INTERRUPT_MINUTES', '中断'),
  fromEnv('advanced', 'IMPORT_COMPLETED_RETENTION_DAYS'),
  fromEnv('advanced', 'IMPORT_GC_INTERVAL_SECONDS'),
  fromEnv('advanced', 'IMPORT_PORT_SCAN_LIMIT', 'ポート'),
  fromEnv('advanced', 'SERVER_DOWNLOAD_CONNECT_TIMEOUT_SECONDS', 'タイムアウト'),
  fromEnv('advanced', 'SERVER_DOWNLOAD_STALL_TIMEOUT_SECONDS', 'タイムアウト'),
  fromEnv('advanced', 'SERVER_DOWNLOAD_TOTAL_TIMEOUT_SECONDS', 'タイムアウト'),
  fromEnv('advanced', 'UPDATE_CHECK_CACHE_TTL', '更新 アップデート'),
  fromEnv('advanced', 'UPDATE_MAX_ZIP_SIZE_MB', '更新 アップデート オフライン'),
  { id: 'jmx', place: 'advanced', labelKey: 'settings.jmx_section_title', words: 'jmx java heap メモリ' },
  { id: 'env_only', place: 'advanced', labelKey: 'settings.env_section', words: 'env app_port app_host ポート database cors ssl secret_key frontend 環境変数' },
  fromEnv('security', 'JWT_EXPIRE_MINUTES', 'session セッション ログアウト 期限'),
  fromEnv('security', 'HSTS_ENABLED', 'https 暗号化'),
  fromEnv('security', 'HSTS_MAX_AGE', 'https'),
  fromEnv('security', 'MFA_ISSUER_NAME', '2 段階認証 totp authenticator'),
  fromEnv('security', 'GRANT_EXPIRY_NOTIFY_MINUTES', '期限付き 権限 委任'),
  fromEnv('security', 'GRANT_EXPIRY_CHECK_INTERVAL_SECONDS', '期限付き 権限 委任'),
  { id: 'passkeys', place: 'security', labelKey: 'admin.webauthn.title', words: 'passkey webauthn WEBAUTHN_RP_ID WEBAUTHN_ORIGINS パスキー' },
  { id: 'log_settings', place: 'logs', labelKey: 'admin_logs.settings_title', words: 'LOG_LEVEL LOG_RETENTION_DAYS LOG_MAX_BYTES log ログ debug' },
]

export const searchAdminSettings = (query: string, t: (key: string) => string) => rankSettings(ADMIN_SETTING_ENTRIES, query, t)
