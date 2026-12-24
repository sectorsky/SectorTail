'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Who comes back: how many different people played, new faces and returning ones. Names are never stored; people
 *     are told apart by a scrambled code that can be reset.
 * JA: どれだけの人が戻ってきているか。遊んだ人の数、初めての人と再び来た人の割合を示す。名前は保存せず、
 *     リセットできる暗号化した符号で見分ける。
 */
import { useEffect, useState } from 'react'
import { RotateCcw, ShieldCheck } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import AdvancedSection from '@/components/ui/AdvancedSection'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { metricsApi } from '@/lib/api'
import { utcHourToLocal } from '@/lib/datetimeTz'
import { formatDuration } from '@/lib/metricsFormat'
import { extractErrorMessage } from '@/lib/utils'
import type { PlayerAnalysis, PlayerDetailSettings } from '@/types'

interface Props {
  serverId: string
  data: PlayerAnalysis | null
  timezone: string
  onReload: () => void
  formatIso: (iso: string | null) => string
}

const NEW_FILL = 'bg-[var(--chart-2)]'
const RETURNING_FILL = 'bg-[var(--chart-1)]'

function Split({ newShare, label, thin = false }: { newShare: number; label: string; thin?: boolean }) {
  return (
    <div role="img" aria-label={label} title={label} className={`flex w-full gap-0.5 overflow-hidden rounded-full ${thin ? 'h-2.5' : 'h-4'}`}>
      {newShare > 0 && <span className={NEW_FILL} style={{ width: `${newShare}%` }} />}
      {newShare < 100 && <span className={RETURNING_FILL} style={{ width: `${100 - newShare}%` }} />}
    </div>
  )
}

export default function PlayerUniqueRepeatPanel({ serverId, data, timezone, onReload, formatIso }: Props) {
  const { t } = useI18n()
  const [settings, setSettings] = useState<PlayerDetailSettings | null>(null)
  const [rotateConfirmOpen, setRotateConfirmOpen] = useState(false)
  const [rotating, setRotating] = useState(false)

  // EN: Fetch player retention settings to display configured retention days and salt rotation timestamps.
  // JA: 保持日数とソルト更新日時の表示用にプレイヤー分析設定を取得する。
  const fetchSettings = async () => {
    if (!serverId) return
    try {
      const res = await metricsApi.playerAnalysisSettings(serverId)
      setSettings(res.data)
    } catch {
      setSettings(null)
    }
  }

  useEffect(() => {
    fetchSettings()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [serverId])

  const handleRotateSalt = async () => {
    if (rotating) return
    setRotating(true)
    try {
      await metricsApi.rotatePlayerSalt(serverId)
      toast.success(t('analytics.pu_rotate_success'))
      setRotateConfirmOpen(false)
      await fetchSettings()
      onReload()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setRotating(false)
    }
  }

  const retentionDays = settings?.retention_days ?? 30
  const saltRotatedAt = data?.salt_rotated_at ?? settings?.salt_rotated_at

  const newRatioPct = Math.round((data?.new_ratio ?? 0) * 100)
  const returningRatioPct = Math.round((data?.returning_ratio ?? 0) * 100)
  const missing = t('analytics.not_measured')
  const people = (count: number | null | undefined) => (count == null ? missing : t('analytics.people', { count }))
  const total = (data?.new_players_count ?? 0) + (data?.returning_players_count ?? 0)
  const splitText = (newCount: number, returningCount: number) => t('analytics.pu_split', { new: newCount, returning: returningCount })
  const tiles: [string, string][] = [
    [t('analytics.pu_daily_uu'), people(data?.daily_uu ?? 0)],
    [t('analytics.pu_weekly_uu'), people(data?.weekly_uu ?? 0)],
    [t('analytics.pu_monthly_uu'), people(data?.monthly_uu ?? 0)],
    [t('analytics.pu_avg_playtime'), data?.avg_playtime_seconds ? formatDuration(data.avg_playtime_seconds, t) : missing],
  ]
  const sessions: [string, string][] = [
    [t('analytics.pa_avg'), people(data?.avg_concurrent)],
    [t('analytics.pa_peak'), people(data?.peak_concurrent)],
    [t('analytics.pa_peak_hour'), data?.peak_hour == null ? missing : utcHourToLocal(data.peak_hour, timezone)],
    [t('analytics.pa_sessions'), String(data?.session_count ?? 0)],
  ]
  const trend = data?.daily_uu_trend ?? []

  return (
    <div className="space-y-5">
      <p className="text-lg font-bold leading-relaxed text-gray-800 dark:text-white">
        {total > 0 ? t('analytics.pu_summary', { total: data?.period_uu ?? total, new: data?.new_players_count ?? 0, returning: data?.returning_players_count ?? 0 }) : t('analytics.pu_no_data_yet')}
      </p>
      <dl className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        {tiles.map(([label, value]) => (
          <div key={label} className="card-puffy min-w-0 px-4 py-4 sm:px-5">
            <dt className="text-xs font-bold text-gray-600 dark:text-gray-300">{label}</dt>
            <dd className="mt-1 text-2xl font-extrabold text-gray-800 dark:text-white">{value}</dd>
          </div>
        ))}
      </dl>

      {total > 0 && (
        <SectionCard title={t('analytics.pu_title')}>
          <Split newShare={newRatioPct} label={splitText(data?.new_players_count ?? 0, data?.returning_players_count ?? 0)} />
          <ul className="flex flex-wrap gap-x-6 gap-y-1.5 text-sm text-gray-700 dark:text-gray-200">
            <li className="flex items-center gap-2"><span aria-hidden="true" className={`h-3 w-3 rounded-full ${NEW_FILL}`} />{t('analytics.pu_new_players')}: {data?.new_players_count ?? 0} ({newRatioPct}%)</li>
            <li className="flex items-center gap-2"><span aria-hidden="true" className={`h-3 w-3 rounded-full ${RETURNING_FILL}`} />{t('analytics.pu_returning_players')}: {data?.returning_players_count ?? 0} ({returningRatioPct}%)</li>
          </ul>
          {trend.length > 0 && (
            <div className="custom-scrollbar overflow-x-auto pt-2">
              <table className="w-full min-w-[30rem] text-sm text-gray-800 dark:text-gray-100">
                <caption className="mb-2 text-left text-sm font-bold">{t('analytics.pu_trend_title')}</caption>
                <thead>
                  <tr className="border-b border-pastel-blue/40 text-xs text-gray-600 dark:border-dream-border dark:text-gray-300">
                    <th scope="col" className="py-2 text-left font-bold">{t('analytics.pu_trend_date')}</th>
                    <th scope="col" className="px-3 py-2 text-right font-bold">{t('analytics.pu_trend_total')}</th>
                    <th scope="col" className="px-3 py-2 text-right font-bold">{t('analytics.pu_new_players')}</th>
                    <th scope="col" className="px-3 py-2 text-right font-bold">{t('analytics.pu_returning_players')}</th>
                    <td className="w-2/5" />
                  </tr>
                </thead>
                <tbody className="divide-y divide-pastel-blue/25 dark:divide-dream-border">
                  {trend.map((row) => {
                    const count = row.uu || row.new_count + row.returning_count || 1
                    return (
                      <tr key={row.date}>
                        <th scope="row" className="whitespace-nowrap py-2 text-left font-medium">{row.date}</th>
                        <td className="px-3 py-2 text-right font-bold tabular-nums">{row.uu}</td>
                        <td className="px-3 py-2 text-right tabular-nums">{row.new_count}</td>
                        <td className="px-3 py-2 text-right tabular-nums">{row.returning_count}</td>
                        <td className="py-2 pl-2"><Split thin newShare={Math.round((row.new_count / count) * 100)} label={splitText(row.new_count, row.returning_count)} /></td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
        </SectionCard>
      )}

      <SectionCard title={t('analytics.player_analysis_title')}>
        <dl className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {sessions.map(([label, value]) => (
            <div key={label} className="min-w-0">
              <dt className="text-xs text-gray-600 dark:text-gray-300">{label}</dt>
              <dd className="text-lg font-extrabold text-gray-800 dark:text-white">{value}</dd>
            </div>
          ))}
        </dl>
      </SectionCard>

      <AdvancedSection title={t('analytics.pu_privacy_title')} contents={[t('analytics.pu_retention_days', { days: retentionDays })]}>
        <p className="flex items-start gap-2.5 text-sm text-gray-700 dark:text-gray-200">
          <ShieldCheck size={18} aria-hidden="true" className="mt-0.5 shrink-0 text-green-700 dark:text-green-300" />
          {t('analytics.pu_privacy_desc', { days: retentionDays })}
        </p>
        <p className="text-sm text-gray-600 dark:text-gray-300">{t('analytics.pu_salt_rotated_at', { time: saltRotatedAt ? formatIso(saltRotatedAt) : t('analytics.pu_salt_never_rotated') })}</p>
        <button type="button" onClick={() => setRotateConfirmOpen(true)} className="btn-plain inline-flex min-h-11 items-center gap-2 px-5 text-sm">
          <RotateCcw size={16} aria-hidden="true" /> {t('analytics.pu_rotate_salt_btn')}
        </button>
      </AdvancedSection>

      <ConfirmActionModal
        open={rotateConfirmOpen}
        tone="warning"
        title={t('analytics.pu_rotate_confirm_title')}
        description={t('analytics.pu_rotate_confirm_desc')}
        confirmLabel={t('analytics.pu_rotate_confirm_btn')}
        loading={rotating}
        onCancel={() => setRotateConfirmOpen(false)}
        onConfirm={() => void handleRotateSalt()}
      />
    </div>
  )
}
