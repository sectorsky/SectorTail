'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Detail inspection drawer/modal displaying parsed JSON audit payloads and raw event metadata.
 * JA: 監査ログのメタデータおよび構造化 JSON 詳細を整形表示・コピーできる詳細ドロワー。
 */

import { useEffect, useMemo } from 'react'
import { motion } from 'framer-motion'
import { Copy, X } from 'lucide-react'
import toast from 'react-hot-toast'

import { AuditActionIcon } from '@/components/icons/semanticIcons'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import type { AuditLogItem } from '@/hooks/useAuditLogs'

interface AuditDetailDrawerProps {
  log: AuditLogItem
  actionLabel: string
  onClose: () => void
}

function tryParseJson(raw: string): Record<string, unknown> | null {
  if (!raw || !raw.trim().startsWith('{')) return null
  try {
    const parsed = JSON.parse(raw)
    if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
      return parsed as Record<string, unknown>
    }
  } catch {
    return null
  }
  return null
}

/**
 * EN: Render an accessible slide-over detail modal for a single audit log row.
 * JA: 選択された監査ログレコードの詳細項目と構造化 JSON を表示するモーダルドロワー。
 */
export default function AuditDetailDrawer({ log, actionLabel, onClose }: AuditDetailDrawerProps) {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()

  const parsedDetail = useMemo(() => tryParseJson(log.detail), [log.detail])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const copyRawDetail = async () => {
    try {
      await navigator.clipboard.writeText(
        parsedDetail ? JSON.stringify(parsedDetail, null, 2) : (log.detail || ''),
      )
      toast.success(t('common.copied'))
    } catch {
      toast.error(t('common.copy_failed'))
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-end bg-black/40 p-3 backdrop-blur-sm sm:p-5"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose()
      }}
    >
      <motion.div
        initial={{ scale: 0.94, x: 24, opacity: 0 }}
        animate={{ scale: 1, x: 0, opacity: 1 }}
        exit={{ scale: 0.94, x: 24, opacity: 0 }}
        transition={{ type: 'spring', damping: 26, stiffness: 310 }}
        className="card-puffy flex max-h-[90vh] w-full max-w-lg flex-col overflow-hidden p-5"
      >
        <div className="flex items-start justify-between gap-3 border-b border-pastel-blue/25 pb-3 dark:border-dream-border">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-pastel-blue/25 dark:bg-dream-bg">
              <AuditActionIcon action={log.action} size={18} />
            </div>
            <div>
              <h2 className="text-base font-black text-gray-800 dark:text-white">{actionLabel}</h2>
              <p className="font-mono text-xs text-gray-400">{log.action} · #{log.id}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={t('common.close')}
            className="rounded-xl p-1.5 text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-bg"
          >
            <X size={16} />
          </button>
        </div>

        <div className="mt-4 flex-1 space-y-4 overflow-y-auto pr-1 text-sm">
          <dl className="grid grid-cols-1 gap-2.5 rounded-2xl border border-pastel-blue/25 bg-pastel-blue/5 p-3.5 text-xs dark:border-dream-border dark:bg-dream-bg/60 sm:grid-cols-2">
            <div>
              <dt className="font-bold text-gray-400">{t('audit.header_actor')}</dt>
              <dd className="mt-0.5 font-semibold text-gray-800 dark:text-white">
                {log.actor_name || t('common.unknown')}
                {log.user_id && <span className="ml-1.5 font-mono text-[11px] text-gray-400">({log.user_id})</span>}
              </dd>
            </div>
            <div>
              <dt className="font-bold text-gray-400">{t('audit.header_time')}</dt>
              <dd className="mt-0.5 font-semibold text-gray-800 dark:text-white">{formatDateTZ(log.timestamp)}</dd>
            </div>
            <div>
              <dt className="font-bold text-gray-400">{t('audit.header_ip')}</dt>
              <dd className="mt-0.5 font-mono font-semibold text-gray-700 dark:text-gray-200">{log.ip_address || '-'}</dd>
            </div>
            <div>
              <dt className="font-bold text-gray-400">{t('audit.header_target')}</dt>
              <dd className="mt-0.5 break-all font-mono font-semibold text-gray-700 dark:text-gray-200">{log.target || '-'}</dd>
            </div>
            {log.server_id && (
              <div className="sm:col-span-2">
                <dt className="font-bold text-gray-400">{t('audit.server_id')}</dt>
                <dd className="mt-0.5 font-mono text-gray-700 dark:text-gray-200">{log.server_id}</dd>
              </div>
            )}
          </dl>

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-black uppercase text-gray-500 dark:text-gray-300">
                {t('audit.detail_payload')}
              </h3>
              {log.detail && (
                <button
                  type="button"
                  onClick={() => void copyRawDetail()}
                  className="inline-flex items-center gap-1 rounded-xl border border-pastel-blue/40 bg-white px-2.5 py-1 text-[11px] font-bold text-gray-700 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200"
                >
                  <Copy size={12} />
                  <span>{t('common.copy')}</span>
                </button>
              )}
            </div>

            {!log.detail ? (
              <p className="rounded-xl border border-dashed border-gray-200 px-3 py-4 text-center text-xs text-gray-400 dark:border-dream-border">
                {t('audit.no_detail')}
              </p>
            ) : parsedDetail ? (
              <div className="space-y-2">
                <div className="grid grid-cols-1 gap-1.5 rounded-2xl border border-pastel-blue/25 p-3 text-xs dark:border-dream-border">
                  {Object.entries(parsedDetail).map(([k, v]) => (
                    <div key={k} className="flex items-start justify-between gap-3 border-b border-pastel-blue/10 pb-1 last:border-b-0 last:pb-0 dark:border-dream-border/50">
                      <span className="font-mono font-bold text-gray-500 dark:text-gray-400">{k}</span>
                      <span className="break-all text-right font-mono text-gray-800 dark:text-gray-200">
                        {typeof v === 'object' ? JSON.stringify(v) : String(v ?? '')}
                      </span>
                    </div>
                  ))}
                </div>
                <pre className="max-h-56 overflow-auto rounded-2xl bg-gray-900 p-3 font-mono text-[11px] leading-relaxed text-pastel-mint dark:bg-dream-bg">
                  {JSON.stringify(parsedDetail, null, 2)}
                </pre>
              </div>
            ) : (
              <pre className="max-h-64 overflow-auto whitespace-pre-wrap break-all rounded-2xl border border-pastel-blue/25 bg-gray-50 p-3 font-mono text-xs text-gray-700 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200">
                {log.detail}
              </pre>
            )}
          </div>
        </div>
      </motion.div>
    </div>
  )
}
