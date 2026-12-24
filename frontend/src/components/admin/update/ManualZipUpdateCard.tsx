'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Updates from a release ZIP on this computer. The file is inspected first, and the update can start only when it
 *     is a genuine SectorTail release.
 * JA: 手元のリリース ZIP から更新する。先にファイルを検査し、SectorTail の正しいリリースだった場合だけ更新を始められる。
 */
import { AlertTriangle, ArrowRight, CheckCircle2, FileArchive, X } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import { useManualZipInspect } from '@/hooks/useManualZipInspect'
import { cn, formatBytes } from '@/lib/utils'
import type { SystemUpdateZipInspectResponse } from '@/types'

interface ManualZipUpdateCardProps {
  currentVersion: string
  isBusy: boolean
  /** EN: Files inside a container image are not replaced in place. JA: コンテナではイメージ内のファイルを直接置き換えない。 */
  isContainer: boolean
  onRequestApplyZip: (inspected: SystemUpdateZipInspectResponse) => void
}

const CLOSE = 'inline-flex min-h-11 min-w-11 shrink-0 items-center justify-center rounded-2xl hover:bg-pastel-blue/20 disabled:opacity-50 dark:hover:bg-dream-border/50'

export default function ManualZipUpdateCard({ currentVersion, isBusy, isContainer, onRequestApplyZip }: ManualZipUpdateCardProps) {
  const { t } = useI18n()
  const { inspected, errorInfo, selectedName, fileInputRef, dragging, inspecting, onInputChange, onDragOver, onDragLeave, onDrop, openFileDialog, clearSelection } = useManualZipInspect(isBusy)
  const ready = Boolean(inspected?.valid)
  const kind = inspected?.is_same_version ? 'same_version' : inspected?.is_downgrade ? 'downgrade' : 'upgrade'

  return (
    <section className="space-y-4">
      <div>
        <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('update.zip.title')}</h3>
        <p className="mt-1 text-sm text-gray-600 dark:text-gray-300">{t(isContainer ? 'update.container.manual_disabled_desc' : 'update.zip.desc')}</p>
      </div>

      {!isContainer && (
        <div
          onDragOver={onDragOver}
          onDragLeave={onDragLeave}
          onDrop={onDrop}
          className={cn(
            'rounded-3xl border-2 border-dashed p-5 text-center transition-colors',
            dragging ? 'border-blue-400 bg-pastel-blue/30 dark:border-dream-neon-blue dark:bg-dream-neon-blue/10' : 'border-pastel-blue/70 bg-white dark:border-dream-border dark:bg-dream-surface/60',
          )}
        >
          <input ref={fileInputRef} type="file" accept=".zip,application/zip" onChange={onInputChange} disabled={inspecting || isBusy} className="hidden" />
          {inspecting ? (
            <LoadingSpinner size="sm" message={t('update.inspecting')} className="py-3" />
          ) : (
            <div className="flex flex-col items-center gap-2.5">
              <button type="button" onClick={openFileDialog} disabled={isBusy} className="btn-plain inline-flex min-h-11 items-center gap-2 px-5 text-sm disabled:opacity-50">
                <FileArchive size={17} aria-hidden="true" /> {t('update.zip.select_btn')}
              </button>
              <p className="text-sm text-gray-600 dark:text-gray-300">{t('update.zip.dropzone_hint')}</p>
            </div>
          )}
        </div>
      )}

      {errorInfo && (
        <div role="alert" className="flex items-start gap-3 rounded-2xl bg-red-50 py-2 pl-4 pr-1 text-red-700 dark:bg-red-950/40 dark:text-red-200">
          <AlertTriangle size={19} aria-hidden="true" className="mt-3 shrink-0" />
          <div className="min-w-0 flex-1 py-2.5 text-sm">
            <p className="font-bold">{errorInfo.title}</p>
            {selectedName && <p className="break-all">{selectedName}</p>}
            {errorInfo.detail && errorInfo.detail !== selectedName && <p className="break-words font-mono text-xs">{errorInfo.detail}</p>}
          </div>
          <button type="button" onClick={clearSelection} aria-label={t('common.close')} className={CLOSE}><X size={18} aria-hidden="true" /></button>
        </div>
      )}

      {inspected && ready && (
        <div className="space-y-3 rounded-2xl bg-white p-4 dark:bg-dream-surface/60">
          <div className="flex items-start gap-3">
            <CheckCircle2 size={20} aria-hidden="true" className="mt-0.5 shrink-0 text-emerald-600 dark:text-dream-neon-green" />
            <div className="min-w-0 flex-1">
              <p className="break-all text-sm font-bold text-gray-800 dark:text-white">{inspected.filename}</p>
              <p className="text-sm text-gray-600 dark:text-gray-300">{formatBytes(inspected.size_bytes)}</p>
            </div>
            <button type="button" onClick={clearSelection} disabled={isBusy} aria-label={t('common.close')} className={cn(CLOSE, '-my-1.5')}><X size={18} aria-hidden="true" /></button>
          </div>
          <p className="flex flex-wrap items-center gap-2 text-lg font-black text-gray-800 dark:text-white">
            v{inspected.current_version || currentVersion} <ArrowRight size={18} aria-hidden="true" /> v{inspected.target_version}
          </p>
          <p className={cn('flex items-start gap-2 text-sm font-bold', kind === 'upgrade' ? 'text-emerald-700 dark:text-dream-neon-green' : 'text-amber-800 dark:text-amber-200')}>
            {kind !== 'upgrade' && <AlertTriangle size={17} aria-hidden="true" className="mt-0.5 shrink-0" />}
            {t(`update.zip.badge_${kind}`)}
          </p>
          <button type="button" onClick={() => onRequestApplyZip(inspected)} disabled={isBusy} className="btn-puffy min-h-11 px-5 text-sm disabled:opacity-50">{t('update.zip.apply_btn')}</button>
        </div>
      )}
    </section>
  )
}
