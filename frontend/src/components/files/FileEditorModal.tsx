'use client'

/**
 * EN: Simple modal text editor dialog for quick configuration and script editing.
 * JA: 設定ファイルやスクリプトを迅速に編集・保存するための簡易テキストエディタモーダル。
 */
import { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import { X, Save, ArrowLeft } from 'lucide-react'

/**
 * EN: Props for FileEditorModal component.
 * JA: FileEditorModal コンポーネントのプロパティ定義。
 */
interface Props {
  path: string
  initialContent: string
  onSave: (content: string) => Promise<void>
  onClose: () => void
  t: (key: string) => string
}

export default function FileEditorModal({ path, initialContent, onSave, onClose, t }: Props) {
  const [content, setContent] = useState(initialContent)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === 's') {
        e.preventDefault()
        handleSave()
      }
      if (e.key === 'Escape') {
        onClose()
      }
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [content])

  const handleSave = async () => {
    if (saving) return
    setSaving(true)
    await onSave(content)
    setSaving(false)
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: 20 }}
      className="fixed inset-0 z-50 bg-white dark:bg-dream-bg flex flex-col"
    >
      <div className="flex items-center justify-between px-4 py-3 border-b border-pastel-blue/30 dark:border-dream-border bg-white/80 dark:bg-dream-surface/80 backdrop-blur-md">
        <div className="flex items-center gap-3">
          <button onClick={onClose} className="p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface transition-colors">
            <ArrowLeft size={20} className="text-gray-500" />
          </button>
          <span className="font-mono font-bold text-gray-700 dark:text-white text-sm sm:text-base truncate max-w-[200px] sm:max-w-md">
            {path}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleSave}
            disabled={saving || content === initialContent}
            className="btn-puffy px-4 py-2 text-gray-700 font-bold text-sm flex items-center gap-2 disabled:opacity-50"
          >
            <Save size={16} />
            <span className="hidden sm:inline">{saving ? t('files.saving') : t('files.save_btn')}</span>
          </button>
          <button onClick={onClose} className="p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface transition-colors sm:hidden">
            <X size={20} className="text-gray-500" />
          </button>
        </div>
      </div>

      <div className="flex-1 p-4 sm:p-6 overflow-hidden bg-gray-50 dark:bg-dream-bg">
        <div className="w-full h-full rounded-3xl overflow-hidden shadow-puffy border-2 border-pastel-blue/30 dark:border-dream-border bg-gray-950">
          <textarea
            value={content}
            onChange={e => setContent(e.target.value)}
            className="w-full h-full p-6 font-mono text-sm sm:text-base bg-transparent text-green-300 focus:outline-none resize-none leading-relaxed"
            spellCheck={false}
          />
        </div>
      </div>
    </motion.div>
  )
}
