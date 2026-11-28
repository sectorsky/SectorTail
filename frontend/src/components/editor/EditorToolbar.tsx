'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Action toolbar for the editor providing save, undo/redo, wrap, minimap, whitespace, EOL, and validation indicators.
 * JA: 保存、Undo/Redo、折り返し、ミニマップ・空白表示切替、改行コード変換、および構文検証バッジを提供するエディタツールバー。
 */

import { motion } from 'framer-motion'
import {
  AlignLeft, ArrowRightToLine, CheckCircle2, Code2, Eye, Lock,
  Map, Redo2, Save, Search, Undo2, Unlock, AlertTriangle, WrapText,
} from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'

interface Props {
  canWrite?: boolean
  isDirty: boolean
  isSaving: boolean
  isAutoSave: boolean
  isWrap: boolean
  isReadOnly: boolean
  showMinimap: boolean
  showWhitespace: boolean
  eol: 'CRLF' | 'LF' | 'CR'
  syntaxError: string | null
  onSave: () => void
  onUndo: () => void
  onRedo: () => void
  onToggleWrap: () => void
  onToggleAutoSave: () => void
  onToggleMinimap: () => void
  onToggleWhitespace: () => void
  onToggleEol: () => void
  onFormat: () => void
  onSearch: () => void
  onGotoLine: () => void
  onToggleReadOnly: () => void
}

export default function EditorToolbar({
  canWrite = true, isDirty, isSaving, isAutoSave, isWrap, isReadOnly,
  showMinimap, showWhitespace, eol, syntaxError,
  onSave, onUndo, onRedo, onToggleWrap, onToggleAutoSave,
  onToggleMinimap, onToggleWhitespace, onToggleEol,
  onFormat, onSearch, onGotoLine, onToggleReadOnly,
}: Props) {
  const { t } = useI18n()
  const locked = !canWrite || isReadOnly

  return (
    <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-pastel-blue/20 bg-white/80 px-4 py-2 backdrop-blur-md dark:border-dream-border dark:bg-dream-surface/80">
      <div className="flex flex-shrink-0 flex-wrap items-center gap-1.5">
        <motion.button
          whileHover={{ scale: 1.05 }}
          whileTap={{ scale: 0.95 }}
          onClick={onSave}
          disabled={!canWrite || isSaving || (!isDirty && !isAutoSave) || locked}
          className={`flex items-center gap-1.5 rounded-xl px-4 py-1.5 text-sm font-bold shadow-btn transition-all disabled:opacity-45 ${
            isSaving ? 'bg-yellow-100 text-yellow-600' :
            isDirty && !locked ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-gray-800' :
            'bg-gray-100 text-gray-400 dark:bg-dream-bg dark:text-gray-500'
          }`}
        >
          <Save size={16} />
          {isSaving ? t('editor.saving') : t('editor.save')}
        </motion.button>

        <div className="mx-1 hidden h-5 w-px bg-gray-200 dark:bg-dream-border sm:block" />

        <button type="button" onClick={onUndo} disabled={locked} className="rounded-lg p-1.5 text-gray-500 transition-colors hover:bg-pastel-blue/20 disabled:opacity-30 dark:hover:bg-dream-bg" title={t('editor.undo')}>
          <Undo2 size={16} />
        </button>
        <button type="button" onClick={onRedo} disabled={locked} className="rounded-lg p-1.5 text-gray-500 transition-colors hover:bg-pastel-blue/20 disabled:opacity-30 dark:hover:bg-dream-bg" title={t('editor.redo')}>
          <Redo2 size={16} />
        </button>

        <div className="mx-1 hidden h-5 w-px bg-gray-200 dark:bg-dream-border sm:block" />

        <button type="button" onClick={onToggleWrap} className={`rounded-lg p-1.5 transition-colors ${isWrap ? 'bg-pastel-blue/30 text-blue-600 dark:text-blue-400' : 'text-gray-500 hover:bg-pastel-blue/20 dark:hover:bg-dream-bg'}`} title={isWrap ? t('editor.no_wrap') : t('editor.wrap')}>
          {isWrap ? <AlignLeft size={16} /> : <WrapText size={16} />}
        </button>
        <button type="button" onClick={onToggleMinimap} className={`rounded-lg p-1.5 transition-colors ${showMinimap ? 'bg-pastel-blue/30 text-blue-600 dark:text-blue-400' : 'text-gray-500 hover:bg-pastel-blue/20 dark:hover:bg-dream-bg'}`} title={t('editor.minimap_toggle')}>
          <Map size={16} />
        </button>
        <button type="button" onClick={onToggleWhitespace} className={`rounded-lg p-1.5 transition-colors ${showWhitespace ? 'bg-pastel-blue/30 text-blue-600 dark:text-blue-400' : 'text-gray-500 hover:bg-pastel-blue/20 dark:hover:bg-dream-bg'}`} title={t('editor.whitespace_toggle')}>
          <Eye size={16} />
        </button>
        <button type="button" onClick={onFormat} disabled={locked} className="rounded-lg p-1.5 text-gray-500 transition-colors hover:bg-pastel-blue/20 disabled:opacity-30 dark:hover:bg-dream-bg" title={t('editor.format')}>
          <Code2 size={16} />
        </button>

        <div className="mx-1 hidden h-5 w-px bg-gray-200 dark:bg-dream-border sm:block" />

        <button type="button" onClick={onSearch} className="rounded-lg p-1.5 text-gray-500 transition-colors hover:bg-pastel-blue/20 dark:hover:bg-dream-bg" title={t('editor.search')}>
          <Search size={16} />
        </button>
        <button type="button" onClick={onGotoLine} className="rounded-lg p-1.5 text-gray-500 transition-colors hover:bg-pastel-blue/20 dark:hover:bg-dream-bg" title={t('editor.goto_line')}>
          <ArrowRightToLine size={16} />
        </button>
        <button
          type="button"
          disabled={locked}
          onClick={onToggleEol}
          title={t('editor.convert_eol')}
          className="rounded-lg border border-pastel-blue/30 px-2 py-1 text-[11px] font-black text-gray-600 hover:bg-pastel-blue/15 disabled:opacity-45 dark:border-dream-border dark:text-gray-300"
        >
          {eol}
        </button>
      </div>

      <div className="ml-auto flex flex-shrink-0 flex-wrap items-center gap-2.5">
        {syntaxError ? (
          <span title={syntaxError} className="inline-flex max-w-[220px] items-center gap-1 truncate rounded-xl bg-red-100 px-2.5 py-1 text-[11px] font-bold text-red-700 dark:bg-red-900/35 dark:text-red-300 lg:max-w-sm xl:max-w-md">
            <AlertTriangle size={12} className="shrink-0" />
            <span className="truncate">{syntaxError}</span>
          </span>
        ) : (
          <span className="inline-flex items-center gap-1 rounded-xl bg-pastel-green/30 px-2.5 py-1 text-[11px] font-bold text-green-700 dark:bg-green-900/25 dark:text-green-300">
            <CheckCircle2 size={12} />
            <span>{t('editor.syntax_ok')}</span>
          </span>
        )}

        <button
          type="button"
          disabled={!canWrite}
          onClick={onToggleReadOnly}
          title={!canWrite ? t('editor.read_only_permission_lock') : undefined}
          className={`flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold transition-colors disabled:opacity-75 ${
            locked ? 'bg-red-100 text-red-600 dark:bg-red-900/30 dark:text-red-400' : 'bg-green-100 text-green-600 dark:bg-green-900/30 dark:text-green-400'
          }`}
        >
          {locked ? <Lock size={14} /> : <Unlock size={14} />}
          {!canWrite ? t('editor.read_only_perm') : locked ? t('editor.read_only') : t('editor.editable')}
        </button>

        <label className={`flex items-center gap-2 ${locked ? 'cursor-not-allowed opacity-45' : 'cursor-pointer'}`}>
          <span className="text-xs font-bold text-gray-500 dark:text-gray-400">{t('editor.auto_save')}</span>
          <div className={`relative h-4 w-8 rounded-full transition-colors ${isAutoSave && !locked ? 'bg-pastel-blue' : 'bg-gray-300 dark:bg-gray-600'}`}>
            <motion.div
              className="absolute left-0.5 top-0.5 h-3 w-3 rounded-full bg-white shadow-sm"
              animate={{ x: isAutoSave && !locked ? 16 : 0 }}
              transition={{ type: 'spring', stiffness: 500, damping: 30 }}
            />
            <input type="checkbox" disabled={locked} checked={isAutoSave && !locked} onChange={onToggleAutoSave} className="hidden" />
          </div>
        </label>
      </div>
    </div>
  )
}
