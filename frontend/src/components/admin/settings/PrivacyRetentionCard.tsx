'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Privacy, retention policy preview, and manual retention cleanup execution card under Admin Settings > Advanced.
 * JA: 管理者設定の「詳細」タブ内にプライバシー方針、保持プレビュー、および手動クリーンアップ実行を提供するカード。
 */

import { useCallback, useEffect, useState } from 'react'
import { Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'
import { useI18n } from '@/contexts/I18nContext'
import { metricsApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

interface Props {
  canWriteSettings?: boolean
}

export default function PrivacyRetentionCard({ canWriteSettings = false }: Props) {
  const { t } = useI18n()
  const [privacy, setPrivacy] = useState<any>(null)
  const [retention, setRetention] = useState<any>(null)
  const [confirmOpen, setConfirmOpen] = useState(false)
  const [running, setRunning] = useState(false)

  const reloadPolicy = useCallback(() => {
    metricsApi.retentionPolicy().then((r) => setRetention(r.data)).catch(() => setRetention(null))
  }, [])

  useEffect(() => {
    metricsApi.privacyPolicy().then((r) => setPrivacy(r.data)).catch(() => setPrivacy(null))
    reloadPolicy()
  }, [reloadPolicy])

  const handleRunRetention = async () => {
    setRunning(true)
    try {
      const res = await metricsApi.runRetention()
      const deleted = Number(res.data?.deleted_rows ?? 0)
      toast.success(t('settings.retention_run_success', { count: deleted }))
      setConfirmOpen(false)
      reloadPolicy()
    } catch (e: unknown) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
    } finally {
      setRunning(false)
    }
  }

  return (
    <div className="card-puffy min-w-0 space-y-3 p-6">
      <h2 className="flex items-center gap-2 text-xl font-black text-gray-800 dark:text-white">
        <YumekawaIcon name="shield" tone="purple" size={20} />
        <span>{t('settings.privacy_section')}</span>
      </h2>
      <p className="text-xs text-gray-500 dark:text-gray-400">{t('settings.privacy_player_names')}</p>
      <p className="text-xs text-gray-500 dark:text-gray-400">{t('settings.privacy_hash_policy')}</p>
      <div className="flex flex-wrap items-center justify-between gap-2 pt-2">
        <h2 className="flex items-center gap-2 text-xl font-black text-gray-800 dark:text-white">
          <YumekawaIcon name="database" tone="blue" size={20} />
          <span>{t('settings.retention_policy_section')}</span>
        </h2>
        {canWriteSettings && (
          <button
            type="button"
            disabled={running}
            onClick={() => setConfirmOpen(true)}
            className="btn-puffy-pink inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-black text-gray-800 disabled:opacity-50"
          >
            <Trash2 size={13} />
            <span>{t('settings.retention_run_btn')}</span>
          </button>
        )}
      </div>
      <p className="text-xs text-gray-500 dark:text-gray-400">{t('settings.retention_zero_days')}</p>
      <p className="text-xs text-gray-500 dark:text-gray-400">{t('settings.retention_preview_hint')}</p>
      {retention?.targets?.length > 0 && (
        <ul className="max-h-48 space-y-1 overflow-y-auto pr-1 font-mono text-xs text-gray-600 dark:text-gray-300">
          {retention.targets.slice(0, 16).map((tg: any, i: number) => (
            <li key={i} className="break-words">
              {tg.layer === 'raw' ? (tg.server_name || tg.server_id) : `rollup/${tg.granularity}`}
              {' — '}
              {tg.unlimited
                ? t('settings.retention_keep_forever_short')
                : `${tg.days}d → ${String(tg.cutoff_at || '').slice(0, 10)} (${tg.deletable_rows})`}
            </li>
          ))}
        </ul>
      )}
      {privacy && (
        <p className="break-words font-mono text-[11px] text-gray-400 dark:text-gray-400">
          {`player_name_storage=${privacy.player_name_storage} / hash=${privacy?.hash?.algorithm} salt=${privacy?.hash?.salt_bytes}B rotate=${privacy?.hash?.salt_rotation_days}d keep=${privacy?.hash?.retention_days}d`}
        </p>
      )}
      <ConfirmActionModal
        open={confirmOpen}
        tone="warning"
        title={t('settings.retention_run_btn')}
        description={t('settings.retention_run_confirm')}
        confirmLabel={t('settings.retention_run_btn')}
        loading={running}
        onCancel={() => setConfirmOpen(false)}
        onConfirm={() => { void handleRunRetention() }}
      />
    </div>
  )
}
