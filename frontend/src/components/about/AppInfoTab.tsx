'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: What SectorTail is, its version, and the terms it is offered under.
 * JA: SectorTail の紹介、バージョン、利用条件。
 */
import Link from 'next/link'
import { ExternalLink } from 'lucide-react'
import LegalNotices from '@/components/about/LegalNotices'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useSystemUpdateCheck } from '@/hooks/useSystemUpdateCheck'
import { appInfo, resolveLocalizedText, type AppInfo } from '@/lib/appInfo'

function withDefaults(stored?: Partial<AppInfo>): AppInfo {
  return {
    ...appInfo,
    ...stored,
    copyright: { ...appInfo.copyright, ...stored?.copyright },
    tagline: { ...appInfo.tagline, ...stored?.tagline },
    description: { ...appInfo.description, ...stored?.description },
    license: { ...appInfo.license, ...stored?.license, summary: { ...appInfo.license.summary, ...stored?.license?.summary } },
    legal: {
      disclaimer: { ...appInfo.legal?.disclaimer, ...stored?.legal?.disclaimer },
      trademarks: { ...appInfo.legal?.trademarks, ...stored?.legal?.trademarks },
      artwork: stored?.legal?.artwork ?? appInfo.legal?.artwork,
    },
  }
}

export default function AppInfoTab({ stored, onNavigate }: { stored?: Partial<AppInfo>; onNavigate: () => void }) {
  const { t, lang } = useI18n()
  const { user } = useAuth()
  const { info: update } = useSystemUpdateCheck()
  const app = withDefaults(stored)
  const isAdmin = Boolean(user?.is_active && user.role === 'admin')

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex min-w-0 items-center gap-4">
          <img src={app.logo} alt="" className="h-16 w-16 shrink-0 object-contain" />
          <div className="min-w-0">
            <p className="text-2xl font-extrabold text-gray-800 dark:text-white">{app.name}</p>
            <p className="text-sm text-gray-600 dark:text-gray-300">v{update?.current_version || app.version} / © {app.copyright.year} {app.copyright.holder}</p>
          </div>
        </div>
        {isAdmin && (
          <Link href="/admin/update" onClick={onNavigate} className={`${update?.has_update ? 'btn-puffy' : 'btn-plain'} inline-flex min-h-11 items-center px-5 text-sm`}>
            {update?.has_update ? t('about.update_available', { version: update.latest_version }) : t('about.open_system_update')}
          </Link>
        )}
      </div>
      <div className="space-y-1.5">
        <p className="text-base font-extrabold text-gray-800 dark:text-white">{resolveLocalizedText(app.tagline, lang)}</p>
        <p className="text-sm leading-relaxed text-gray-700 dark:text-gray-200">{resolveLocalizedText(app.description, lang)}</p>
      </div>
      <section className="space-y-1.5">
        <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('about.app_license_heading')}</h3>
        <p className="text-sm font-bold text-gray-700 dark:text-gray-200">
          {(lang.startsWith('ja') && app.license.name_ja) || app.license.name} ({app.license.spdx})
        </p>
        <p className="whitespace-pre-line text-sm leading-relaxed text-gray-700 dark:text-gray-200">{resolveLocalizedText(app.license.summary, lang)}</p>
        {app.license.url && (
          <a href={app.license.url} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center gap-1.5 text-sm font-bold text-blue-600 underline-offset-4 [overflow-wrap:anywhere] hover:underline dark:text-dream-neon-blue">
            {t('about.read_license')} <ExternalLink size={16} aria-hidden="true" className="shrink-0" />
          </a>
        )}
      </section>
      <LegalNotices legal={app.legal} lang={lang} />
      <div className="flex flex-wrap gap-2.5">
        <Link href="/support" onClick={onNavigate} className="btn-plain inline-flex min-h-11 items-center px-4 text-sm">{t('nav.support')}</Link>
        <Link href="/contributors" onClick={onNavigate} className="btn-plain inline-flex min-h-11 items-center px-4 text-sm">{t('nav.contributors')}</Link>
      </div>
    </div>
  )
}
