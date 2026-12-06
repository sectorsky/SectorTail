'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Confirmation dialog resolving and selecting optional dependencies prior to mod installation.
 * JA: MOD インストール前に依存関係を自動解決し、同梱対象を選択・確認するダイアログ。
 */

import React from 'react'
import { Download, ExternalLink, CheckSquare, Square, AlertTriangle } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import LoadingSpinner from '@/components/LoadingSpinner'
import { ModDetailData, ModVersionItem, DependencyItem } from '@/types/mods'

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
  modDetails,
  confirmVersion,
  resolvingDeps,
  resolvedDeps,
  depSelection,
  toggleDep,
  onConfirm,
  onCancel,
  installing,
  isClientOnly,
}: ModInstallConfirmDialogProps) {
  const { t } = useI18n()

  const primaryFile = confirmVersion.files?.find((f) => f.primary) || confirmVersion.files?.[0]
  const isDownloadable = primaryFile ? primaryFile.downloadable !== false && Boolean(primaryFile.url) : false

  return (
    <div className="p-6 space-y-4 flex-1 overflow-y-auto">
      <div className="space-y-1">
        <h3 className="text-xl font-black text-gray-800 dark:text-gray-100">{t('api.mods.confirm_install')}</h3>
        <p className="text-xs sm:text-sm text-gray-600 dark:text-gray-300">
          {t('api.mods.confirm_install_desc')}
        </p>
      </div>

      {isClientOnly && (
        <div className="p-3.5 rounded-2xl bg-pastel-yellow/40 dark:bg-dream-surface border border-pastel-yellow dark:border-dream-border text-sm flex items-start gap-2.5 text-gray-800 dark:text-gray-100">
          <AlertTriangle size={18} className="text-amber-500 dark:text-dream-neon-yellow flex-shrink-0 mt-0.5" />
          <div className="space-y-0.5">
            <p className="font-bold">{t('api.mods.client_only_warning')}</p>
          </div>
        </div>
      )}

      <div className="p-4 bg-pastel-blue/10 dark:bg-dream-surface/50 rounded-2xl border border-pastel-blue/30 dark:border-dream-border">
        <p className="font-bold text-gray-800 dark:text-gray-100">
          {modDetails?.title} - {confirmVersion.name}
        </p>

        {!isDownloadable && (
          <div className="mt-3 p-3.5 rounded-2xl bg-pastel-pink/30 dark:bg-dream-surface border border-pastel-pink/40 dark:border-dream-border text-sm space-y-2">
            <p className="font-bold text-rose-800 dark:text-dream-neon-pink">
              {t('api.mods.external_download_required')}
            </p>
            <p className="text-gray-600 dark:text-gray-300 text-xs">
              {t('api.mods.external_dl_hint')}
            </p>
            {modDetails?.website_url && /^https?:\/\//i.test(modDetails.website_url.trim()) && (
              <a
                href={modDetails.website_url.trim()}
                target="_blank"
                rel="noreferrer noopener"
                className="btn-puffy inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold text-gray-800 dark:text-gray-100"
              >
                <ExternalLink size={14} />
                {modDetails?.provider === 'curseforge' ? t('api.mods.open_in_curseforge') : t('mods.open_official_page')}
              </a>
            )}
          </div>
        )}

        {confirmVersion.dependencies && confirmVersion.dependencies.length > 0 && (
          <div className="mt-4">
            <p className="font-bold text-sm text-gray-800 dark:text-gray-200 mb-2">
              {t('api.mods.dependencies')}
            </p>

            {resolvingDeps ? (
              <div className="flex items-center gap-2 text-sm text-gray-500">
                <LoadingSpinner size="sm" hideText className="py-0" />
                <span>{t('api.mods.resolving_deps')}</span>
              </div>
            ) : resolvedDeps.length > 0 ? (
              <div className="space-y-2">
                {resolvedDeps.map((dep: DependencyItem, i: number) => {
                  const key = dep.project_id || dep.filename
                  const isRequired = dep.type === 'required'
                  const selected = depSelection[key]
                  const isAlreadyInstalled = Boolean(dep.already_installed)

                  return (
                    <div key={i} className="flex items-center gap-2 text-sm text-gray-700 dark:text-gray-300 flex-wrap">
                      <button
                        type="button"
                        onClick={() => toggleDep(key)}
                        className={`p-1 rounded transition-colors ${selected ? 'text-blue-600 dark:text-dream-neon-blue' : 'text-gray-400'}`}
                      >
                        {selected ? <CheckSquare size={18} /> : <Square size={18} />}
                      </button>
                      <span className={!selected && isRequired && !isAlreadyInstalled ? 'text-rose-500 font-bold' : ''}>
                        {dep.filename} {dep.type ? `(${dep.type})` : ''}
                      </span>
                      {isAlreadyInstalled && (
                        <span className="text-xs px-2 py-0.5 rounded-full font-bold bg-pastel-green/40 text-emerald-800 dark:text-dream-neon-green dark:bg-dream-neon-green/20">
                          {t('api.mods.already_installed')}
                        </span>
                      )}
                      {!selected && isRequired && !isAlreadyInstalled && (
                        <span className="text-xs text-rose-500 font-bold ml-1">
                          {t('api.mods.warn_skipped_dep')}
                        </span>
                      )}
                    </div>
                  )
                })}
              </div>
            ) : (
              <p className="text-sm text-gray-500">{t('api.mods.manual_deps')}</p>
            )}
          </div>
        )}
      </div>

      <div className="flex gap-2 justify-end pt-2">
        <button
          type="button"
          onClick={onCancel}
          disabled={installing}
          className="btn-puffy px-4 py-2 text-sm font-bold text-gray-800 dark:text-gray-900 disabled:opacity-50 transition-all select-none"
        >
          {t('common.cancel')}
        </button>
        {isDownloadable ? (
          <button
            type="button"
            onClick={onConfirm}
            disabled={installing}
            className="btn-puffy px-5 py-2 flex items-center gap-2 font-black text-gray-800 dark:text-gray-900 shadow-btn disabled:opacity-50 transition-all select-none"
          >
            {installing ? (
              <LoadingSpinner size="sm" hideText className="py-0" />
            ) : (
              <Download size={18} />
            )}
            <span>{installing ? t('api.mods.installing') : t('mods.install')}</span>
          </button>
        ) : (
          <button
            type="button"
            disabled
            className="btn-puffy px-4 py-2 text-sm font-bold opacity-50 cursor-not-allowed select-none"
          >
            {t('api.mods.manual_dl_required')}
          </button>
        )}
      </div>
    </div>
  )
}
