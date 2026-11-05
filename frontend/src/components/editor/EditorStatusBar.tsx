'use client'

/**
 * EN: Editor status bar displaying line/word/character metrics, encoding, and auto-save state.
 * JA: 行数/単語数/文字数メトリクス、文字エンコーディング、および自動保存状態を表示するステータスバー。
 */

import { useI18n } from '@/contexts/I18nContext'
import { getLineCount, getWordCount, getCharCount, detectLineEnding } from '@/lib/editorUtils'

/**
 * EN: Props for EditorStatusBar component.
 * JA: EditorStatusBar コンポーネントのプロパティ定義。
 */
interface Props {
  content: string
  isAutoSave: boolean
  isDirty: boolean
  isSaving: boolean
  /**
   * EN: Callback to trigger encoding conversion dialog.
   * JA: エンコーディング変換モーダルを開くコールバック。
   */
  onRequestEncodingChange?: (targetEncoding: string) => void
}

/**
 * EN: EditorStatusBar renders document statistics and encoding selection trigger.
 * JA: ドキュメント統計および文字コード選択トリガーを描画するエディタステータスバー。
 */
export default function EditorStatusBar({ content, isAutoSave, isDirty, isSaving, onRequestEncodingChange }: Props) {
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
        {/* EN: Click triggers encoding conversion dialog. JA: クリックでエンコーディング変換ダイアログを表示。 */}
        {onRequestEncodingChange ? (
          <button
            type="button"
            onClick={() => onRequestEncodingChange('shift_jis')}
            className="hover:text-pink-500 transition-colors cursor-pointer"
            title={t('editor.encoding')}
          >
            UTF-8 ▾
          </button>
        ) : (
          <span>UTF-8</span>
        )}
        <span>{eol}</span>
      </div>
    </div>
  )
}
