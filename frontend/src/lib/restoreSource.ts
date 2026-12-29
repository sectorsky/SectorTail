// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Rules for the places a backup can be restored from, and the request sent when restoring.
 * JA: バックアップを取り出せる保存先の判定と、元に戻すときに送る内容の組み立て。
 */
import type { BackupSourceBody } from '@/lib/api'
import type { Backup, RestoreSource } from '@/types'

export interface RestoreOptions {
  target_paths: string[]
  overwrite: boolean
  create_safety_backup: boolean
  auto_stop: boolean
  confirm_stop: boolean
  force: boolean
  decryption_password?: string
  /** EN: Restore straight from the destination, agreed to by the user. JA: 保存先から直接戻す。利用者の確認を得た場合に指定する。 */
  direct?: boolean
  discard_safety_copy?: boolean
}

export interface RestoreSourcePayload {
  kind: 'local' | 'destination'
  destination_id?: string | null
  remote_path?: string
  remote_filename?: string
  remote_file_id?: string
}

export interface RestoreRequest {
  backup_id?: string
  path: string
  options: RestoreOptions
  source: RestoreSourcePayload
  profile_id?: string
}

const LABEL_KEYS: Record<string, string> = {
  local: 'backup.source_label_local',
  google_drive: 'backup.source_label_google_drive',
  s3: 'backup.source_label_s3',
  onedrive: 'backup.source_label_onedrive',
  dropbox: 'backup.source_label_dropbox',
  ftp: 'backup.source_label_ftp',
  ftps: 'backup.source_label_ftps',
  sftp: 'backup.source_label_sftp',
  smb: 'backup.source_label_smb',
  cifs: 'backup.source_label_cifs',
  webdav: 'backup.source_label_webdav',
}

export function sourceLabel(source: RestoreSource, t: (key: string) => string): string {
  const key = source.kind !== 'local' && source.storage_type === 'local' ? 'backup.source_label_folder' : LABEL_KEYS[source.storage_type]
  return key ? t(key) : source.label || source.destination_name || source.storage_type
}

/** EN: Name of a place as the user entered it. JA: 利用者が付けた、場所の名前。 */
export function placeName(source: RestoreSource, t: (key: string) => string): string {
  return source.kind === 'local' ? t('backup.source_label_local') : source.destination_name || sourceLabel(source, t)
}

/** EN: What a request needs to know about a backup and one of its places. JA: バックアップと、その保存場所の 1 つをリクエストで示すための内容。 */
export function sourceBody(backup: Backup, source?: RestoreSource | null): BackupSourceBody {
  return { backup_id: backup.id, path: backup.path, profile_id: backup.profile_id || undefined, ...(source ? { source: sourcePayload(source) } : {}) }
}

/** EN: Backups without recorded destinations exist only locally. JA: 保存先の記録がないバックアップは、ローカルにだけある。 */
export function sourcesOf(backup: Backup): RestoreSource[] {
  if (backup.sources?.length) return backup.sources.map((source) => ({ ...source }))
  return [{ kind: 'local', storage_type: 'local', destination_name: 'Local', remote_path: backup.path, size_bytes: backup.size_bytes, available: true }]
}

export interface SourceState {
  selectable: boolean
  /** EN: Confirmed unusable; listed apart from the choices. JA: 使えないと確定したもの。選択肢とは分けて表示する。 */
  blocked: boolean
  labelKey: string
  tone: 'ok' | 'wait' | 'warn' | 'bad'
}

export function sourceState(source: RestoreSource, checking: boolean): SourceState {
  const reason = source.unavailable_reason
  if (source.available === true) return { selectable: true, blocked: false, labelKey: 'backup.source_available', tone: 'ok' }
  if (source.available === false) {
    if (reason === 'disconnected') return { selectable: false, blocked: true, labelKey: 'backup.source_disconnected', tone: 'warn' }
    return { selectable: false, blocked: true, labelKey: !reason || reason === 'missing' ? 'backup.source_missing' : 'backup.source_unavailable', tone: 'bad' }
  }
  if (checking && !reason) return { selectable: false, blocked: false, labelKey: 'backup.source_checking', tone: 'wait' }
  if (reason === 'unauthorized') return { selectable: false, blocked: true, labelKey: 'backup.source_unauthorized', tone: 'warn' }
  // EN: An unreachable or uncheckable place stays selectable, since the download itself may still succeed.
  // JA: 確認できなかった保存先も、取り出し自体は成功することがあるため選べるようにする。
  if (reason === 'network_error') return { selectable: true, blocked: false, labelKey: 'backup.source_check_failed', tone: 'warn' }
  return { selectable: true, blocked: false, labelKey: 'backup.source_unverified', tone: 'wait' }
}

export function sourcePayload(source: RestoreSource): RestoreSourcePayload {
  if (source.kind === 'local') return { kind: 'local', remote_path: source.remote_path }
  return {
    kind: 'destination',
    destination_id: source.destination_id,
    remote_path: source.remote_path,
    remote_filename: source.remote_filename,
    remote_file_id: source.remote_file_id,
  }
}

/** EN: Dictionary key describing why the archive could not be read. JA: 中身を読めなかった理由を示す辞書のキー。 */
export function previewErrorKey(error: unknown): string {
  const response = (error as { response?: { status?: number; data?: { detail?: unknown } } })?.response
  const detail = response?.data?.detail
  if (typeof detail === 'string' && detail.startsWith('i18n:')) return detail.slice('i18n:'.length).split('?')[0]
  if (response?.status === 404) return 'backup.preview_source_missing'
  if (response?.status === 401 || response?.status === 403) return 'backup.preview_source_unauthorized'
  return 'backup.preview_source_error'
}
