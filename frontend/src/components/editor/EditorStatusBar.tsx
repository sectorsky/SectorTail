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
  encoding?: string
  syntaxError?: string | null
  onEncodingChange?: (targetEncoding: string) => void
  onToggleEol?: () => void
}

export default function EditorStatusBar({
  content,
  isAutoSave,
  isDirty,
  isSaving,
  encoding = 'utf-8',
  syntaxError = null,
  onEncodingChange,
  onToggleEol,
}: Props) {
  const { t } = useI18n()
  
  const lines = getLineCount(content)
  const words = getWordCount(content)
  const chars = getCharCount(content)
  const eol = detectLineEnding(content)

  return (
    <div className="flex items-center justify-between px-4 py-1.5 bg-white/80 dark:bg-dream-surface/80 backdrop-blur-md border-t border-pastel-blue/20 dark:border-dream-border text-[11px] font-bold text-gray-500 dark:text-gray-400 select-none">
      <div className="flex items-center gap-4">
        <span>{lines} {t('editor.lines')}</span>
        <span>{words} {t('editor.words')}</span>
        <span>{chars} {t('editor.chars')}</span>
      </div>
      
      <div className="flex items-center gap-4">
        {syntaxError && <span className="max-w-[200px] truncate text-red-500">{syntaxError}</span>}
        {isAutoSave && (
          <span className="flex items-center gap-1 text-pastel-blue dark:text-dream-neon-blue">
            <span className="w-1.5 h-1.5 rounded-full bg-current animate-pulse" />
            {t('editor.auto_save')} ON
          </span>
        )}
        {isSaving ? (
          <span className="text-yellow-500">{t('editor.saving')}</span>
        ) : isDirty ? (
          <span className="text-orange-400">{t('editor.unsaved')}</span>
        ) : (
          <span className="text-green-500">{t('editor.saved')}</span>
        )}
        {/* EN: Selector triggers encoding reload or save-time conversion dialog. JA: 選択で指定文字コードの再読込または保存時変換ダイアログを起動。 */}
        {onEncodingChange ? (
          <select
            aria-label={t('editor.encoding')}
            title={t('editor.encoding')}
            value={encoding}
            onChange={(e) => onEncodingChange(e.target.value)}
            className="rounded-lg bg-pastel-blue/10 dark:bg-dream-bg border border-pastel-blue/30 dark:border-dream-border px-2 py-0.5 text-[11px] font-bold text-gray-700 dark:text-gray-200 focus:outline-none cursor-pointer"
          >
            {SUPPORTED_ENCODINGS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        ) : (
          <span>{encoding.toUpperCase()}</span>
        )}
        {onToggleEol ? (
          <button type="button" onClick={onToggleEol} title={t('editor.convert_eol')} className="hover:underline">
            {eol}
          </button>
        ) : (
          <span>{eol}</span>
        )}
      </div>
    </div>
  )
}
