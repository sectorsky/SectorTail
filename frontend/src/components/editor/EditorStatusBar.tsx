'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Editor status bar displaying line/word/character metrics, encoding, and auto-save state.
 * JA: 行数/単語数/文字数メトリクス、文字エンコーディング、および自動保存状態を表示するステータスバー。
 */

import { useI18n } from '@/contexts/I18nContext'
import { getLineCount, getWordCount, getCharCount, detectLineEnding } from '@/lib/editorUtils'

const SUPPORTED_ENCODINGS = [
  { value: 'utf-8', label: 'UTF-8' },
  { value: 'utf-8-sig', label: 'UTF-8 (BOM)' },
  { value: 'shift_jis', label: 'Shift_JIS' },
  { value: 'cp932', label: 'CP932 (Windows-31J)' },
  { value: 'euc_jp', label: 'EUC-JP' },
  { value: 'iso2022_jp', label: 'ISO-2022-JP' },
  { value: 'latin_1', label: 'Latin-1' },
] as const

/**
 * EN: Props for EditorStatusBar component.
 * JA: EditorStatusBar コンポーネントのプロパティ定義。
 */
interface Props {
  content: string
  isAutoSave: boolean
  isDirty: boolean
  isSaving: boolean
  encoding: string
  onEncodingChange: (targetEncoding: string) => void
  onToggleEol: () => void
}

export default function EditorStatusBar({
  content,
  isAutoSave,
  isDirty,
  isSaving,
  encoding,
  onEncodingChange,
  onToggleEol,
}: Props) {
  const { t } = useI18n()
  const state = isSaving ? 'editor.saving' : isDirty ? 'editor.unsaved' : 'editor.saved'

  return (
    <div className="flex shrink-0 flex-wrap items-center gap-x-4 gap-y-1 border-t border-pastel-blue/30 bg-white px-3 py-1.5 text-xs font-bold text-gray-600 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300 sm:px-4">
      <span role="status" className={isDirty || isSaving ? 'text-amber-700 dark:text-amber-300' : 'text-emerald-700 dark:text-emerald-300'}>{t(state)}</span>
      {isAutoSave && <span>{t('editor.auto_save_on')}</span>}
      <span className="hidden tabular-nums sm:inline">{t('editor.counts', { lines: getLineCount(content), words: getWordCount(content), chars: getCharCount(content) })}</span>
      <div className="ml-auto flex items-center gap-3">
        {/* EN: Choosing an encoding offers to read the file again or convert it when saving. JA: 選ぶと、読み込み直すか、保存時に変換するかを確認する。 */}
        <select
          aria-label={t('editor.encoding')}
          title={t('editor.encoding')}
          value={encoding}
          onChange={(e) => onEncodingChange(e.target.value)}
          className="min-h-9 cursor-pointer rounded-xl border-2 border-pastel-blue/50 bg-white px-2 text-xs font-bold text-gray-700 outline-none focus:border-blue-400 dark:border-dream-border dark:bg-dream-bg dark:text-gray-100"
        >
          {SUPPORTED_ENCODINGS.map((opt) => <option key={opt.value} value={opt.value}>{opt.label}</option>)}
        </select>
        <button type="button" onClick={onToggleEol} title={t('editor.convert_eol')} className="min-h-9 px-1 hover:underline">{detectLineEnding(content)}</button>
      </div>
    </div>
  )
}
