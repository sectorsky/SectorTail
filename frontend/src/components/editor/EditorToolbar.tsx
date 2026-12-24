'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Action toolbar for the editor providing save, undo/redo, wrap, minimap, whitespace, EOL, and validation indicators.
 * JA: 保存、Undo/Redo、折り返し、ミニマップ・空白表示切替、改行コード変換、および構文検証バッジを提供するエディタツールバー。
 */

import { AlertTriangle, AlignLeft, ArrowRightToLine, Code2, Eye, Lock, Map, Redo2, Save, Search, Timer, Undo2, WrapText } from 'lucide-react'
import ActionMenu from '@/components/ui/ActionMenu'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  canWrite: boolean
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
  canWrite, isDirty, isSaving, isAutoSave, isWrap, isReadOnly,
  showMinimap, showWhitespace, eol, syntaxError,
  onSave, onUndo, onRedo, onToggleWrap, onToggleAutoSave,
  onToggleMinimap, onToggleWhitespace, onToggleEol,
  onFormat, onSearch, onGotoLine, onToggleReadOnly,
}: Props) {
  const { t } = useI18n()
  const locked = !canWrite || isReadOnly

  const iconButton = 'flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl text-gray-700 hover:bg-pastel-blue/20 disabled:opacity-40 dark:text-gray-100 dark:hover:bg-dream-bg'

  return (
    <div className="flex shrink-0 items-center gap-1 border-b border-pastel-blue/30 bg-white px-2 py-1.5 dark:border-dream-border dark:bg-dream-surface sm:px-3">
      <button type="button" onClick={onSave} disabled={locked || isSaving || (!isDirty && !isAutoSave)} className="btn-puffy mr-1 inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
        <Save size={17} aria-hidden="true" /> {t(isSaving ? 'editor.saving' : 'editor.save')}
      </button>
      <button type="button" onClick={onUndo} disabled={locked} aria-label={t('editor.undo')} title={t('editor.undo')} className={iconButton}><Undo2 size={18} aria-hidden="true" /></button>
      <button type="button" onClick={onRedo} disabled={locked} aria-label={t('editor.redo')} title={t('editor.redo')} className={iconButton}><Redo2 size={18} aria-hidden="true" /></button>
      <button type="button" onClick={onSearch} aria-label={t('editor.search')} title={t('editor.search')} className={iconButton}><Search size={18} aria-hidden="true" /></button>

      <div className="ml-auto flex min-w-0 items-center gap-2">
        {syntaxError && (
          <span role="status" title={syntaxError} className="hidden min-w-0 items-center gap-1.5 rounded-2xl bg-red-50 px-3 py-1.5 text-sm font-bold text-red-700 dark:bg-red-500/15 dark:text-red-200 sm:inline-flex">
            <AlertTriangle size={16} aria-hidden="true" className="shrink-0" /> <span className="max-w-72 truncate xl:max-w-lg">{syntaxError}</span>
          </span>
        )}
        {locked && (
          <span title={canWrite ? undefined : t('editor.read_only_permission_lock')} className="inline-flex shrink-0 items-center gap-1.5 rounded-2xl bg-amber-50 px-3 py-1.5 text-sm font-bold text-amber-800 dark:bg-amber-500/15 dark:text-amber-200">
            <Lock size={16} aria-hidden="true" /> {t(canWrite ? 'editor.read_only' : 'editor.read_only_perm')}
          </span>
        )}
        <ActionMenu
          label={t('editor.more')}
          items={[
            { key: 'autosave', label: t('editor.auto_save'), icon: Timer, checked: isAutoSave && !locked, onSelect: onToggleAutoSave, disabled: locked },
            { key: 'readonly', label: t('editor.lock_editing'), icon: Lock, checked: isReadOnly, onSelect: onToggleReadOnly, disabled: !canWrite },
            { key: 'format', label: t('editor.format'), icon: Code2, onSelect: onFormat, disabled: locked },
            { key: 'goto', label: t('editor.goto_line'), icon: ArrowRightToLine, onSelect: onGotoLine },
            { key: 'wrap', label: t('editor.wrap'), icon: WrapText, checked: isWrap, onSelect: onToggleWrap },
            { key: 'minimap', label: t('editor.minimap'), icon: Map, checked: showMinimap, onSelect: onToggleMinimap },
            { key: 'whitespace', label: t('editor.whitespace'), icon: Eye, checked: showWhitespace, onSelect: onToggleWhitespace },
            { key: 'eol', label: t('editor.change_eol', { current: eol }), icon: AlignLeft, onSelect: onToggleEol, disabled: locked },
          ]}
        />
      </div>
    </div>
  )
}
