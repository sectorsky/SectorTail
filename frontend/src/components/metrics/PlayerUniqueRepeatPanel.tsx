'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Player retention panel visualizing unique visitors, return rates, and play frequency distributions.
 * JA: ユニーク訪問者数、リピート率、およびプレイ頻度分布を可視化するプレイヤー定着分析パネル。
 */

import { useState, useEffect } from 'react'
import {
  ShieldCheck, Users, UserPlus,
  Clock, RotateCcw, AlertTriangle
} from 'lucide-react'
import toast from 'react-hot-toast'
import type { PlayerAnalysis, PlayerDetailSettings } from '@/types'
import { metricsApi } from '@/lib/api'
import { formatDuration } from '@/lib/metricsFormat'
import { extractErrorMessage } from '@/lib/utils'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'

/**
 * EN: Privacy-preserving player retention analytics panel with salted hash rotation.
 * JA: ソルト付きハッシュローテーションと定着率指標を備えたプライバシー配慮型プレイヤー分析パネル。
 */

interface Props {
  serverId: string
  data: PlayerAnalysis | null
  onReload: () => void
  t: (key: string, params?: Record<string, string | number>) => string
  fmtTime: (iso: string | null) => string
  fmtHour: (hour: number | null) => string
}

export default function PlayerUniqueRepeatPanel({
  serverId,
  data,
  onReload,
  t,
  fmtTime,
  fmtHour,
}: Props) {
  const [settings, setSettings] = useState<PlayerDetailSettings | null>(null)
  const [, setLoadingSettings] = useState(false)
  const [rotateConfirmOpen, setRotateConfirmOpen] = useState(false)
  const [rotating, setRotating] = useState(false)

  // EN: Fetch player retention settings to display configured retention days and salt rotation timestamps.
  // JA: 保持日数とソルト更新日時の表示用にプレイヤー分析設定を取得する。
  const fetchSettings = async () => {
    if (!serverId) return
    setLoadingSettings(true)
    try {
      const res = await metricsApi.playerAnalysisSettings(serverId)
      setSettings(res.data)
    } catch {
      // 権限不足または未対応時は null
      setSettings(null)
    } finally {
      setLoadingSettings(false)
    }
  }

  useEffect(() => {
    fetchSettings()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [serverId])

  // ソルト再生成ハンドラ (匿名化機構は維持)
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
  const nm = t('analytics.not_measured')

  const kpiBox = (label: string, value: string | number, icon: React.ReactNode, sub?: string) => (
    <div className="card-puffy p-4 flex flex-col justify-between min-w-0">
      <div className="flex items-center justify-between gap-2 text-gray-400 mb-1">
        <span className="text-[11px] font-bold truncate">{label}</span>
        <span className="shrink-0">{icon}</span>
      </div>
      <div className="text-xl sm:text-2xl font-black text-gray-800 dark:text-white truncate">
        {value}
      </div>
      {sub && <div className="text-[10px] text-gray-400 mt-1 truncate font-semibold">{sub}</div>}
    </div>
  )

  return (
    <div className="space-y-6" role="region" aria-label={t('analytics.tab_player_unique_repeat')}>
      {/* EN: Header status and privacy bar with salt rotation action. JA: ソルト再生成アクションを備えた上部ステータスおよびプライバシーバー。 */}
      <div className="card-puffy p-4 sm:p-5 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3 flex-wrap">
          <div className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-pastel-green/40 dark:bg-dream-surface text-green-700 dark:text-dream-neon-green border border-pastel-green dark:border-dream-border">
              <ShieldCheck size={14} />
              {t('analytics.pu_status_enabled')}
            </span>
          </div>
          <span className="text-xs text-gray-500 dark:text-gray-400 font-semibold">
            {t('analytics.pu_retention_days', { days: retentionDays })}
          </span>
          <span className="text-xs text-gray-400 font-medium">
            {t('analytics.pu_salt_rotated_at', {
              time: saltRotatedAt ? fmtTime(saltRotatedAt) : t('analytics.pu_salt_never_rotated'),
            })}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setRotateConfirmOpen(true)}
            className="px-3 py-1.5 rounded-xl text-xs font-bold bg-white dark:bg-dream-surface text-pastel-purple dark:text-dream-neon-purple border border-pastel-purple/40 dark:border-dream-border hover:bg-pastel-purple/10 dark:hover:bg-dream-bg transition-colors flex items-center gap-1.5 shadow-sm cursor-pointer"
          >
            <RotateCcw size={13} />
            <span>{t('analytics.pu_rotate_salt_btn')}</span>
          </button>
        </div>
      </div>

      {/* EN: Main player analytics dashboard view. JA: プレイヤー分析ダッシュボード表示領域。 */}
      <div className="space-y-6">
        {/* EN: KPI metrics card grid. JA: 主要業績指標 KPI カードグリッド。 */}
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 sm:gap-4">
          {kpiBox(t('analytics.pu_period_uu'), data?.period_uu ?? 0, <Users size={16} className="text-pastel-purple" />)}
          {kpiBox(t('analytics.pu_daily_uu'), data?.daily_uu ?? 0, <Users size={16} className="text-pastel-blue" />, t('analytics.pu_past_24h'))}
          {kpiBox(t('analytics.pu_weekly_uu'), data?.weekly_uu ?? 0, <Users size={16} className="text-pastel-green" />, t('analytics.pu_past_7d'))}
          {kpiBox(t('analytics.pu_monthly_uu'), data?.monthly_uu ?? 0, <Users size={16} className="text-pastel-yellow" />, t('analytics.pu_past_30d'))}
          {kpiBox(
            t('analytics.pu_avg_playtime'),
            data?.avg_playtime_seconds ? formatDuration(data.avg_playtime_seconds, t) : nm,
            <Clock size={16} className="text-pastel-pink" />
          )}
          {kpiBox(
            t('analytics.pu_new_players'),
            data?.new_players_count ?? 0,
            <UserPlus size={16} className="text-dream-neon-pink" />,
            `${t('analytics.pu_returning_players')}: ${data?.returning_players_count ?? 0}`
          )}
        </div>

        {/* 新規 vs リピーター比率パネル */}
        <div className="card-puffy p-5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-black text-gray-800 dark:text-white text-sm sm:text-base flex items-center gap-2">
              <YumekawaIcon name="refresh" tone="blue" size={16} />
              <span>{t('analytics.pu_title')}</span>
            </h3>
            <div className="flex items-center gap-4 text-xs font-bold">
              <span className="flex items-center gap-1.5 text-pastel-pink dark:text-dream-neon-pink">
                <span className="w-2.5 h-2.5 rounded-full bg-pastel-pink dark:bg-dream-neon-pink" />
                {t('analytics.pu_new_players')} ({newRatioPct}%)
              </span>
              <span className="flex items-center gap-1.5 text-pastel-blue dark:text-dream-neon-blue">
                <span className="w-2.5 h-2.5 rounded-full bg-pastel-blue dark:bg-dream-neon-blue" />
                {t('analytics.pu_returning_players')} ({returningRatioPct}%)
              </span>
            </div>
          </div>

          {/* 比率バー */}
          <div className="w-full h-4 rounded-full overflow-hidden flex bg-gray-200 dark:bg-dream-surface">
            <div
              style={{ width: `${newRatioPct}%` }}
              className="bg-pastel-pink dark:bg-dream-neon-pink transition-all duration-500 h-full"
              title={`${t('analytics.pu_new_players')}: ${newRatioPct}%`}
            />
            <div
              style={{ width: `${returningRatioPct}%` }}
              className="bg-pastel-blue dark:bg-dream-neon-blue transition-all duration-500 h-full"
              title={`${t('analytics.pu_returning_players')}: ${returningRatioPct}%`}
            />
          </div>
        </div>

        {/* 日次 UU 推移 */}
        {data?.daily_uu_trend && data.daily_uu_trend.length > 0 ? (
          <div className="card-puffy p-5 space-y-4">
            <h3 className="font-black text-gray-800 dark:text-white text-sm sm:text-base">
              {t('analytics.pu_trend_title')}
            </h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-pastel-blue/30 dark:border-dream-border text-gray-400 font-bold">
                    <th className="pb-2">{t('analytics.pu_trend_date')}</th>
                    <th className="pb-2 text-right">{t('analytics.pu_trend_total')}</th>
                    <th className="pb-2 text-right">{t('analytics.pu_new_players')}</th>
                    <th className="pb-2 text-right">{t('analytics.pu_returning_players')}</th>
                    <th className="pb-2 pl-4">{t('analytics.pu_new_ratio')} / {t('analytics.pu_returning_ratio')}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-pastel-blue/20 dark:divide-dream-border">
                  {data.daily_uu_trend.map((row) => {
                    const total = row.uu || (row.new_count + row.returning_count) || 1
                    const nPct = Math.round((row.new_count / total) * 100)
                    return (
                      <tr key={row.date} className="hover:bg-pastel-blue/10 dark:hover:bg-dream-surface/50 font-semibold">
                        <td className="py-2.5 text-gray-700 dark:text-gray-200">{row.date}</td>
                        <td className="py-2.5 text-right font-bold text-gray-900 dark:text-white">{row.uu}</td>
                        <td className="py-2.5 text-right text-pastel-pink dark:text-dream-neon-pink font-bold">{row.new_count}</td>
                        <td className="py-2.5 text-right text-pastel-blue dark:text-dream-neon-blue font-bold">{row.returning_count}</td>
                        <td className="py-2.5 pl-4 w-48">
                          <div className="w-full h-2.5 rounded-full overflow-hidden flex bg-gray-200 dark:bg-dream-surface">
                            <div style={{ width: `${nPct}%` }} className="bg-pastel-pink dark:bg-dream-neon-pink h-full" />
                            <div style={{ width: `${100 - nPct}%` }} className="bg-pastel-blue dark:bg-dream-neon-blue h-full" />
                          </div>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </div>
        ) : (
          <div className="card-puffy p-6 text-center text-xs text-gray-400 font-semibold">
            {t('analytics.pu_no_data_yet')}
          </div>
        )}

        {/* 基本セッション・同時接続分析 (同時表示) */}
        <div className="card-puffy p-4 sm:p-5">
          <h4 className="text-xs font-bold text-gray-400 uppercase tracking-wider mb-3">
            {t('analytics.player_analysis_title')}
          </h4>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs font-semibold">
            <div>
              <div className="text-gray-400 text-[11px]">{t('analytics.pa_avg')}</div>
              <div className="text-base font-black text-gray-800 dark:text-white mt-0.5">
                {data?.avg_concurrent ?? nm}
              </div>
            </div>
            <div>
              <div className="text-gray-400 text-[11px]">{t('analytics.pa_peak')}</div>
              <div className="text-base font-black text-gray-800 dark:text-white mt-0.5">
                {data?.peak_concurrent ?? nm}
              </div>
            </div>
            <div>
              <div className="text-gray-400 text-[11px]">{t('analytics.pa_peak_hour')}</div>
              <div className="text-base font-black text-gray-800 dark:text-white mt-0.5">
                {fmtHour(data?.peak_hour ?? null)}
              </div>
            </div>
            <div>
              <div className="text-gray-400 text-[11px]">{t('analytics.pa_sessions')}</div>
              <div className="text-base font-black text-gray-800 dark:text-white mt-0.5">
                {data?.session_count ?? 0}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* ソルト再生成の確認モーダル (匿名化機構は維持) */}
      {rotateConfirmOpen && (
        <div
          className="fixed inset-0 z-[10000] flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm"
          onClick={(e) => e.target === e.currentTarget && !rotating && setRotateConfirmOpen(false)}
        >
          <div className="card-puffy w-full max-w-sm p-6 space-y-4">
            <div className="flex items-center gap-2 text-amber-500">
              <AlertTriangle size={20} />
              <h3 className="font-black text-gray-800 dark:text-white text-base">
                {t('analytics.pu_rotate_confirm_title')}
              </h3>
            </div>
            <p className="text-xs text-gray-600 dark:text-gray-300 font-medium leading-relaxed">
              {t('analytics.pu_rotate_confirm_desc')}
            </p>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                disabled={rotating}
                onClick={() => setRotateConfirmOpen(false)}
                className="px-4 py-2 rounded-xl text-xs font-bold text-gray-500 hover:bg-gray-100 dark:hover:bg-dream-surface"
              >
                {t('common.cancel')}
              </button>
              <button
                type="button"
                disabled={rotating}
                onClick={handleRotateSalt}
                className="btn-puffy btn-puffy-violet px-4 py-2 rounded-xl text-xs font-black"
              >
                {rotating ? t('common.saving') : t('analytics.pu_rotate_confirm_btn')}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
