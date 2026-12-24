'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: How long records are kept, what will be deleted next, and what is stored about players.
 * JA: 記録を残す期間、次に削除されるもの、プレイヤーについて保存する内容を示す。
 */
import { useCallback, useEffect, useState } from 'react'
import { Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import AdvancedSection from '@/components/ui/AdvancedSection'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { useServerList } from '@/hooks/useServerList'
import { metricsApi } from '@/lib/api'
import { extractErrorMessage, translateKeySafe } from '@/lib/utils'

interface Props {
  canWriteSettings?: boolean
}

export default function PrivacyRetentionCard({ canWriteSettings = false }: Props) {
  const { t } = useI18n()
  const { servers } = useServerList()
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

  const targets: any[] = retention?.targets ?? []
  const targetName = (target: any) => target.layer === 'raw'
    ? servers.find((server) => server.id === target.server_id)?.display_name || target.server_name || target.server_id
    : t('settings.retention_summary_of', { step: translateKeySafe(t, `analytics.granularity_${target.granularity}`, String(target.granularity)) })

  return (
    <SectionCard title={t('settings.privacy_section')} description={t('settings.privacy_player_names')}>
      {targets.length > 0 && (
        <div className="custom-scrollbar max-h-72 overflow-auto rounded-2xl border border-pastel-blue/40 dark:border-dream-border">
          <table className="w-full text-sm text-gray-800 dark:text-gray-100">
            <thead>
              <tr className="border-b border-pastel-blue/40 text-left text-xs text-gray-600 dark:border-dream-border dark:text-gray-300">
                <th scope="col" className="px-3.5 py-2 font-bold">{t('settings.retention_col_target')}</th>
                <th scope="col" className="px-3.5 py-2 font-bold">{t('settings.retention_col_days')}</th>
                <th scope="col" className="px-3.5 py-2 text-right font-bold">{t('settings.retention_col_rows')}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-pastel-blue/25 dark:divide-dream-border">
              {targets.map((target, index) => (
                <tr key={index}>
                  <th scope="row" className="px-3.5 py-2 text-left font-semibold">{targetName(target)}</th>
                  <td className="px-3.5 py-2">{target.unlimited ? t('settings.retention_keep_forever_short') : t('settings.retention_days', { days: target.days, date: String(target.cutoff_at || '').slice(0, 10) })}</td>
                  <td className="px-3.5 py-2 text-right tabular-nums">{target.unlimited ? '—' : target.deletable_rows}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {canWriteSettings && (
        <button type="button" disabled={running} onClick={() => setConfirmOpen(true)} className="btn-plain inline-flex min-h-11 items-center gap-2 px-5 text-sm disabled:opacity-50">
          <Trash2 size={16} aria-hidden="true" /> {t('settings.retention_run_btn')}
        </button>
      )}
      <AdvancedSection title={t('settings.privacy_details')} contents={[]}>
        <p className="text-sm text-gray-700 dark:text-gray-200">{t('settings.retention_zero_days')}</p>
        <p className="text-sm text-gray-700 dark:text-gray-200">{t('settings.privacy_hash_policy')}</p>
        {privacy && (
          <p className="break-words font-mono text-xs text-gray-600 dark:text-gray-300">
            {`player_name_storage=${privacy.player_name_storage} / hash=${privacy?.hash?.algorithm} salt=${privacy?.hash?.salt_bytes}B rotate=${privacy?.hash?.salt_rotation_days}d keep=${privacy?.hash?.retention_days}d`}
          </p>
        )}
      </AdvancedSection>
      <ConfirmActionModal
        open={confirmOpen}
        tone="warning"
        title={t('settings.retention_run_confirm_title')}
        description={t('settings.retention_run_confirm')}
        confirmLabel={t('settings.retention_run_btn')}
        loading={running}
        onCancel={() => setConfirmOpen(false)}
        onConfirm={() => { void handleRunRetention() }}
      />
    </SectionCard>
  )
}
