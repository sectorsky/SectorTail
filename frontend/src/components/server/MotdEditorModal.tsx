'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Rich MOTD editor modal featuring color palettes, format buttons, and live Minecraft preview.
 * JA: カラーパレット、書式ボタントリガー、およびライブ描画プレビューを備えた MOTD 編集モーダル。
 */

import { useMemo, useRef, useState } from 'react'
import { Bold, Copy, CornerDownLeft, Italic, RotateCcw, Shuffle, Strikethrough, Underline } from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import MotdPreview from '@/components/server/MotdPreview'
import MotdStarterTemplatesBar from '@/components/server/MotdStarterTemplatesBar'
import AdvancedSection from '@/components/ui/AdvancedSection'
import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import {
  MOTD_COLORS, MOTD_FORMATS, MOTD_MAX_LINES,
  encodeMotdForProperties, validateJavaMotd,
  insertCodeAt, insertNewlineAt,
} from '@/lib/motd'

interface MotdEditorModalProps {
  /**
   * EN: Initial MOTD string (internal format: section sign § + real line breaks).
   * JA: 初期 MOTD 文字列（内部表現: セクション記号 § + 実改行）。
   */
  initialValue: string
  /**
   * EN: Target Minecraft version for storage format preview.
   * JA: 保存形式プレビュー用の対象 Minecraft バージョン。
   */
  mcVersion: string
  /**
   * EN: Save callback returning internal MOTD representation.
   * JA: 編集後の MOTD 内部表現を返す保存コールバック。
   */
  onSave: (value: string) => void
  onClose: () => void
}

/**
 * EN: Resolves formatting icon associated with MOTD styling code.
 * JA: MOTD 装飾コードに対応するアイコンコンポーネントを解決する。
 */
function formatIcon(code: string) {
  switch (code) {
    case 'l': return <Bold size={16} />
    case 'o': return <Italic size={16} />
    case 'n': return <Underline size={16} />
    case 'm': return <Strikethrough size={16} />
    case 'k': return <Shuffle size={16} />
    case 'r': return <RotateCcw size={16} />
    default: return null
  }
}

export default function MotdEditorModal({ initialValue, mcVersion, onSave, onClose }: MotdEditorModalProps) {
  const { t } = useI18n()
  const [text, setText] = useState(initialValue || '')
  const areaRef = useRef<HTMLTextAreaElement | null>(null)

  const encoded = useMemo(
    () => encodeMotdForProperties(text, 'java', mcVersion),
    [text, mcVersion],
  )
  const errors = useMemo(() => validateJavaMotd(text), [text])
  const lineCount = useMemo(
    () => (text || '').replace(/\r\n?/g, '\n').split('\n').length,
    [text],
  )

  /**
   * EN: Inserts formatting code or line break at current cursor position and maintains selection.
   * JA: textarea の現在カーソル位置に書式コードまたは改行を挿入し、カーソル位置を追従維持する。
   */
  const applyInsert = (maker: (s: number, e: number) => { text: string; caret: number } | null) => {
    const el = areaRef.current
    const s = el ? el.selectionStart : text.length
    const e = el ? el.selectionEnd : text.length
    const result = maker(s, e)
    if (!result) return
    setText(result.text)
    // EN: Restore the caret after React has rendered the new text. JA: 新しい文字列が描画されたあとにカーソル位置を戻す。
    requestAnimationFrame(() => {
      if (areaRef.current) {
        areaRef.current.focus()
        areaRef.current.setSelectionRange(result.caret, result.caret)
      }
    })
  }

  const insertColor  = (code: string) => applyInsert((s, e) => insertCodeAt(text, code, s, e))
  const insertFormat = (code: string) => applyInsert((s, e) => insertCodeAt(text, code, s, e))
  const insertBreak  = () => {
    if (lineCount >= MOTD_MAX_LINES) {
      toast.error(t('motd_editor.err_too_many_lines'))
      return
    }
    applyInsert((s, e) => insertNewlineAt(text, s, e))
  }

  const copyEncoded = async () => {
    try {
      await navigator.clipboard.writeText(encoded)
      toast.success(t('motd_editor.copied'))
    } catch {
      toast.error(t('motd_editor.copy_failed'))
    }
  }

  const handleSave = () => {
    if (errors.length > 0) return
    onSave(text)
    onClose()
  }

  return (
    <Dialog
      open
      onClose={onClose}
      closeOnBackdrop={false}
      title={t('motd_editor.title')}
      description={t('motd_editor.desc')}
      footer={
        <>
          <button type="button" onClick={onClose} className="btn-plain min-h-11 flex-1 px-5 text-sm">{t('common.cancel')}</button>
          <button type="button" onClick={handleSave} disabled={errors.length > 0} className="btn-puffy min-h-11 flex-1 px-5 text-sm disabled:opacity-50">{t('motd_editor.apply')}</button>
        </>
      }
    >
      <div className="space-y-5">
        <div>
          <p className="mb-1.5 text-sm font-bold text-gray-700 dark:text-gray-100">{t('motd_editor.preview')}</p>
          <MotdPreview variant="game" text={text} placeholder={t('motd_editor.preview_placeholder')} />
        </div>

        <MotdStarterTemplatesBar currentText={text} onApply={setText} />

        <Field
          label={t('motd_editor.input_label', { max: MOTD_MAX_LINES })}
          hint={t('motd_editor.line_count', { count: lineCount, max: MOTD_MAX_LINES })}
          error={errors.length > 0 ? errors.map((key) => t(key)).join(' ') : undefined}
        >
          <textarea
            ref={areaRef}
            value={text}
            onChange={(event) => setText(event.target.value)}
            rows={MOTD_MAX_LINES}
            placeholder={t('motd_editor.input_placeholder')}
            className={`${INPUT_CLASS} font-mono`}
          />
        </Field>

        <div>
          <p className="mb-2 text-sm font-bold text-gray-700 dark:text-gray-100">{t('motd_editor.colors')}</p>
          <div className="grid grid-cols-8 gap-2">
            {MOTD_COLORS.map((color) => (
              <button
                key={color.code}
                type="button"
                aria-label={t(`motd_editor.color_${color.key}`)}
                title={t(`motd_editor.color_${color.key}`)}
                onClick={() => insertColor(color.code)}
                className="h-10 rounded-xl border-2 border-black/30 transition-transform hover:scale-105 dark:border-white/30"
                style={{ backgroundColor: color.hex }}
              />
            ))}
          </div>
        </div>

        <div>
          <p className="mb-2 text-sm font-bold text-gray-700 dark:text-gray-100">{t('motd_editor.formats')}</p>
          <div className="flex flex-wrap gap-2">
            {MOTD_FORMATS.map((format) => (
              <button key={format.code} type="button" onClick={() => insertFormat(format.code)} className="btn-plain inline-flex min-h-10 items-center gap-1.5 px-3.5 text-sm">
                {formatIcon(format.code)} {t(`motd_editor.fmt_${format.key}`)}
              </button>
            ))}
            <button type="button" onClick={insertBreak} className="btn-plain inline-flex min-h-10 items-center gap-1.5 px-3.5 text-sm">
              <CornerDownLeft size={15} aria-hidden="true" /> {t('motd_editor.newline')}
            </button>
          </div>
        </div>

        <AdvancedSection title={t('motd_editor.output_label')} contents={[]}>
          <div className="flex items-start gap-2">
            <code className="min-w-0 flex-1 break-all rounded-2xl bg-white px-4 py-3 font-mono text-sm text-gray-700 dark:bg-dream-bg dark:text-gray-200">{encoded}</code>
            <button type="button" onClick={copyEncoded} aria-label={t('motd_editor.copy')} title={t('motd_editor.copy')} className="btn-plain inline-flex min-h-11 min-w-11 items-center justify-center px-3">
              <Copy size={16} aria-hidden="true" />
            </button>
          </div>
          <p className="text-sm text-gray-600 dark:text-gray-300">{t('motd_editor.output_hint')}</p>
        </AdvancedSection>
      </div>
    </Dialog>
  )
}
