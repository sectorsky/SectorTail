'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Online update card providing version check against GitHub releases and one-click update initiation.
 * JA: GitHub リリースに対する更新確認およびワンクリック更新の実行を担当するカードコンポーネント。
 */
import {
  ArrowRight,
  ArrowUpCircle,
  CheckCircle2,
  CloudOff,
  Container,
  ExternalLink,
  RefreshCw,
  Server,
  Sparkles,
} from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import ReleaseNotesBox from '@/components/admin/update/ReleaseNotesBox'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { appInfo } from '@/lib/appInfo'
import type { SystemUpdateCheckResponse } from '@/types'

interface OnlineUpdateCardProps {
  info: SystemUpdateCheckResponse | null
  checking: boolean
  isBusy: boolean
  onCheckNow: () => void
  onRequestOnlineUpdate: () => void
}

export default function OnlineUpdateCard({
  info,
  checking,
  isBusy,
  onCheckNow,
  onRequestOnlineUpdate,
}: OnlineUpdateCardProps) {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()

  const currentVersion = info?.current_version || appInfo.version
  const latestVersion = info?.latest_version || currentVersion
  const hasUpdate = Boolean(info?.has_update)
  const isOffline = Boolean(info?.is_offline)
  const isContainer = Boolean(info?.is_container)
  const releasePublished = Boolean(info?.release_published)
  const runningCount = info?.running_servers_count ?? 0

  return (
    <section className="card-puffy p-6 space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <ArrowUpCircle size={22} className="text-blue-500 dark:text-dream-neon-blue flex-shrink-0" />
            <h2 className="text-lg font-black text-gray-800 dark:text-white">
              {t('update.online.title')}
            </h2>
            {isContainer && (
              <span className="inline-flex items-center gap-1 rounded-full border border-pastel-blue/70 dark:border-dream-neon-blue/50 bg-pastel-blue/30 dark:bg-dream-neon-blue/20 px-2.5 py-0.5 text-[11px] font-black text-blue-700 dark:text-dream-neon-blue">
                <Container size={12} />
                {t('update.container.badge')}
              </span>
            )}
          </div>
          <p className="text-xs font-semibold text-gray-500 dark:text-gray-400">
            {t('update.online.desc')}
          </p>
        </div>

        <button
          type="button"
          onClick={onCheckNow}
          disabled={checking || isBusy}
          className="btn-puffy inline-flex items-center gap-2 px-4 py-2.5 text-sm font-black text-gray-800 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <RefreshCw size={15} className={checking ? 'animate-spin' : ''} />
          <span>{checking ? t('update.online.checking_btn') : t('update.online.check_btn')}</span>
        </button>
      </div>

      {/* バージョン比較パネル */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div className="rounded-2xl border border-pastel-blue/40 dark:border-dream-border bg-pastel-blue/10 dark:bg-dream-bg/60 p-4">
          <p className="text-xs font-black uppercase tracking-wider text-gray-400 dark:text-gray-400">
            {t('update.online.current_version')}
          </p>
          <p className="mt-1 text-2xl font-black text-gray-800 dark:text-white">
            v{currentVersion}
          </p>
        </div>

        <div
          className={`rounded-2xl border p-4 ${
            hasUpdate
              ? 'border-amber-300/80 dark:border-dream-neon-yellow/50 bg-pastel-yellow/60 dark:bg-dream-neon-yellow/10'
              : 'border-pastel-blue/40 dark:border-dream-border bg-pastel-blue/10 dark:bg-dream-bg/60'
          }`}
        >
          <div className="flex items-center justify-between gap-2">
            <p className="text-xs font-black uppercase tracking-wider text-gray-400 dark:text-gray-400">
              {t('update.online.latest_version')}
            </p>
            {hasUpdate && (
              <span className="inline-flex items-center gap-1 rounded-full bg-pastel-yellow dark:bg-dream-neon-yellow/25 px-2.5 py-0.5 text-[11px] font-black text-amber-800 dark:text-dream-neon-yellow shadow-sm">
                <Sparkles size={11} />
                {t('update.badge_available')}
              </span>
            )}
          </div>
          <p className="mt-1 text-2xl font-black text-gray-800 dark:text-white">
            {isOffline
              ? t('update.online.version_offline')
              : !releasePublished && info
                ? `v${currentVersion}`
                : `v${latestVersion}`}
          </p>
        </div>
      </div>

      {/* EN: Check timestamp and running server count. JA: チェック日時および稼働中サーバー数。 */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-semibold text-gray-500 dark:text-gray-400">
        <span>
          {info?.checked_at
            ? t('update.online.last_checked', { time: formatDateTZ(info.checked_at) })
            : t('update.online.not_checked_yet')}
        </span>
        {runningCount > 0 && (
          <span className="inline-flex items-center gap-1.5 rounded-full bg-pastel-green/40 dark:bg-dream-neon-green/15 px-3 py-1 text-xs font-bold text-emerald-800 dark:text-dream-neon-green">
            <Server size={12} />
            {t('update.online.running_servers_badge', { count: runningCount })}
          </span>
        )}
      </div>

      {isContainer && (
        /* EN: Container-managed update notice directing operators to recreate container image instead of self-modifying ZIP apply.
           JA: コンテナ実行時に自己書き換え更新を抑止し、イメージ再作成手順を案内するコンテナ専用パネル。 */
        <div className="rounded-2xl border border-pastel-blue/60 dark:border-dream-neon-blue/40 bg-pastel-blue/15 dark:bg-dream-neon-blue/10 p-4 space-y-2.5 shadow-sm">
          <div className="flex items-start gap-3">
            <Container size={20} className="text-blue-600 dark:text-dream-neon-blue flex-shrink-0 mt-0.5" />
            <div className="space-y-1 min-w-0">
              <p className="text-sm font-black text-gray-800 dark:text-white">
                {t('update.container.notice_title')}
              </p>
              <p className="text-xs font-semibold leading-relaxed text-gray-600 dark:text-gray-300">
                {t('update.container.notice_desc')}
              </p>
            </div>
          </div>
          <div className="space-y-1">
            <p className="text-[11px] font-black text-gray-500 dark:text-gray-400">
              {t('update.container.command_label')}
            </p>
            <div className="rounded-xl bg-gray-900 dark:bg-dream-bg px-3 py-2">
              <code className="font-mono text-xs font-bold text-green-300 select-all">
                docker compose pull &amp;&amp; docker compose up -d
              </code>
            </div>
          </div>
        </div>
      )}

      {checking && !info ? (
        <LoadingSpinner size="md" message={t('update.online.checking_btn')} />
      ) : isOffline ? (
        /* EN: Offline guidance banner directing to manual ZIP updates. JA: 手動ZIP更新へ誘導するオフライン案内バナー。 */
        <div className="rounded-2xl border border-pastel-blue/60 dark:border-dream-neon-blue/40 bg-pastel-blue/20 dark:bg-dream-neon-blue/10 p-4 flex items-start gap-3">
          <CloudOff size={20} className="text-blue-600 dark:text-dream-neon-blue flex-shrink-0 mt-0.5" />
          <div className="space-y-1 min-w-0">
            <p className="text-sm font-black text-gray-800 dark:text-white">
              {t('update.online.offline_banner_title')}
            </p>
            <p className="text-xs font-semibold leading-relaxed text-gray-600 dark:text-gray-300">
              {t('update.online.offline_banner_desc')}
            </p>
          </div>
        </div>
      ) : hasUpdate && info ? (
        /* 更新ありパネル */
        <div className="rounded-3xl border border-pastel-pink/60 dark:border-dream-neon-pink/40 bg-pastel-pink/15 dark:bg-dream-surface/70 p-5 space-y-4 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <div className="flex items-center gap-2 text-base font-black text-gray-800 dark:text-white">
                <span>{info.release_name || `v${info.latest_version}`}</span>
                <span className="inline-flex items-center gap-1 rounded-full bg-white/80 dark:bg-dream-bg px-2.5 py-0.5 text-xs font-bold text-gray-700 dark:text-gray-200">
                  v{currentVersion} <ArrowRight size={12} /> v{latestVersion}
                </span>
              </div>
              {info.published_at && (
                <p className="mt-0.5 text-xs font-semibold text-gray-500 dark:text-gray-400">
                  {t('update.online.published_at', { time: formatDateTZ(info.published_at) })}
                </p>
              )}
            </div>

            {info.html_url && /^https?:\/\//i.test(info.html_url) && (
              <a
                href={info.html_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 rounded-2xl bg-white/90 dark:bg-dream-bg px-3.5 py-2 text-xs font-black text-blue-600 dark:text-dream-neon-blue shadow-sm hover:opacity-85 transition-opacity"
              >
                <span>{t('update.online.view_release_link')}</span>
                <ExternalLink size={13} />
              </a>
            )}
          </div>

          <div className="space-y-1.5">
            <p className="text-xs font-black uppercase tracking-wider text-gray-500 dark:text-gray-300">
              {t('update.online.release_notes_label')}
            </p>
            <ReleaseNotesBox
              markdown={info.release_notes}
              emptyLabel={t('update.online.no_release_notes')}
            />
          </div>

          {!isContainer && (
            <div className="pt-1 flex justify-end">
              <button
                type="button"
                onClick={onRequestOnlineUpdate}
                disabled={isBusy}
                className="btn-puffy btn-puffy-green inline-flex items-center gap-2 px-6 py-3 text-sm font-black text-gray-800 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <Sparkles size={16} />
                <span>{t('update.online.apply_btn')}</span>
              </button>
            </div>
          )}
        </div>
      ) : (
        /* EN: Up-to-date or unreleased state notification. JA: 最新状態またはリリース未公開状態の通知。 */
        <div className="rounded-2xl border border-pastel-green/60 dark:border-dream-neon-green/30 bg-pastel-green/20 dark:bg-dream-neon-green/10 p-4 flex items-center gap-3">
          <CheckCircle2 size={20} className="text-emerald-600 dark:text-dream-neon-green flex-shrink-0" />
          <div className="min-w-0">
            <p className="text-sm font-black text-gray-800 dark:text-white">
              {info && !releasePublished
                ? t('update.online.no_published_release_title')
                : t('update.online.up_to_date_title')}
            </p>
            <p className="text-xs font-semibold text-gray-600 dark:text-gray-300">
              {info && !releasePublished
                ? t('update.online.no_published_release_desc')
                : t('update.online.up_to_date_desc', { version: currentVersion })}
            </p>
          </div>
        </div>
      )}
    </section>
  )
}
