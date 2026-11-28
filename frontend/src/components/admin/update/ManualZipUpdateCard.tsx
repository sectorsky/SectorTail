'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Manual offline update card handling archive upload, structure inspection, and update initiation.
 * JA: オフライン環境での ZIP アーカイブ検査および手動アップデート実行を担当するカードコンポーネント。
 */
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Container,
  FileArchive,
  FolderUp,
  ShieldAlert,
  Upload,
  X,
} from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import { useManualZipInspect } from '@/hooks/useManualZipInspect'
import { appInfo } from '@/lib/appInfo'
import { formatBytes } from '@/lib/utils'
import type { SystemUpdateZipInspectResponse } from '@/types'

/**
 * EN: Props for ManualZipUpdateCard component.
 * JA: ManualZipUpdateCard コンポーネントのプロパティ定義。
 */
interface ManualZipUpdateCardProps {
  /**
   * EN: Currently active application version.
   * JA: 現在稼働中のアプリケーションバージョン。
   */
  currentVersion: string
  /**
   * EN: Whether an update or rollback task is actively executing.
   * JA: アップデートまたはロールバック処理が実行中かどうか。
   */
  isBusy: boolean
  /**
   * EN: Whether backend runs inside a container image (disables in-place ZIP upload).
   * JA: バックエンドがコンテナ上で動作中かどうか（True 時は ZIP 上書き更新を無効化）。
   */
  isContainer?: boolean
  /**
   * EN: Callback requesting confirmation before applying inspected ZIP package.
   * JA: 検査済み ZIP パッケージの適用確認を要求するコールバック。
   */
  onRequestApplyZip: (inspected: SystemUpdateZipInspectResponse) => void
}

export default function ManualZipUpdateCard({
  currentVersion,
  isBusy,
  isContainer = false,
  onRequestApplyZip,
}: ManualZipUpdateCardProps) {
  const { t } = useI18n()
  const {
    fileInputRef,
    dragging,
    inspecting,
    selectedName,
    inspected,
    errorInfo,
    onInputChange,
    onDragOver,
    onDragLeave,
    onDrop,
    openFileDialog,
    clearSelection,
  } = useManualZipInspect(isBusy)

  const displayCurrent = inspected?.current_version || currentVersion || appInfo.version

  return (
    <section className="card-puffy p-6 space-y-5">
      <div className="space-y-1">
        <div className="flex items-center gap-2">
          <FolderUp size={22} className="text-pink-400 dark:text-dream-neon-pink flex-shrink-0" />
          <h2 className="text-lg font-black text-gray-800 dark:text-white">
            {t('update.zip.title')}
          </h2>
        </div>
        <p className="text-xs font-semibold text-gray-500 dark:text-gray-400">
          {t('update.zip.desc')}
        </p>
      </div>

      {/* EN: Container mode disables ZIP uploads to preserve immutable image layers.
          JA: コンテナ稼働時はイメージ層を保護するため手動 ZIP アップロードを無効化する。 */}
      {isContainer ? (
        <div className="rounded-2xl border border-pastel-blue/60 dark:border-dream-neon-blue/40 bg-pastel-blue/15 dark:bg-dream-neon-blue/10 p-4 flex items-start gap-3 shadow-sm">
          <Container size={20} className="text-blue-600 dark:text-dream-neon-blue flex-shrink-0 mt-0.5" />
          <p className="text-xs font-semibold leading-relaxed text-gray-600 dark:text-gray-300">
            {t('update.container.manual_disabled_desc')}
          </p>
        </div>
      ) : (
        <>
          {/* ドラッグ＆ドロップ領域 */}
      <div
        onDragOver={onDragOver}
        onDragLeave={onDragLeave}
        onDrop={onDrop}
        className={`rounded-3xl border-2 border-dashed p-6 text-center transition-all ${
          dragging
            ? 'border-pastel-pink bg-pastel-pink/20 dark:border-dream-neon-pink dark:bg-dream-neon-pink/10 scale-[1.01]'
            : 'border-pastel-blue/60 dark:border-dream-border bg-pastel-blue/10 dark:bg-dream-bg/50'
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".zip,application/zip"
          onChange={onInputChange}
          disabled={inspecting || isBusy}
          className="hidden"
        />

        {inspecting ? (
          <div className="py-3">
            <LoadingSpinner size="sm" message={t('update.zip.inspecting')} />
          </div>
        ) : (
          <div className="flex flex-col items-center gap-3">
            <div className="h-12 w-12 rounded-2xl bg-white dark:bg-dream-surface shadow-sm flex items-center justify-center">
              <FileArchive size={24} className="text-blue-500 dark:text-dream-neon-blue" />
            </div>
            <div className="space-y-1">
              <p className="text-sm font-black text-gray-700 dark:text-gray-200">
                {t('update.zip.dropzone_title')}
              </p>
              <p className="text-xs font-semibold text-gray-500 dark:text-gray-400">
                {t('update.zip.dropzone_hint')}
              </p>
            </div>
            <button
              type="button"
              onClick={openFileDialog}
              disabled={inspecting || isBusy}
              className="btn-puffy inline-flex items-center gap-2 px-5 py-2.5 text-xs font-black text-gray-800 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <Upload size={14} />
              <span>{t('update.zip.select_btn')}</span>
            </button>
          </div>
        )}
      </div>

      {/* EN: Inspection error display (invalid ZIP format or corrupt archive). JA: 不正な ZIP や破損アーカイブの検査エラー表示。 */}
      {errorInfo && (
        <div className="rounded-2xl border border-red-200 dark:border-red-500/40 bg-red-50/90 dark:bg-red-950/30 p-4 flex items-start justify-between gap-3">
          <div className="flex items-start gap-3 min-w-0">
            <ShieldAlert size={20} className="text-red-500 dark:text-red-400 flex-shrink-0 mt-0.5" />
            <div className="space-y-1 min-w-0">
              <p className="text-sm font-black text-red-700 dark:text-red-300">
                {errorInfo.title}
              </p>
              {selectedName && (
                <p className="text-xs font-bold text-red-600/80 dark:text-red-300/80 truncate">
                  {selectedName}
                </p>
              )}
              {errorInfo.detail && errorInfo.detail !== selectedName && (
                <p className="text-xs font-mono text-red-600/80 dark:text-red-300/70 break-words">
                  {errorInfo.detail}
                </p>
              )}
            </div>
          </div>
          <button
            type="button"
            onClick={clearSelection}
            aria-label={t('common.close')}
            className="rounded-xl p-1.5 text-red-400 hover:bg-red-100 dark:hover:bg-red-900/40"
          >
            <X size={16} />
          </button>
        </div>
      )}

      {/* 検査合格プレビュー表示 */}
      {inspected && inspected.valid && (
        <div className="rounded-3xl border border-pastel-blue/50 dark:border-dream-border bg-white/90 dark:bg-dream-bg/70 p-5 space-y-4 shadow-sm">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-3 min-w-0">
              <CheckCircle2 size={20} className="text-emerald-500 dark:text-dream-neon-green flex-shrink-0" />
              <div className="min-w-0">
                <p className="text-sm font-black text-gray-800 dark:text-white truncate">
                  {inspected.filename}
                </p>
                <p className="text-xs font-semibold text-gray-500 dark:text-gray-400">
                  {t('update.zip.preview_size', { size: formatBytes(inspected.size_bytes) })}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={clearSelection}
              disabled={isBusy}
              aria-label={t('common.close')}
              className="rounded-xl p-1.5 text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-surface disabled:opacity-50"
            >
              <X size={16} />
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-3 rounded-2xl bg-pastel-blue/15 dark:bg-dream-surface px-4 py-3">
            <div>
              <p className="text-[11px] font-black uppercase tracking-wider text-gray-400">
                {t('update.zip.current_version')}
              </p>
              <p className="text-base font-black text-gray-700 dark:text-gray-200">
                v{displayCurrent}
              </p>
            </div>
            <ArrowRight size={18} className="text-gray-400 flex-shrink-0" />
            <div>
              <p className="text-[11px] font-black uppercase tracking-wider text-gray-400">
                {t('update.zip.target_version')}
              </p>
              <p className="text-base font-black text-blue-600 dark:text-dream-neon-blue">
                v{inspected.target_version}
              </p>
            </div>

            <div className="ml-auto">
              {inspected.is_same_version ? (
                <span className="inline-flex items-center gap-1 rounded-full border border-amber-300 dark:border-dream-neon-yellow/50 bg-pastel-yellow/80 dark:bg-dream-neon-yellow/20 px-3 py-1 text-xs font-black text-amber-800 dark:text-dream-neon-yellow">
                  <AlertTriangle size={13} />
                  {t('update.zip.badge_same_version')}
                </span>
              ) : inspected.is_downgrade ? (
                <span className="inline-flex items-center gap-1 rounded-full border border-amber-300 dark:border-dream-neon-yellow/50 bg-pastel-yellow/80 dark:bg-dream-neon-yellow/20 px-3 py-1 text-xs font-black text-amber-800 dark:text-dream-neon-yellow">
                  <AlertTriangle size={13} />
                  {t('update.zip.badge_downgrade')}
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 rounded-full bg-pastel-green/70 dark:bg-dream-neon-green/20 px-3 py-1 text-xs font-black text-emerald-800 dark:text-dream-neon-green">
                  <CheckCircle2 size={13} />
                  {t('update.zip.badge_upgrade')}
                </span>
              )}
            </div>
          </div>
        </div>
      )}

      {/* EN: Execution button enabled only when inspection passes. JA: 検査合格時のみ有効化される更新実行ボタン。 */}
      <div className="flex justify-end">
        <button
          type="button"
          onClick={() => inspected && inspected.valid && onRequestApplyZip(inspected)}
          disabled={!inspected || !inspected.valid || inspecting || isBusy}
          className="btn-puffy btn-puffy-pink inline-flex items-center gap-2 px-6 py-3 text-sm font-black text-gray-800 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <FolderUp size={16} />
          <span>{t('update.zip.apply_btn')}</span>
        </button>
      </div>
        </>
      )}
    </section>
  )
}
