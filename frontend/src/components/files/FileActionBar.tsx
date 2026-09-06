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
   * [改修①] 選択中ファイルの一括 ZIP 解凍。
   * 全ての選択パスが解凍可能アーカイブ拡張子の場合のみ、
   * このバーに「解凍」ボタンを表示する。
   */
  onBatchExtract: () => void
  /** [今回追加] 選択項目のサーバー間転送 (ファイル/ディレクトリ混在可)。 */
  onTransfer: () => void
  /** [今回追加] server.file.write / server.file.delete 権限。 */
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

  // [改修①] 選択中の全アイテムが解凍可能な場合のみ「解凍」項目を表示。
  // 1件でも非アーカイブ (フォルダ含む) が混ざっていれば非表示。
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
            // モバイル: 画面下部全幅固定。セーフエリア対応。
            'bottom-0 left-0 right-0',
            // PC (md以上): ヘッダー直下・水平中央。max-width で見切れ防止。
            'md:bottom-auto md:top-[64px]',
            'md:left-1/2 md:-translate-x-1/2',
            'md:w-auto md:max-w-max', // 広がりすぎないように max-w-max に変更
            'px-3',
            // [タスク④] セーフエリア対応 padding
            'pb-[max(12px,env(safe-area-inset-bottom))]',
            'md:pb-0', // md以上は下部padding不要
          ].join(' ')}
        >
          <div className="card-puffy shadow-[0_10px_40px_rgba(0,0,0,0.2)] border-2 border-pastel-blue">

            {/* 選択件数 + クリアボタン */}
            <div className="flex items-center gap-3 px-4 pt-3 pb-2 border-b border-pastel-blue/20 dark:border-dream-border">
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

            {/*
              [タスク③] モバイルでも常にテキストを表示（text-[10px]）。
              [タスク④] flex-wrap で狭い画面でも折り返す。
              ボタン群は2段に折り返し可能。
            */}
            <div className="flex flex-wrap items-center gap-2 px-4 pb-3 pt-2 justify-center">
              {/* [今回追加] コピー / 移動 / 圧縮は server.file.write 権限保持時のみ表示 */}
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
              {/*
                [改修①] 一括解凍ボタン: 選択中の全アイテムが zip/tar.gz/tgz/7z/rar
                のときのみ表示。フォルダや非アーカイブが混ざっている場合は表示しない。
              */}
              {canExtractAll && canWrite && (
                <ActionButton
                  icon={FileBox}
                  label={t('files.extract')}
                  onClick={onBatchExtract}
                  color="text-purple-500"
                />
              )}
              {/* [今回追加] サーバー間転送 (一括操作)。選択中の全項目を対象とする。 */}
              <ActionButton
                icon={ArrowLeftRight}
                label={t('transfer.menu_label')}
                onClick={onTransfer}
                color="text-indigo-500"
              />
              {/* 区切り線: 折り返し時は非表示 */}
              <div className="w-px h-6 bg-gray-200 dark:bg-dream-border mx-1 hidden sm:block flex-shrink-0" />
              <ActionButton
                icon={Download}
                label={t('files.download')}
                onClick={onBatchDownload}
                color="text-green-500"
              />
              {/* [今回追加] 削除は server.file.delete 権限保持時のみ表示 */}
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
      // [タスク③] モバイルでテキストを表示するため flex-col でアイコン + テキストを縦並び
      //[タスク④] flex-shrink-0 で縮まない、min-w-[52px] でタップ領域確保
      className={`flex flex-col items-center justify-center gap-0.5 px-3 py-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-bg transition-colors flex-shrink-0 min-w-[52px] ${color}`}
      title={label}
    >
      <Icon size={18} />
      {/* [タスク③] モバイル含む全幅でテキストを常時表示（text-[10px]） */}
      <span className="text-[10px] font-bold leading-tight text-center">{label}</span>
    </motion.button>
  )
}
