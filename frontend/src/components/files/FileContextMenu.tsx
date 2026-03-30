import { useEffect, useRef } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { FileItem } from '@/types'
import {
  FolderOpen, Edit2, Copy, MoveRight, ClipboardPaste,
  Download, Trash2, FileArchive, FileBox, Type
} from 'lucide-react'

export interface ContextMenuState {
  x: number
  y: number
  item: FileItem | null
}

interface Props {
  state: ContextMenuState | null
  onClose: () => void
  onAction: (action: string, item: FileItem) => void
  canPaste: boolean
  t: (key: string) => string
}

export default function FileContextMenu({ state, onClose, onAction, canPaste, t }: Props) {
  const menuRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        onClose()
      }
    }
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    if (state) {
      document.addEventListener('mousedown', handleClickOutside)
      document.addEventListener('keydown', handleEsc)
    }
    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
      document.removeEventListener('keydown', handleEsc)
    }
  },[state, onClose])

  if (!state || !state.item) return null

  const { x, y, item } = state
  const isArchive = /\.(zip|tar\.gz|tgz|7z|rar)$/i.test(item.name)

  // 画面端での見切れ防止
  const style: React.CSSProperties = {
    top: Math.min(y, window.innerHeight - 300),
    left: Math.min(x, window.innerWidth - 220),
  }

  const handle = (action: string) => {
    onAction(action, item)
    onClose()
  }

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="fixed inset-0 z-50 bg-black/10 backdrop-blur-[1px]"
        onContextMenu={e => e.preventDefault()}
      >
        <motion.div
          ref={menuRef}
          initial={{ scale: 0.9, opacity: 0, y: -10 }}
          animate={{ scale: 1, opacity: 1, y: 0 }}
          exit={{ scale: 0.9, opacity: 0 }}
          transition={{ type: 'spring', damping: 25, stiffness: 400 }}
          style={style}
          className="absolute w-56 bg-white/90 dark:bg-dream-surface/90 backdrop-blur-md rounded-2xl shadow-puffy border border-pastel-blue/30 dark:border-dream-border p-2 flex flex-col gap-1"
        >
          <div className="px-3 py-2 border-b border-gray-100 dark:border-dream-border mb-1">
            <p className="text-xs font-black text-gray-500 truncate">{item.name}</p>
          </div>

          <MenuItem icon={item.is_dir ? FolderOpen : Edit2} label={t('files.open')} onClick={() => handle('open')} color="text-blue-500" />
          <MenuItem icon={Type} label={t('files.rename')} onClick={() => handle('rename')} />
          <div className="h-px bg-gray-100 dark:bg-dream-border my-1" />
          
          <MenuItem icon={Copy} label={t('files.copy')} onClick={() => handle('copy')} />
          <MenuItem icon={MoveRight} label={t('files.move')} onClick={() => handle('move')} />
          {canPaste && item.is_dir && (
            <MenuItem icon={ClipboardPaste} label={t('files.paste')} onClick={() => handle('paste')} color="text-green-500" />
          )}
          
          <div className="h-px bg-gray-100 dark:bg-dream-border my-1" />
          
          <MenuItem icon={FileArchive} label={t('files.archive')} onClick={() => handle('compress')} />
          {isArchive && (
            <MenuItem icon={FileBox} label={t('files.extract')} onClick={() => handle('extract')} color="text-purple-500" />
          )}
          
          {!item.is_dir && (
            <MenuItem icon={Download} label={t('files.download')} onClick={() => handle('download')} />
          )}
          
          <div className="h-px bg-gray-100 dark:bg-dream-border my-1" />
          <MenuItem icon={Trash2} label={t('files.delete')} onClick={() => handle('delete')} color="text-red-500" />
        </motion.div>
      </motion.div>
    </AnimatePresence>
  )
}

function MenuItem({ icon: Icon, label, onClick, color = 'text-gray-600 dark:text-gray-300' }: any) {
  return (
    <button
      onClick={onClick}
      className={`flex items-center gap-3 px-3 py-2 rounded-xl hover:bg-pastel-blue/20 dark:hover:bg-dream-bg transition-colors text-sm font-bold w-full text-left ${color}`}
    >
      <Icon size={16} />
      {label}
    </button>
  )
}
