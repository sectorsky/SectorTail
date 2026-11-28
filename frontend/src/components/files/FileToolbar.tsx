'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Toolbar for file operations including file/folder creation, uploads, search, and view mode switching.
 * JA: 新規作成、アップロード、検索、表示切替を提供するファイルマネージャーツールバー。
 */

import { motion } from 'framer-motion'
import { ClipboardPaste, FilePlus, FolderPlus, LayoutGrid, List, RefreshCw, Search, Table, Upload, X } from 'lucide-react'

import type { ViewMode } from '@/hooks/useFileManager'
import type { ClipboardState, UploadProgressState } from '@/hooks/useFileOperations'

interface Props {
  viewMode: ViewMode
  onViewModeChange: (mode: ViewMode) => void
  onNewFile: () => void
  onNewFolder: () => void
  onUpload: (files: FileList) => void
  onRefresh: () => void
  loading: boolean
  clipboard: ClipboardState | null
  onPaste: () => void
  searchQuery: string
  onSearchQueryChange: (q: string) => void
  onSearchSubmit: (q: string) => void
  uploadProgress: UploadProgressState | null
  canWrite: boolean
  t: (key: string, params?: Record<string, string | number>) => string
}

export default function FileToolbar({
  viewMode, onViewModeChange, onNewFile, onNewFolder, onUpload, onRefresh, loading,
  clipboard, onPaste, searchQuery, onSearchQueryChange, onSearchSubmit, uploadProgress, canWrite, t,
}: Props) {
  return (
    <div className="space-y-2 rounded-3xl border border-pastel-blue/20 bg-white/50 p-2 dark:border-dream-border dark:bg-dream-surface/50">
      <div className="flex flex-wrap items-center justify-between gap-2.5">
        <div className="flex items-center gap-2 flex-wrap">
          <div className="flex items-center gap-1 rounded-2xl border border-pastel-blue/30 bg-white p-1 shadow-sm dark:border-dream-border dark:bg-dream-bg">
            {(['table', 'grid', 'list'] as const).map((mode) => (
              <button
                key={mode}
                type="button"
                onClick={() => onViewModeChange(mode)}
                className={`rounded-xl p-2 transition-all ${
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

          <form
            onSubmit={(e) => {
              e.preventDefault()
              onSearchSubmit(searchQuery)
            }}
            className="relative flex items-center"
          >
            <Search size={14} className="pointer-events-none absolute left-3 text-gray-400" />
            <input
              value={searchQuery}
              onChange={(e) => onSearchQueryChange(e.target.value)}
              placeholder={t('files.search_placeholder')}
              className="w-44 rounded-2xl border border-pastel-blue/40 bg-white py-1.5 pl-8 pr-7 text-xs font-semibold text-gray-700 focus:outline-none dark:border-dream-border dark:bg-dream-bg dark:text-white sm:w-56 lg:w-64"
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => {
                  onSearchQueryChange('')
                  onSearchSubmit('')
                }}
                aria-label={t('common.clear')}
                className="absolute right-2 text-gray-400 hover:text-gray-600"
              >
                <X size={12} />
              </button>
            )}
          </form>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {clipboard && canWrite && (
            <motion.button
              initial={{ scale: 0.8, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onClick={onPaste}
              className="flex items-center gap-1.5 rounded-2xl bg-gradient-to-r from-pastel-green to-green-300 px-4 py-2 font-bold text-gray-800 shadow-btn"
            >
              <ClipboardPaste size={16} />
              {t('files.paste_ready').replace('{count}', String(clipboard.paths.length))}
            </motion.button>
          )}

          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            className="rounded-2xl border-2 border-pastel-blue/30 bg-white p-2.5 text-gray-500 transition-colors hover:bg-pastel-blue/10 disabled:opacity-50 dark:border-dream-border dark:bg-dream-surface"
            title={t('common.refresh')}
          >
            <RefreshCw size={16} className={loading ? 'animate-spin' : ''} />
          </button>

          {canWrite && (
            <>
              <button
                type="button"
                onClick={onNewFile}
                className="rounded-2xl border-2 border-pastel-blue/30 bg-white p-2.5 text-gray-500 transition-colors hover:bg-pastel-blue/10 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300"
                title={t('files.new_file')}
              >
                <FilePlus size={16} />
              </button>
              <button
                type="button"
                onClick={onNewFolder}
                className="rounded-2xl border-2 border-pastel-blue/30 bg-white p-2.5 text-gray-500 transition-colors hover:bg-pastel-blue/10 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300"
                title={t('files.new_folder')}
              >
                <FolderPlus size={16} />
              </button>
              <label className="btn-puffy flex cursor-pointer items-center gap-2 px-4 py-2 text-sm font-bold text-gray-700">
                <Upload size={16} />
                <span className="hidden sm:inline">{t('files.upload')}</span>
                <input type="file" multiple className="hidden" onChange={(e) => e.target.files && onUpload(e.target.files)} />
              </label>
              <label className="btn-puffy btn-puffy-violet flex cursor-pointer items-center gap-2 px-4 py-2 text-sm font-bold text-gray-700">
                <FolderPlus size={16} />
                <span className="hidden sm:inline">{t('files.upload_folder')}</span>
                <input
                  type="file"
                  // @ts-ignore - webkitdirectory is browser standard extension for folder selection
                  webkitdirectory="true"
                  directory=""
                  multiple
                  className="hidden"
                  onChange={(e) => e.target.files && onUpload(e.target.files)}
                />
              </label>
            </>
          )}
        </div>
      </div>

      {uploadProgress && (
        <div className="space-y-1 rounded-2xl bg-pastel-blue/10 px-3 py-1.5 text-xs font-bold text-gray-600 dark:bg-dream-bg dark:text-gray-300">
          <div className="flex justify-between">
            <span className="truncate">{uploadProgress.fileName} ({uploadProgress.current}/{uploadProgress.total})</span>
            <span>{uploadProgress.percent}%</span>
          </div>
          <div className="h-1.5 w-full overflow-hidden rounded-full bg-gray-200 dark:bg-dream-surface">
            <div className="h-full bg-pastel-blue transition-all" style={{ width: `${uploadProgress.percent}%` }} />
          </div>
        </div>
      )}
    </div>
  )
}
