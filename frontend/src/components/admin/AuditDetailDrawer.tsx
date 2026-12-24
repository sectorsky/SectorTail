'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Everything recorded about one operation.
 * JA: 1 つの操作について記録されている、すべての内容。
 */
import { useMemo } from 'react'
import CopyField from '@/components/ui/CopyField'
import Dialog from '@/components/ui/Dialog'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import type { AuditLogItem } from '@/hooks/useAuditLogs'

function parseDetail(raw: string): Record<string, unknown> | null {
  if (!raw?.trim().startsWith('{')) return null
  try {
    const parsed = JSON.parse(raw)
    return parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed : null
  } catch {
    return null
  }
}

export default function AuditDetailDrawer({ log, actionLabel, onClose }: { log: AuditLogItem | null; actionLabel: string; onClose: () => void }) {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const detail = useMemo(() => parseDetail(log?.detail ?? ''), [log])
  const rows: [string, string][] = log ? [
    [t('audit.header_time'), formatDateTZ(log.timestamp)],
    [t('audit.header_actor'), log.actor_name ? log.actor_name + (log.user_id ? ` (${log.user_id})` : '') : t('common.unknown')],
    [t('audit.header_target'), log.target || '—'],
    [t('audit.header_ip'), log.ip_address || '—'],
    ...(log.server_id ? [[t('audit.server_id'), log.server_id] as [string, string]] : []),
    [t('audit.record'), `${log.action} #${log.id}`],
  ] : []
  const extra = detail ? Object.entries(detail).map(([key, value]): [string, string] => [key, typeof value === 'object' ? JSON.stringify(value) : String(value ?? '')]) : []

  const list = (items: [string, string][], mono = false) => (
    <dl className="divide-y divide-pastel-blue/30 dark:divide-dream-border">
      {items.map(([label, value]) => (
        <div key={label} className="grid gap-x-4 py-2 text-sm sm:grid-cols-[10rem_1fr]">
          <dt className={mono ? 'break-all font-mono text-gray-600 dark:text-gray-300' : 'text-gray-600 dark:text-gray-300'}>{label}</dt>
          <dd className="break-all font-bold text-gray-800 dark:text-white">{value}</dd>
        </div>
      ))}
    </dl>
  )

  return (
    <Dialog open={log !== null} onClose={onClose} title={actionLabel}>
      {log && (
        <div className="space-y-5">
          {list(rows)}
          {extra.length > 0 && (
            <section>
              <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('audit.detail_payload')}</h3>
              {list(extra, true)}
            </section>
          )}
          {log.detail && <CopyField label={t(detail ? 'audit.raw_detail' : 'audit.detail_payload')} value={detail ? JSON.stringify(detail, null, 2) : log.detail} />}
        </div>
      )}
    </Dialog>
  )
}
