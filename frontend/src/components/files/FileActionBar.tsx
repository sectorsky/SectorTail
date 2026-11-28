'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Batch action bar for file manager handling bulk delete, move, copy, archive, and transfer.
 * JA: ファイル管理画面で複数項目の削除、移動、コピー、圧縮、解凍、および転送を一括処理するアクションバー。
 */

import { motion, AnimatePresence } from 'framer-motion'
import { Trash2, Download, Copy, MoveRight, FileArchive, FileBox, X, ArrowLeftRight } from 'lucide-react'
import { areAllExtractable } from '@/lib/archiveUtils'

interface Props {
  selectedPaths: string[]
  onClearSelection: () => void
  onBatchDelete: () => void
  onBatchDownload: () => void
  onBatchCopy: () => void
  onBatchMove: () => void
  onBatchCompress: () => void
  /**
   * EN: Batch extraction callback for selected archives.
   * JA: 選択中アーカイブの一括解凍コールバック。
   */
  onBatchExtract: () => void
  /**
   * EN: Callback for initiating cross-server transfer.
   * JA: サーバー間転送モーダルを起動するコールバック。
   */
  onTransfer: () => void
  /**
   * EN: File write and delete permission flags.
   * JA: ファイル書き込みおよび削除権限フラグ。
   */
  canWrite: boolean
  canDelete: boolean
  t: (key: string) => string
}

export default function FileActionBar({
  selectedPaths, onClearSelection, onBatchDelete, onBatchDownload,
  onBatchCopy, onBatchMove, onBatchCompress, onBatchExtract, onTransfer,
  canWrite, canDelete, t
}: Props) {
  const count = selectedPaths.length

  // EN: Show batch extract only when every selected path is a supported archive format (exclude folders and regular files).
  // JA: 選択中の全アイテムが展開可能なアーカイブ形式のときのみ一括展開ボタンを表示する（フォルダ・通常ファイル混在時は非表示）。
  const canExtractAll = areAllExtractable(selectedPaths)

  return (
    <AnimatePresence>
      {count > 0 && (
        <motion.div
          initial={{ y: 80, opacity: 0 }}
          animate={{ y: 0, opacity: 1 }}
          exit={{ y: 80, opacity: 0 }}
          transition={{ type: 'spring', damping: 25, stiffness: 300 }}
          className={[
            'fixed z-40',
            // EN: Pin full-width bottom bar with safe-area bottom inset on mobile screens.
            // JA: モバイルではセーフエリアを考慮して画面下部全幅に固定配置する。
            'bottom-0 left-0 right-0 px-3 pb-[max(12px,env(safe-area-inset-bottom))]',
            // EN: Dock compactly at bottom center on desktop, offsetting for the fixed lg sidebar width.
            // JA: デスクトップでは固定サイドバー幅を考慮しつつ画面下部中央にコンパクトなピル状でドッキング表示する。
            'md:bottom-6 md:left-1/2 md:right-auto md:w-auto md:max-w-[calc(100vw-2rem)] md:-translate-x-1/2 md:px-0 md:pb-0 lg:left-[calc(50%+8rem)] lg:max-w-[calc(100vw-18rem)]',
          ].join(' ')}
        >
          <div className="card-puffy border-2 border-pastel-blue shadow-[0_10px_40px_rgba(0,0,0,0.2)] md:flex md:items-center md:gap-2 md:px-3 md:py-1.5">

            {/* EN: Selection count and clear button. JA: 選択件数および選択解除ボタン。 */}
            <div className="flex items-center gap-3 border-b border-pastel-blue/20 px-4 pb-2 pt-3 dark:border-dream-border md:border-b-0 md:border-r md:px-2 md:py-1 md:pr-3">
              <button
                onClick={onClearSelection}
                className="p-1.5 rounded-full hover:bg-gray-100 dark:hover:bg-dream-bg text-gray-400 transition-colors flex-shrink-0"
              >
                <X size={16} />
              </button>
              <span className="font-black text-sm text-gray-700 dark:text-white whitespace-nowrap">
                {t('files.items_selected').replace('{count}', String(count))}
              </span>
            </div>

            {/* EN: Responsive batch action buttons wrapping on mobile and staying single-row pill on desktop.
                JA: モバイルでは折り返し配置し、デスクトップでは 1 行ピル内に整列する一括操作ボタン群。 */}
            <div className="flex flex-wrap items-center justify-center gap-1.5 px-4 pb-3 pt-2 md:flex-nowrap md:gap-1 md:p-0">
              {/* EN: Copy/move/archive operations requiring write permission. JA: 書き込み権限が必要なコピー/移動/圧縮操作。 */}
              {canWrite && (
                <>
                  <ActionButton
                    icon={Copy}
                    label={t('files.copy')}
                    onClick={onBatchCopy}
                    color="text-blue-500"
                  />
                  <ActionButton
                    icon={MoveRight}
                    label={t('files.move')}
                    onClick={onBatchMove}
                    color="text-purple-500"
                  />
                  <ActionButton
                    icon={FileArchive}
                    label={t('files.archive')}
                    onClick={onBatchCompress}
                    color="text-yellow-600"
                  />
                </>
              )}
              {/* EN: Bulk extract trigger enabled when all selected paths are archives.
                  JA: 選択中の全アイテムが zip/tar.gz/tgz/7z/rar のときに表示する一括解凍ボタン。 */}
              {canExtractAll && canWrite && (
                <ActionButton
                  icon={FileBox}
                  label={t('files.extract')}
                  onClick={onBatchExtract}
                  color="text-purple-500"
                />
              )}
              {/* EN: Cross-server batch transfer button. JA: サーバー間一括転送ボタン。 */}
              <ActionButton
                icon={ArrowLeftRight}
                label={t('transfer.menu_label')}
                onClick={onTransfer}
                color="text-indigo-500"
              />
              {/* EN: Divider hidden when wrapped. JA: 折り返し時に非表示となる区切り線。 */}
              <div className="w-px h-6 bg-gray-200 dark:bg-dream-border mx-1 hidden sm:block flex-shrink-0" />
              <ActionButton
                icon={Download}
                label={t('files.download')}
                onClick={onBatchDownload}
                color="text-green-500"
              />
              {/* EN: Batch deletion button requiring delete permission. JA: 削除権限が必要な一括削除ボタン。 */}
              {canDelete && (
                <ActionButton
                  icon={Trash2}
                  label={t('files.delete')}
                  onClick={onBatchDelete}
                  color="text-red-500"
                />
              )}
            </div>

          </div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

function ActionButton({ icon: Icon, label, onClick, color }: {
  icon: React.ComponentType<{ size?: number }>
  label: string
  onClick: () => void
  color: string
}) {
  return (
    <motion.button
      whileHover={{ scale: 1.05 }}
      whileTap={{ scale: 0.95 }}
      onClick={onClick}
      className={`flex min-w-[52px] flex-shrink-0 flex-col items-center justify-center gap-0.5 rounded-xl px-3 py-2 transition-colors hover:bg-gray-100 dark:hover:bg-dream-bg md:min-w-0 md:flex-row md:gap-1.5 md:px-2.5 md:py-1.5 ${color}`}
      title={label}
    >
      <Icon size={18} />
      {/* EN: Responsive label text rendered stacked on mobile and inline on desktop.
          JA: モバイルでは縦並び・デスクトップでは横並び表示するレスポンシブラベル。 */}
      <span className="text-center text-[10px] font-bold leading-tight md:whitespace-nowrap md:text-xs">{label}</span>
    </motion.button>
  )
}
