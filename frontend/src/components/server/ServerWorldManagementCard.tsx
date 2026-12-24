'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: World management card providing dimension resets, seed extraction, ZIP export/import, and reset backup recovery.
 * JA: ディメンション別リセット、シード値取得、ワールド ZIP 入出力、および退避アーカイブ復元を提供するカード。
 */

import React from 'react'
import { Globe, Copy, Check, RefreshCw, Upload, Download, HardDrive, AlertCircle } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import LoadingSpinner from '@/components/LoadingSpinner'
import DimensionResetConfirmModal from '@/components/server/DimensionResetConfirmModal'
import WorldImportConfirmModal from '@/components/server/WorldImportConfirmModal'
import WorldResetBackupsSection from '@/components/server/WorldResetBackupsSection'
import WorldResetScheduleSection from '@/components/server/WorldResetScheduleSection'
import { useWorldManagement } from '@/hooks/useWorldManagement'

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

  if (isProxy) {
    return (
      <div className="card-puffy space-y-4 p-6">
        <h2 className="flex items-center gap-2 text-xl font-black text-gray-800 dark:text-white">
          <Globe size={20} className="text-pastel-blue" />
          {t('world_manager.title')}
        </h2>
        <p className="text-xs text-gray-500 dark:text-gray-400">{t('world_manager.proxy_notice')}</p>
      </div>
    )
  }

  return (
    <div className="card-puffy space-y-6 p-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
        <div>
          <h2 className="flex items-center gap-2 text-xl font-black text-gray-800 dark:text-white">
            <Globe size={20} className="text-pastel-blue" />
            {t('world_manager.title')}
          </h2>
          <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">{t('world_manager.subtitle')}</p>
        </div>

        <div className="flex shrink-0 flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={loading || exporting || !worldInfo?.has_worlds}
            onClick={() => void handleExportWorld()}
            className="btn-puffy inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold text-gray-700 disabled:opacity-40 dark:text-white"
          >
            <Download size={14} />
            <span>{exporting ? t('world_manager.exporting') : t('world_manager.export_btn')}</span>
          </button>
          <span className="rounded-full border border-pastel-blue/30 bg-pastel-blue/15 px-3 py-1 text-xs font-bold text-gray-700 dark:border-dream-border dark:bg-dream-bg dark:text-gray-300">
            {t('server_settings.immediate_action_no_save_badge')}
          </span>
          {isRunning && (
            <div className="flex items-center gap-1.5 rounded-xl border border-amber-500/30 bg-amber-500/10 px-3 py-1.5 text-xs font-semibold text-amber-600 dark:text-amber-400">
              <AlertCircle size={14} />
              <span>{t('world_manager.reset_confirm_running')}</span>
            </div>
          )}
        </div>
      </div>

      {loading ? (
        <LoadingSpinner className="py-8" />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="rounded-2xl border border-pastel-blue/20 bg-pastel-blue/5 p-4 dark:border-dream-border/50 dark:bg-dream-surface/30">
              <span className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-400">
                {t('world_manager.level_name')}
              </span>
              <span className="text-sm font-black text-gray-800 dark:text-white">
                {worldInfo?.level_name || 'world'}
              </span>
            </div>

            <div className="rounded-2xl border border-pastel-blue/20 bg-pastel-blue/5 p-4 dark:border-dream-border/50 dark:bg-dream-surface/30">
              <span className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-400">
                {t('world_manager.total_size')}
              </span>
              <span className="flex items-center gap-1.5 text-sm font-black text-gray-800 dark:text-white">
                <HardDrive size={16} className="text-pastel-blue" />
                {worldInfo ? `${worldInfo.total_size_mb} MB` : '0 MB'}
              </span>
            </div>

            <div className="rounded-2xl border border-pastel-blue/20 bg-pastel-blue/5 p-4 dark:border-dream-border/50 dark:bg-dream-surface/30">
              <span className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-400">
                {t('world_manager.level_seed')}
              </span>
              <div className="flex items-center justify-between gap-2">
                <span className="truncate font-mono text-xs font-bold text-gray-800 dark:text-white">
                  {worldInfo?.level_seed ? worldInfo.level_seed : t('world_manager.seed_unknown')}
                </span>
                {worldInfo?.level_seed && (
                  <button
                    type="button"
                    onClick={copySeed}
                    className="rounded-lg p-1 text-pastel-blue transition hover:bg-pastel-blue/10"
                    title="Copy Seed"
                  >
                    {copiedSeed ? <Check size={14} /> : <Copy size={14} />}
                  </button>
                )}
              </div>
            </div>
          </div>

          <div className="space-y-3">
            <h3 className="text-xs font-black uppercase tracking-wider text-gray-500 dark:text-gray-400">
              {t('world_manager.dimensions')}
            </h3>
            <div className="divide-y divide-pastel-blue/10 overflow-hidden rounded-2xl border border-pastel-blue/20 bg-white dark:divide-dream-border/30 dark:border-dream-border/50 dark:bg-dream-surface/20">
              {(worldInfo?.dimensions || []).map((dim) => {
                const dimLabel = t(`world_manager.${dim.id}`) || dim.name
                return (
                  <div
                    key={dim.id}
                    className="flex flex-col justify-between gap-3 p-3.5 transition hover:bg-pastel-blue/5 sm:flex-row sm:items-center"
                  >
                    <div className="min-w-0 flex-1 space-y-0.5">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-bold text-gray-800 dark:text-white">{dimLabel}</span>
                        <span className="font-mono text-[11px] text-gray-400">({dim.size_mb} MB)</span>
                      </div>
                      <p title={dim.path} className="truncate font-mono text-[11px] text-gray-400 dark:text-gray-500">
                        {dim.path}
                      </p>
                    </div>
                    <button
                      type="button"
                      disabled={!canWrite || isRunning || !dim.resettable || resetting}
                      onClick={() => setTargetDim(dim)}
                      className="btn-puffy flex shrink-0 items-center gap-1.5 self-start bg-pastel-pink px-3 py-1.5 text-xs font-bold text-white hover:brightness-105 disabled:opacity-40 sm:self-auto"
                    >
                      <RefreshCw size={13} />
                      {t('world_manager.reset_btn')}
                    </button>
                  </div>
                )
              })}
            </div>
          </div>

          <WorldResetScheduleSection serverId={serverId} canWrite={canWrite} />

          <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-2">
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

            <div className="space-y-3 rounded-2xl border border-pastel-blue/20 bg-pastel-blue/5 p-4 dark:border-dream-border/50 dark:bg-dream-surface/30">
              <div className="flex items-center gap-2 text-pastel-blue">
                <Upload size={18} />
                <h3 className="text-sm font-bold text-gray-800 dark:text-white">{t('world_manager.import_title')}</h3>
              </div>
              <p className="text-xs leading-relaxed text-gray-500 dark:text-gray-400">{t('world_manager.import_desc')}</p>
              <input ref={fileInputRef} type="file" accept=".zip" className="hidden" onChange={handleFileChange} disabled={!canWrite || isRunning || importing} />
              <button
                type="button"
                disabled={!canWrite || isRunning || importing}
                onClick={() => fileInputRef.current?.click()}
                className="btn-puffy flex items-center gap-1.5 px-4 py-2 text-xs font-bold text-gray-700 disabled:opacity-40 dark:text-white"
              >
                <Upload size={14} />
                {importing ? t('world_manager.importing') : t('world_manager.import_btn')}
              </button>
            </div>
          </div>
        </>
      )}

      <DimensionResetConfirmModal
        isOpen={Boolean(targetDim)}
        dimensionName={targetDim ? (t(`world_manager.${targetDim.id}`) || targetDim.name) : ''}
        onClose={() => setTargetDim(null)}
        onConfirm={handleExecuteReset}
        loading={resetting}
      />
      <WorldImportConfirmModal
        isOpen={Boolean(pendingImportFile)}
        filename={pendingImportFile?.name || ''}
        onClose={handleCancelImport}
        onConfirm={() => void handleConfirmImport()}
        loading={importing}
      />
    </div>
  )
}
