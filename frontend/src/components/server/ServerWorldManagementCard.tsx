'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: World management card providing dimension resets, seed extraction, ZIP export/import, and reset backup recovery.
 * JA: ディメンション別リセット、シード値取得、ワールド ZIP 入出力、および退避アーカイブ復元を提供するカード。
 */

import { AlertCircle, Check, Copy, Download, Globe, RefreshCw, Upload } from 'lucide-react'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import WorldResetBackupsSection from '@/components/server/WorldResetBackupsSection'
import WorldResetScheduleSection from '@/components/server/WorldResetScheduleSection'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { useWorldManagement } from '@/hooks/useWorldManagement'
import { formatBytes, translateKeySafe } from '@/lib/utils'

interface Props {
  serverId: string | number
  serverStatus?: string
  isProxy: boolean
  canWrite?: boolean
}

export default function ServerWorldManagementCard({
  serverId,
  serverStatus,
  isProxy,
  canWrite = true,
}: Props) {
  const { t } = useI18n()
  const isRunning = (serverStatus || '').toLowerCase() === 'running'
  const {
    worldInfo,
    resetBackups,
    loading,
    copiedSeed,
    targetDim,
    setTargetDim,
    resetting,
    importing,
    exporting,
    restoreTarget,
    setRestoreTarget,
    restoring,
    pendingImportFile,
    fileInputRef,
    copySeed,
    handleExecuteReset,
    handleExportWorld,
    handleConfirmRestore,
    handleFileChange,
    handleCancelImport,
    handleConfirmImport,
  } = useWorldManagement(serverId, isProxy, canWrite)

  if (isProxy) return <SectionCard title={t('world_manager.title')} icon={Globe} description={t('world_manager.proxy_notice')}>{null}</SectionCard>

  const dimensionName = (dimension: { id: string; name: string }) => translateKeySafe(t, `world_manager.${dimension.id}`, dimension.name)
  const locked = !canWrite || isRunning

  return (
    <div className="space-y-6">
      <SectionCard
        title={t('world_manager.title')}
        icon={Globe}
        actions={(
          <button type="button" disabled={loading || exporting || !worldInfo?.has_worlds} onClick={() => void handleExportWorld()} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
            <Download size={17} aria-hidden="true" /> {t(exporting ? 'world_manager.exporting' : 'world_manager.export_btn')}
          </button>
        )}
      >
        {loading ? <LoadingSpinner className="py-8" /> : (
          <dl className="grid gap-3 sm:grid-cols-3">
            {[
              [t('world_manager.level_name'), worldInfo?.level_name || 'world'],
              [t('world_manager.total_size'), formatBytes((worldInfo?.total_size_mb ?? 0) * 1024 * 1024)],
              [t('world_manager.level_seed'), worldInfo?.level_seed || t('world_manager.seed_unknown')],
            ].map(([label, value], index) => (
              <div key={label} className="flex items-center gap-2 rounded-3xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
                <div className="min-w-0 flex-1">
                  <dt className="text-sm font-semibold text-gray-600 dark:text-gray-300">{label}</dt>
                  <dd className="break-all text-base font-extrabold text-gray-800 dark:text-white">{value}</dd>
                </div>
                {index === 2 && worldInfo?.level_seed && (
                  <button type="button" onClick={copySeed} aria-label={t('world_manager.copy_seed')} title={t('world_manager.copy_seed')} className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl text-gray-700 hover:bg-pastel-blue/25 dark:text-gray-100 dark:hover:bg-dream-border/60">
                    {copiedSeed ? <Check size={18} aria-hidden="true" /> : <Copy size={18} aria-hidden="true" />}
                  </button>
                )}
              </div>
            ))}
          </dl>
        )}
      </SectionCard>

      {!loading && (
        <SectionCard title={t('world_manager.dimensions')} icon={RefreshCw} description={t('world_manager.subtitle')}>
          {isRunning && (
            <p className="flex items-start gap-2.5 rounded-2xl bg-amber-50 px-4 py-3 text-sm font-semibold text-amber-800 dark:bg-amber-500/10 dark:text-amber-200">
              <AlertCircle size={18} aria-hidden="true" className="mt-0.5 shrink-0" /> {t('world_manager.reset_confirm_running')}
            </p>
          )}
          <ul className="space-y-2.5">
            {(worldInfo?.dimensions || []).map((dimension) => (
              <li key={dimension.id} className="flex flex-wrap items-center gap-3 rounded-3xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
                <div className="min-w-0 flex-1 basis-48">
                  <p className="text-base font-extrabold text-gray-800 dark:text-white">{dimensionName(dimension)}</p>
                  <p className="break-all text-sm text-gray-600 dark:text-gray-300">{formatBytes(dimension.size_mb * 1024 * 1024)}{dimension.path && <span className="block font-mono text-xs">{dimension.path}</span>}</p>
                </div>
                <button type="button" disabled={locked || !dimension.resettable || resetting} onClick={() => setTargetDim(dimension)} className="btn-plain min-h-11 px-4 text-sm disabled:opacity-50">{t('world_manager.reset_btn')}</button>
              </li>
            ))}
          </ul>
          <WorldResetScheduleSection serverId={serverId} canWrite={canWrite} />
          <WorldResetBackupsSection
            backups={resetBackups}
            canWrite={canWrite}
            isRunning={isRunning}
            restoring={restoring}
            restoreTarget={restoreTarget}
            onRequestRestore={setRestoreTarget}
            onCancelRestore={() => setRestoreTarget(null)}
            onConfirmRestore={() => void handleConfirmRestore()}
          />
        </SectionCard>
      )}

      {!loading && (
        <SectionCard title={t('world_manager.import_title')} icon={Upload} description={t('world_manager.import_desc')}>
          <input ref={fileInputRef} type="file" accept=".zip" className="hidden" aria-label={t('world_manager.import_btn')} onChange={handleFileChange} disabled={locked || importing} />
          <button type="button" disabled={locked || importing} onClick={() => fileInputRef.current?.click()} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
            <Upload size={17} aria-hidden="true" /> {t(importing ? 'world_manager.importing' : 'world_manager.import_btn')}
          </button>
        </SectionCard>
      )}

      <ConfirmActionModal
        open={Boolean(targetDim)}
        tone="danger"
        title={targetDim ? t('world_manager.reset_confirm_title', { dimension: dimensionName(targetDim) }) : ''}
        description={targetDim ? t('world_manager.reset_confirm_desc', { dimension: dimensionName(targetDim) }) : ''}
        confirmLabel={t(resetting ? 'world_manager.reset_executing' : 'world_manager.execute_reset')}
        loading={resetting}
        onCancel={() => setTargetDim(null)}
        onConfirm={handleExecuteReset}
      />
      <ConfirmActionModal
        open={Boolean(pendingImportFile)}
        tone="danger"
        title={t('world_manager.import_confirm_title')}
        description={t('world_manager.import_confirm_body', { filename: pendingImportFile?.name || '' })}
        confirmLabel={t(importing ? 'world_manager.importing' : 'world_manager.import_confirm_submit')}
        loading={importing}
        onCancel={handleCancelImport}
        onConfirm={() => void handleConfirmImport()}
      />
    </div>
  )
}
