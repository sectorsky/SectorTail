'use client'

/**
 * EN: Toolbar for file operations including file/folder creation, uploads, search, and view mode switching.
 * JA: 新規作成、アップロード、検索、表示切替を提供するファイルマネージャーツールバー。
 */

import { LayoutGrid, List, Table, FolderPlus, Upload, RefreshCw, ClipboardPaste } from 'lucide-react'
import { motion } from 'framer-motion'
import { ViewMode } from '@/hooks/useFileManager'
import { ClipboardState } from '@/hooks/useFileOperations'

interface Props {
  viewMode: ViewMode
  onViewModeChange: (mode: ViewMode) => void
  onNewFolder: () => void
  onUpload: (files: FileList) => void
  onRefresh: () => void
  loading: boolean
  clipboard: ClipboardState | null
  onPaste: () => void
  /**
   * EN: File write permission. When false, creation and upload buttons are hidden.
   * JA: ファイル書き込み権限。false の場合は作成およびアップロードボタンを非表示。
   */
  canWrite: boolean
  t: (key: string) => string
}

export default function FileToolbar({
  viewMode, onViewModeChange, onNewFolder, onUpload, onRefresh, loading, clipboard, onPaste, canWrite, t
}: Props) {
  return (
    <div className="flex items-center justify-between flex-wrap gap-3 bg-white/50 dark:bg-dream-surface/50 p-2 rounded-3xl border border-pastel-blue/20">
      
      <div className="flex items-center gap-1 bg-white dark:bg-dream-bg p-1 rounded-2xl shadow-sm border border-pastel-blue/30">
        {(['table', 'grid', 'list'] as const).map(mode => (
          <button
            key={mode}
            onClick={() => onViewModeChange(mode)}
            className={`p-2 rounded-xl transition-all ${
              viewMode === mode
                ? 'bg-pastel-blue text-blue-700 shadow-sm'
                : 'text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-surface'
            }`}
            title={t(`files.view_${mode}`)}
          >
            {mode === 'table' && <Table size={16} />}
            {mode === 'grid' && <LayoutGrid size={16} />}
            {mode === 'list' && <List size={16} />}
          </button>
        ))}
      </div>

      <div className="flex items-center gap-2 flex-wrap">
        {clipboard && canWrite && (
          <motion.button
            initial={{ scale: 0.8, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={onPaste}
            className="flex items-center gap-1.5 px-4 py-2 rounded-2xl bg-gradient-to-r from-pastel-green to-green-300 text-gray-800 font-bold shadow-btn"
          >
            <ClipboardPaste size={16} />
            {t('files.paste_ready').replace('{count}', String(clipboard.paths.length))}
          </motion.button>
        )}

        <button
          onClick={onRefresh}
          disabled={loading}
          className="p-2.5 rounded-2xl bg-white dark:bg-dream-surface border-2 border-pastel-blue/30 text-gray-500 hover:bg-pastel-blue/10 transition-colors disabled:opacity-50"
          title={t('common.refresh')}
        >
          <RefreshCw size={16} className={loading ? 'animate-spin' : ''} />
        </button>

        {/* EN: New folder creation requiring write permission. JA: 書き込み権限が必要な新規フォルダ作成ボタン。 */}
        {canWrite && (
          <button
            onClick={onNewFolder}
            className="p-2.5 rounded-2xl bg-white dark:bg-dream-surface border-2 border-pastel-blue/30 text-gray-500 hover:bg-pastel-blue/10 transition-colors"
            title={t('files.new_folder')}
          >
            <FolderPlus size={16} />
          </button>
        )}

        {/* EN: Upload buttons requiring write permission. JA: 書き込み権限が必要なアップロードボタン群。 */}
        {canWrite && (
          <>
        <label className="btn-puffy px-4 py-2.5 text-gray-700 font-bold text-sm cursor-pointer flex items-center gap-2">
          <Upload size={16} />
          <span className="hidden sm:inline">{t('files.upload')}</span>
          <input
            type="file"
            multiple
            className="hidden"
            onChange={e => e.target.files && onUpload(e.target.files)}
          />
        </label>
        
        {/* EN: Directory upload input using webkitdirectory. JA: webkitdirectory を利用したフォルダアップロード入力。 */}
        <label className="btn-puffy px-4 py-2.5 text-gray-700 font-bold text-sm cursor-pointer flex items-center gap-2 bg-gradient-to-br from-pastel-purple to-purple-300">
          <FolderPlus size={16} />
          <span className="hidden sm:inline">{t('files.upload_folder')}</span>
          <input
            type="file"
            // @ts-ignore - webkitdirectory is non-standard but widely supported
            webkitdirectory="true"
            directory=""
            multiple
            className="hidden"
            onChange={e => e.target.files && onUpload(e.target.files)}
          />
        </label>
          </>
        )}
      </div>
    </div>
  )
}
