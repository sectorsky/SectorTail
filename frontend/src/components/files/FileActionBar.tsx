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
          initial={{ y: 50, opacity: 0 }}
          animate={{ y: 0, opacity: 1 }}
          exit={{ y: 50, opacity: 0 }}
          className="fixed bottom-6 left-1/2 -translate-x-1/2 z-40 w-[90%] max-w-2xl"
        >
          <div className="card-puffy p-3 flex items-center justify-between gap-4 shadow-[0_10px_40px_rgba(0,0,0,0.2)] border-2 border-pastel-blue">
            
            <div className="flex items-center gap-3 pl-2">
              <button onClick={onClearSelection} className="p-1.5 rounded-full hover:bg-gray-100 dark:hover:bg-dream-bg text-gray-400 transition-colors">
                <X size={16} />
              </button>
              <span className="font-black text-sm text-gray-700 dark:text-white">
                {t('files.items_selected').replace('{count}', String(count))}
              </span>
            </div>

            <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar">
              <ActionButton icon={Copy} label={t('files.copy')} onClick={onBatchCopy} color="text-blue-500" />
              <ActionButton icon={MoveRight} label={t('files.move')} onClick={onBatchMove} color="text-purple-500" />
              <ActionButton icon={FileArchive} label={t('files.archive')} onClick={onBatchCompress} color="text-yellow-600" />
              <div className="w-px h-6 bg-gray-200 dark:bg-dream-border mx-1" />
              <ActionButton icon={Download} label={t('files.download')} onClick={onBatchDownload} color="text-green-500" />
              <ActionButton icon={Trash2} label={t('files.delete')} onClick={onBatchDelete} color="text-red-500" />
            </div>

          </div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

function ActionButton({ icon: Icon, label, onClick, color }: any) {
  return (
    <motion.button
      whileHover={{ scale: 1.05 }}
      whileTap={{ scale: 0.95 }}
      onClick={onClick}
      className={`flex items-center gap-1.5 px-3 py-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-bg transition-colors ${color}`}
      title={label}
    >
      <Icon size={16} />
      <span className="text-xs font-bold hidden sm:inline">{label}</span>
    </motion.button>
  )
}
