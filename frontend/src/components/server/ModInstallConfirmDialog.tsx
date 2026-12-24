'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Last step before installing: what goes in, which required mods come along, and anything to watch out for.
 * JA: 導入する直前の確認。入るもの、一緒に入れる前提 Mod、注意が必要な点を表示する。
 */
import { AlertTriangle, Download, ExternalLink } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import type { DependencyItem, ModDetailData, ModVersionItem } from '@/types/mods'

interface ModInstallConfirmDialogProps {
  modDetails: ModDetailData | null
  confirmVersion: ModVersionItem
  resolvingDeps: boolean
  resolvedDeps: DependencyItem[]
  depSelection: Record<string, boolean>
  toggleDep: (key: string) => void
  onConfirm: () => void
  onCancel: () => void
  installing: boolean
  isClientOnly?: boolean
}

export default function ModInstallConfirmDialog({
  modDetails, confirmVersion, resolvingDeps, resolvedDeps, depSelection, toggleDep, onConfirm, onCancel, installing, isClientOnly,
}: ModInstallConfirmDialogProps) {
  const { t } = useI18n()
  const primaryFile = confirmVersion.files?.find((file) => file.primary) || confirmVersion.files?.[0]
  const isDownloadable = Boolean(primaryFile?.url) && primaryFile?.downloadable !== false
  const websiteUrl = modDetails?.website_url?.trim() ?? ''
  const showDependencies = Boolean(confirmVersion.dependencies?.length) || resolvingDeps || resolvedDeps.length > 0

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="custom-scrollbar min-h-0 flex-1 space-y-4 overflow-y-auto overscroll-contain pb-4">
        <div className="rounded-2xl border-2 border-pastel-blue/40 px-4 py-3.5 dark:border-dream-border">
          <p className="text-base font-bold text-gray-800 dark:text-white">{modDetails?.title}</p>
          <p className="break-words text-sm text-gray-600 dark:text-gray-300">{confirmVersion.name}</p>
        </div>

        {isClientOnly && (
          <p className="flex items-start gap-3 rounded-2xl border border-amber-300/70 bg-amber-50 px-4 py-3 text-sm font-bold text-amber-900 dark:border-amber-700/50 dark:bg-amber-900/20 dark:text-dream-neon-yellow">
            <AlertTriangle size={19} aria-hidden="true" className="mt-0.5 shrink-0" />
            {t('api.mods.client_only_warning')}
          </p>
        )}

        {!isDownloadable && (
          <div className="space-y-2.5 rounded-2xl border border-amber-300/70 bg-amber-50 px-4 py-3.5 text-sm dark:border-amber-700/50 dark:bg-amber-900/20">
            <p className="font-bold text-amber-900 dark:text-dream-neon-yellow">{t('api.mods.external_download_required')}</p>
            <p className="text-gray-700 dark:text-gray-200">{t('api.mods.external_dl_hint')}</p>
            {/^https?:\/\//i.test(websiteUrl) && (
              <a href={websiteUrl} target="_blank" rel="noreferrer noopener" className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
                <ExternalLink size={16} aria-hidden="true" />
                {modDetails?.provider === 'curseforge' ? t('api.mods.open_in_curseforge') : t('mods.open_official_page')}
              </a>
            )}
          </div>
        )}

        {showDependencies && (
          <section className="space-y-2">
            <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('api.mods.dependencies')}</h3>
            {resolvingDeps ? (
              <p className="flex items-center gap-2.5 text-sm text-gray-600 dark:text-gray-300">
                <LoadingSpinner size="sm" hideText className="py-0" />
                {t('api.mods.resolving_deps')}
              </p>
            ) : resolvedDeps.length === 0 ? (
              <p className="text-sm text-gray-600 dark:text-gray-300">{t('api.mods.manual_deps')}</p>
            ) : (
              <ul className="space-y-2">
                {resolvedDeps.map((dep, index) => {
                  const key = dep.project_id || dep.filename
                  const checked = Boolean(depSelection[key])
                  const skipped = !checked && dep.type === 'required' && !dep.already_installed
                  return (
                    <li key={`${key}-${index}`}>
                      <label className="flex min-h-11 cursor-pointer items-start gap-3 rounded-2xl border border-pastel-blue/40 px-4 py-2.5 dark:border-dream-border">
                        <input type="checkbox" checked={checked} onChange={() => toggleDep(key)} className="mt-0.5 h-5 w-5 shrink-0 accent-blue-500" />
                        <span className="min-w-0 flex-1">
                          <span className="block break-words text-sm font-bold text-gray-800 dark:text-white">{dep.title || dep.filename}</span>
                          <span className="block text-xs text-gray-600 dark:text-gray-300">
                            {dep.already_installed
                              ? t('api.mods.already_installed')
                              : dep.type === 'required'
                                ? t('mods.dependency_required')
                                : dep.type === 'optional'
                                  ? t('mods.dependency_optional')
                                  : dep.type}
                          </span>
                          {skipped && <span role="alert" className="block text-sm font-bold text-red-600 dark:text-red-300">{t('api.mods.warn_skipped_dep')}</span>}
                        </span>
                      </label>
                    </li>
                  )
                })}
              </ul>
            )}
          </section>
        )}
        <p className="text-sm text-gray-600 dark:text-gray-300">{t('api.mods.confirm_install_desc')}</p>
      </div>

      <div className="flex flex-wrap justify-end gap-3 border-t border-pastel-blue/30 pt-4 dark:border-dream-border">
        <button type="button" onClick={onCancel} disabled={installing} className="btn-plain min-h-11 px-5 text-sm disabled:opacity-50">
          {t('common.cancel')}
        </button>
        <button type="button" onClick={onConfirm} disabled={installing || resolvingDeps || !isDownloadable} className="btn-puffy inline-flex min-h-11 items-center justify-center gap-2 px-6 text-sm disabled:cursor-not-allowed disabled:opacity-50">
          {installing ? <LoadingSpinner size="sm" hideText className="py-0" /> : <Download size={17} aria-hidden="true" />}
          {!isDownloadable ? t('api.mods.manual_dl_required') : installing ? t('api.mods.installing') : t('mods.install')}
        </button>
      </div>
    </div>
  )
}
