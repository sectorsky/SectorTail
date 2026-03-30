import { motion, AnimatePresence } from 'framer-motion'
import { Trash2, Download, Copy, MoveRight, FileArchive, X } from 'lucide-react'

interface Props {
  selectedPaths: string[]
  onClearSelection: () => void
  onBatchDelete: () => void
  onBatchDownload: () => void
  onBatchCopy: () => void
  onBatchMove: () => void
  onBatchCompress: () => void
  t: (key: string) => string
}

export default function FileActionBar({
  selectedPaths, onClearSelection, onBatchDelete, onBatchDownload,
  onBatchCopy, onBatchMove, onBatchCompress, t
}: Props) {
  const count = selectedPaths.length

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
            // [Fix④] モバイル: 画面下部に固定。
            //   pb-[env(safe-area-inset-bottom)] でiOS/Android のセーフエリア（
            //   ホームバー・ナビゲーションバー等）に隠れないよう余白を確保する。
            //   bottom-0 のみだと ブラウザUI で見切れるため bottom-0 + padding で対処。
            //   PC (md以上): 上部中央固定に切り替え（サイドバーと干渉しない位置）
            'bottom-0 left-0 right-0',            // モバイル: 全幅下固定
            'md:bottom-auto md:top-[72px]',       // PC: ヘッダー直下
            'md:left-1/2 md:-translate-x-1/2',   // PC: 水平中央
            'md:w-auto md:max-w-2xl',
            'px-3',
            // セーフエリア対応 padding（モバイルのみ有効、PCでは 0）
            'pb-[max(12px,env(safe-area-inset-bottom))]',
            'md:pb-0',
          ].join(' ')}
        >
          <div className="card-puffy p-3 flex items-center justify-between gap-4 shadow-[0_10px_40px_rgba(0,0,0,0.2)] border-2 border-pastel-blue">

            <div className="flex items-center gap-3 pl-2 flex-shrink-0">
              <button
                onClick={onClearSelection}
                className="p-1.5 rounded-full hover:bg-gray-100 dark:hover:bg-dream-bg text-gray-400 transition-colors"
              >
                <X size={16} />
              </button>
              <span className="font-black text-sm text-gray-700 dark:text-white whitespace-nowrap">
                {t('files.items_selected').replace('{count}', String(count))}
              </span>
            </div>

            {/* ボタン群: スクロール可能 */}
            <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar flex-1 justify-end">
              <ActionButton icon={Copy}        label={t('files.copy')}     onClick={onBatchCopy}     color="text-blue-500"   />
              <ActionButton icon={MoveRight}   label={t('files.move')}     onClick={onBatchMove}     color="text-purple-500" />
              <ActionButton icon={FileArchive} label={t('files.archive')}  onClick={onBatchCompress} color="text-yellow-600" />
              <div className="w-px h-6 bg-gray-200 dark:bg-dream-border mx-1 flex-shrink-0" />
              <ActionButton icon={Download}    label={t('files.download')} onClick={onBatchDownload} color="text-green-500"  />
              <ActionButton icon={Trash2}      label={t('files.delete')}   onClick={onBatchDelete}   color="text-red-500"   />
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
      className={`flex items-center gap-1.5 px-3 py-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-bg transition-colors flex-shrink-0 ${color}`}
      title={label}
    >
      <Icon size={16} />
      <span className="text-xs font-bold hidden sm:inline">{label}</span>
    </motion.button>
  )
}
