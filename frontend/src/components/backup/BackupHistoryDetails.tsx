'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Details of one backup: why something failed, where every copy is, and the checksums.
 * JA: バックアップ 1 件のくわしい情報。失敗の理由、それぞれのコピーの場所、チェックサムを示す。
 */
import { useI18n } from '@/contexts/I18nContext'
import { placeName, sourcesOf } from '@/lib/restoreSource'
import { translateI18nText } from '@/lib/utils'
import type { Backup } from '@/types'

export default function BackupHistoryDetails({ backup }: { backup: Backup }) {
  const { t } = useI18n()
  const failures = backup.failed_destinations ?? []
  const pending = backup.delete_pending ?? []
  const rows: [string, string][] = [
    ['backup.checksum_md5', backup.checksum_md5 || '—'],
    ['backup.checksum_sha256', backup.checksum_sha256 || '—'],
  ]
  return (
    <div className="mt-3 space-y-3 border-t border-pastel-blue/40 pt-3 text-sm text-gray-600 dark:border-dream-border dark:text-gray-300">
      {backup.is_held && <p className="font-medium text-amber-800 dark:text-amber-200">{t('backup.held_desc')}</p>}
      {pending.length > 0 && <p className="font-medium text-amber-800 dark:text-amber-200">{t('backup.delete_pending_desc', { names: pending.join(t('ui.list_separator')) })}</p>}
      {failures.length > 0 && (
        <div>
          <p className="font-bold text-gray-700 dark:text-gray-100">{t('backup.partial_desc')}</p>
          <ul className="space-y-1">
            {failures.map((failure, index) => (
              <li key={`${failure.name}:${index}`} className="break-words"><span className="font-bold">{failure.name}</span>: {translateI18nText(failure.detail, t)}</li>
            ))}
          </ul>
        </div>
      )}
      <div>
        <p className="font-bold text-gray-700 dark:text-gray-100">{t('backup.stored_at')}</p>
        <ul className="space-y-1">
          {sourcesOf(backup).map((source, index) => (
            <li key={`${source.destination_id ?? 'local'}:${index}`} className="break-all">
              <span className="font-bold">{placeName(source, t)}</span>: {source.display_path || source.remote_path}
              {source.unavailable_reason === 'disconnected' && ` (${t('backup.source_disconnected')})`}
            </li>
          ))}
        </ul>
      </div>
      <dl className="space-y-1 text-xs">
        {rows.map(([label, value]) => (
          <div key={label} className="flex flex-wrap gap-x-2">
            <dt className="font-bold">{t(label)}</dt>
            <dd className="break-all tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>
    </div>
  )
}
