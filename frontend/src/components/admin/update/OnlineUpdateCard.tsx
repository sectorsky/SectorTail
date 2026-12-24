'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Answers "is there a new version?" first, and offers the update right there when there is one.
 * JA: 「新しいバージョンはあるか」を最初に答え、ある場合はその場で更新できるようにするカード。
 */
import { ArrowUpCircle, CheckCircle2, CloudOff, ExternalLink, RefreshCw } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import ReleaseNotesBox from '@/components/admin/update/ReleaseNotesBox'
import CopyField from '@/components/ui/CopyField'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { appInfo } from '@/lib/appInfo'
import { cn } from '@/lib/utils'
import type { SystemUpdateCheckResponse } from '@/types'

const CONTAINER_COMMAND = 'docker compose pull && docker compose up -d'
const TONES = {
  update: { icon: ArrowUpCircle, badge: 'bg-pastel-pink/50 text-ink dark:bg-dream-neon-pink/25 dark:text-dream-neon-pink' },
  offline: { icon: CloudOff, badge: 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-200' },
  current: { icon: CheckCircle2, badge: 'bg-pastel-green/60 text-emerald-800 dark:bg-dream-neon-green/20 dark:text-dream-neon-green' },
} as const

interface OnlineUpdateCardProps {
  info: SystemUpdateCheckResponse | null
  checking: boolean
  isBusy: boolean
  onCheckNow: () => void
  onRequestOnlineUpdate: () => void
}

export default function OnlineUpdateCard({ info, checking, isBusy, onCheckNow, onRequestOnlineUpdate }: OnlineUpdateCardProps) {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const currentVersion = info?.current_version || appInfo.version

  if (!info) {
    return (
      <section className="card-puffy space-y-4 p-5 sm:p-6">
        {checking ? <LoadingSpinner message={t('update.online.checking_btn')} className="py-8" /> : (
          <>
            <p className="text-base font-bold text-gray-800 dark:text-white">{t('update.online.not_checked_yet', { version: currentVersion })}</p>
            <button type="button" onClick={onCheckNow} disabled={isBusy} className="btn-puffy min-h-11 px-5 text-sm disabled:opacity-50">{t('update.online.check_btn')}</button>
          </>
        )}
      </section>
    )
  }

  const { has_update: hasUpdate, is_offline: isOffline, is_container: isContainer, release_published: published } = info
  const state = isOffline ? 'offline' : hasUpdate ? 'update' : 'current'
  const { icon: StateIcon, badge } = TONES[state]
  const title = isOffline
    ? t('update.online.offline_banner_title')
    : hasUpdate
      ? t('update.online.available_title', { version: info.latest_version })
      : t(published ? 'update.online.up_to_date_title' : 'update.online.no_published_release_title')
  const description = isOffline
    ? t(isContainer ? 'update.online.offline_banner_desc_container' : 'update.online.offline_banner_desc')
    : hasUpdate
      ? t('update.online.available_desc', { version: currentVersion })
      : t(published ? 'update.online.up_to_date_desc' : 'update.online.no_published_release_desc', { version: currentVersion })
  const releaseUrl = info.html_url && /^https?:\/\//i.test(info.html_url) ? info.html_url : null

  return (
    <section className="card-puffy space-y-5 p-5 sm:p-6">
      <div className="flex items-start gap-4">
        <span className={cn('flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl', badge)}>
          <StateIcon size={26} aria-hidden="true" />
        </span>
        <div className="min-w-0 space-y-1">
          <h2 className="text-xl font-black leading-snug text-gray-800 dark:text-white">{title}</h2>
          <p className="text-sm text-gray-600 dark:text-gray-300">{description}</p>
        </div>
      </div>

      {isContainer && (
        <div className="space-y-3 rounded-2xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
          <p className="text-sm text-gray-700 dark:text-gray-200">{t('update.container.notice_desc')}</p>
          <CopyField label={t('update.container.command_label')} value={CONTAINER_COMMAND} />
        </div>
      )}

      <div className="flex flex-wrap items-center gap-3">
        {hasUpdate && !isOffline && !isContainer && (
          <button type="button" onClick={onRequestOnlineUpdate} disabled={isBusy} className="btn-puffy inline-flex min-h-12 items-center gap-2 px-6 text-base disabled:opacity-50">
            <ArrowUpCircle size={19} aria-hidden="true" /> {t('update.online.apply_btn')}
          </button>
        )}
        <button type="button" onClick={onCheckNow} disabled={checking || isBusy} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
          <RefreshCw size={16} aria-hidden="true" className={checking ? 'animate-spin' : undefined} />
          {t(checking ? 'update.online.checking_btn' : 'update.online.check_btn')}
        </button>
        {info.checked_at && <span className="text-sm text-gray-600 dark:text-gray-300">{t('update.online.last_checked', { time: formatDateTZ(info.checked_at) })}</span>}
      </div>

      {hasUpdate && !isOffline && (
        <div className="space-y-2.5">
          <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
            <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('update.online.release_notes_label')}</h3>
            {info.published_at && <span className="text-sm text-gray-600 dark:text-gray-300">{t('update.online.published_at', { time: formatDateTZ(info.published_at) })}</span>}
          </div>
          {info.release_name && <p className="text-sm font-bold text-gray-700 dark:text-gray-200">{info.release_name}</p>}
          <ReleaseNotesBox markdown={info.release_notes} emptyLabel={t('update.online.no_release_notes')} />
          {releaseUrl && (
            <a href={releaseUrl} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center gap-1.5 text-sm font-bold text-blue-600 underline-offset-4 hover:underline dark:text-dream-neon-blue">
              {t('update.online.view_release_link')} <ExternalLink size={16} aria-hidden="true" />
            </a>
          )}
        </div>
      )}
    </section>
  )
}
