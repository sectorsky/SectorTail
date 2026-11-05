'use client'

/**
 * EN: Action toolbar for the editor providing save, undo/redo, wrap, format, and search commands.
 * JA: 保存、元に戻す/やり直す、折り返し、フォーマット、検索操作を提供するエディタツールバー。
 */
import { motion } from 'framer-motion'
import { Save, Undo2, Redo2, WrapText, AlignLeft, Code2, Search, ArrowRightToLine, Lock, Unlock } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  isDirty: boolean
  isSaving: boolean
  isAutoSave: boolean
  isWrap: boolean
  isReadOnly: boolean
  onSave: () => void
  onUndo: () => void
  onRedo: () => void
  onToggleWrap: () => void
  onToggleAutoSave: () => void
  onFormat: () => void
  onSearch: () => void
  onGotoLine: () => void
  onToggleReadOnly: () => void
}

export default function EditorToolbar({
  isDirty, isSaving, isAutoSave, isWrap, isReadOnly,
  onSave, onUndo, onRedo, onToggleWrap, onToggleAutoSave,
  onFormat, onSearch, onGotoLine, onToggleReadOnly
}: Props) {
  const { t } = useI18n()

  return (
    <div className="flex items-center justify-between px-4 py-2 bg-white/80 dark:bg-dream-surface/80 backdrop-blur-md border-b border-pastel-blue/20 dark:border-dream-border flex-wrap gap-3">
      <div className="flex items-center gap-2 flex-wrap flex-shrink-0">
        <motion.button
          whileHover={{ scale: 1.05 }}
          whileTap={{ scale: 0.95 }}
          onClick={onSave}
          disabled={isSaving || (!isDirty && !isAutoSave) || isReadOnly}
          className={`flex items-center gap-1.5 px-4 py-1.5 rounded-xl font-bold text-sm transition-all shadow-btn ${
            isSaving ? 'bg-yellow-100 text-yellow-600' :
            isDirty ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-gray-800' :
            'bg-gray-100 text-gray-400 dark:bg-dream-bg dark:text-gray-500'
          }`}
        >
          <Save size={16} />
          {isSaving ? t('editor.saving') : t('editor.save')}
        </motion.button>

        <div className="w-px h-5 bg-gray-200 dark:bg-dream-border mx-1 hidden sm:block" />

        <button onClick={onUndo} disabled={isReadOnly} className="p-1.5 rounded-lg text-gray-500 hover:bg-pastel-blue/20 dark:hover:bg-dream-bg disabled:opacity-30 transition-colors" title={t('editor.undo')}>
          <Undo2 size={16} />
        </button>
        <button onClick={onRedo} disabled={isReadOnly} className="p-1.5 rounded-lg text-gray-500 hover:bg-pastel-blue/20 dark:hover:bg-dream-bg disabled:opacity-30 transition-colors" title={t('editor.redo')}>
          <Redo2 size={16} />
        </button>

        <div className="w-px h-5 bg-gray-200 dark:bg-dream-border mx-1 hidden sm:block" />

        <button onClick={onToggleWrap} className={`p-1.5 rounded-lg transition-colors ${isWrap ? 'bg-pastel-blue/30 text-blue-600 dark:text-blue-400' : 'text-gray-500 hover:bg-pastel-blue/20 dark:hover:bg-dream-bg'}`} title={isWrap ? t('editor.no_wrap') : t('editor.wrap')}>
          {isWrap ? <AlignLeft size={16} /> : <WrapText size={16} />}
        </button>
        
        <button onClick={onFormat} disabled={isReadOnly} className="p-1.5 rounded-lg text-gray-500 hover:bg-pastel-blue/20 dark:hover:bg-dream-bg disabled:opacity-30 transition-colors" title={t('editor.format')}>
          <Code2 size={16} />
        </button>

        <div className="w-px h-5 bg-gray-200 dark:bg-dream-border mx-1 hidden sm:block" />

        <button onClick={onSearch} className="p-1.5 rounded-lg text-gray-500 hover:bg-pastel-blue/20 dark:hover:bg-dream-bg transition-colors" title={t('editor.search')}>
          <Search size={16} />
        </button>
        <button onClick={onGotoLine} className="p-1.5 rounded-lg text-gray-500 hover:bg-pastel-blue/20 dark:hover:bg-dream-bg transition-colors" title={t('editor.goto_line')}>
          <ArrowRightToLine size={16} />
        </button>
      </div>

      <div className="flex items-center gap-3 flex-wrap flex-shrink-0 ml-auto">
        <button
          onClick={onToggleReadOnly}
          className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold transition-colors ${
            isReadOnly ? 'bg-red-100 text-red-600 dark:bg-red-900/30 dark:text-red-400' : 'bg-green-100 text-green-600 dark:bg-green-900/30 dark:text-green-400'
          }`}
        >
          {isReadOnly ? <Lock size={14} /> : <Unlock size={14} />}
          {isReadOnly ? t('editor.read_only') : t('editor.editable')}
        </button>

        <label className="flex items-center gap-2 cursor-pointer">
          <span className="text-xs font-bold text-gray-500 dark:text-gray-400">{t('editor.auto_save')}</span>
          <div className={`relative w-8 h-4 rounded-full transition-colors ${isAutoSave ? 'bg-pastel-blue' : 'bg-gray-300 dark:bg-gray-600'}`}>
            <motion.div
              className="absolute top-0.5 left-0.5 w-3 h-3 bg-white rounded-full shadow-sm"
              animate={{ x: isAutoSave ? 16 : 0 }}
              transition={{ type: 'spring', stiffness: 500, damping: 30 }}
            />
            <input type="checkbox" checked={isAutoSave} onChange={onToggleAutoSave} className="hidden" />
          </div>
        </label>
      </div>
    </div>
  )
}
