'use client'
import { useState, useEffect, useMemo } from 'react'
import {
  ShieldCheck, ShieldAlert, Users, UserPlus, UserCheck,
  Clock, RotateCcw, Settings, AlertTriangle
} from 'lucide-react'
import toast from 'react-hot-toast'
import type { PlayerAnalysis, PlayerDetailSettings } from '@/types'
import { metricsApi } from '@/lib/api'
import { formatDuration } from '@/lib/metricsFormat'
import { extractErrorMessage } from '@/lib/utils'
import PrivacyConsentModal from './PrivacyConsentModal'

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
  const [loadingSettings, setLoadingSettings] = useState(false)
  const [modalOpen, setModalOpen] = useState(false)
  const [rotateConfirmOpen, setRotateConfirmOpen] = useState(false)
  const [rotating, setRotating] = useState(false)

  // 設定読み込み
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
  }, [serverId])

  // 設定保存ハンドラ
  const handleSaveSettings = async (enabled: boolean) => {
    try {
      await metricsApi.updatePlayerAnalysisSettings(serverId, { enabled })
      toast.success(t('analytics.pu_settings_updated'))
      await fetchSettings()
      onReload()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    }
  }

  // ソルト再生成ハンドラ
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

  const isEnabled = data?.detailed_analytics_enabled ?? settings?.enabled ?? false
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
      {/* 上部ステータス & プライバシーバー */}
      <div className="card-puffy p-4 sm:p-5 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3 flex-wrap">
          <div className="flex items-center gap-2">
            {isEnabled ? (
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-pastel-green/40 dark:bg-dream-surface text-green-700 dark:text-dream-neon-green border border-pastel-green dark:border-dream-border">
                <ShieldCheck size={14} />
                {t('analytics.pu_status_enabled')}
              </span>
            ) : (
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-amber-100/70 dark:bg-dream-surface text-amber-700 dark:text-dream-neon-yellow border border-amber-300 dark:border-dream-border">
                <ShieldAlert size={14} />
                {t('analytics.pu_status_disabled')}
              </span>
            )}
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
          {isEnabled && (
            <button
              type="button"
              onClick={() => setRotateConfirmOpen(true)}
              className="px-3 py-1.5 rounded-xl text-xs font-bold bg-white dark:bg-dream-surface text-pastel-purple dark:text-dream-neon-purple border border-pastel-purple/40 dark:border-dream-border hover:bg-pastel-purple/10 dark:hover:bg-dream-bg transition-colors flex items-center gap-1.5 shadow-sm cursor-pointer"
            >
              <RotateCcw size={13} />
              <span>{t('analytics.pu_rotate_salt_btn')}</span>
            </button>
          )}
          <button
            type="button"
            onClick={() => setModalOpen(true)}
            className="btn-puffy-purple px-3.5 py-1.5 rounded-xl text-xs font-bold flex items-center gap-1.5 cursor-pointer shadow-btn"
          >
            <Settings size={13} />
            <span>{t('analytics.pu_settings_btn')}</span>
          </button>
        </div>
      </div>

      {/* 収集無効・未同意の場合 */}
      {!isEnabled ? (
        <div className="card-puffy p-8 text-center max-w-xl mx-auto space-y-4 my-8">
          <div className="w-16 h-16 rounded-3xl bg-pastel-blue/30 dark:bg-dream-surface flex items-center justify-center mx-auto text-pastel-purple dark:text-dream-neon-purple shadow-puffy">
            <ShieldCheck size={32} />
          </div>
          <h3 className="text-lg font-black text-gray-800 dark:text-white">
            {t('analytics.pu_unconsented_title')}
          </h3>
          <p className="text-xs sm:text-sm text-gray-500 dark:text-gray-400 leading-relaxed max-w-md mx-auto font-medium">
            {t('analytics.pu_unconsented_desc')}
          </p>
          <div className="pt-2">
            <button
              type="button"
              onClick={() => setModalOpen(true)}
              className="btn-puffy-purple px-6 py-2.5 rounded-2xl text-sm font-black shadow-btn cursor-pointer inline-flex items-center gap-2"
            >
              <ShieldCheck size={16} />
              <span>{t('analytics.pu_enable_consent_btn')}</span>
            </button>
          </div>
        </div>
      ) : (
        /* 収集有効の場合のダッシュボード */
        <div className="space-y-6">
          {/* KPI カードグリッド */}
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 sm:gap-4">
            {kpiBox(t('analytics.pu_period_uu'), data?.period_uu ?? 0, <Users size={16} className="text-pastel-purple" />)}
            {kpiBox(t('analytics.pu_daily_uu'), data?.daily_uu ?? 0, <Users size={16} className="text-pastel-blue" />, 'Past 24h')}
            {kpiBox(t('analytics.pu_weekly_uu'), data?.weekly_uu ?? 0, <Users size={16} className="text-pastel-green" />, 'Past 7d')}
            {kpiBox(t('analytics.pu_monthly_uu'), data?.monthly_uu ?? 0, <Users size={16} className="text-pastel-yellow" />, 'Past 30d')}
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
            <div className="flex items-center justify-between">
              <h3 className="font-black text-gray-800 dark:text-white text-sm sm:text-base flex items-center gap-2">
                <span>🔄</span>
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
      )}

      {/* プライバシー同意モーダル */}
      <PrivacyConsentModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        currentEnabled={isEnabled}
        retentionDays={retentionDays}
        onSave={handleSaveSettings}
      />

      {/* ソルト再生成の確認モーダル */}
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
                className="btn-puffy-purple px-4 py-2 rounded-xl text-xs font-black"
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

