'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Rich MOTD editor modal featuring color palettes, format buttons, and live Minecraft preview.
 * JA: カラーパレット、書式ボタントリガー、およびライブ描画プレビューを備えた MOTD 編集モーダル。
 */

import React, { useState, useRef, useMemo } from 'react'
import { X, Copy, Bold, Italic, Underline, Strikethrough, Shuffle, RotateCcw } from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import MotdPreview from '@/components/server/MotdPreview'
import MotdStarterTemplatesBar from '@/components/server/MotdStarterTemplatesBar'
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
    case 'l': return <Bold size={13} />
    case 'o': return <Italic size={13} />
    case 'n': return <Underline size={13} />
    case 'm': return <Strikethrough size={13} />
    case 'k': return <Shuffle size={13} />
    case 'r': return <RotateCcw size={13} />
    default: return null
  }
}

export default function MotdEditorModal({ initialValue, mcVersion, onSave, onClose }: MotdEditorModalProps) {
  const { t } = useI18n()
  const [text, setText] = useState(initialValue || '')
  const areaRef = useRef<HTMLTextAreaElement | null>(null)

  // 保存形式 (server.properties) の出力 — コピー可能な表示に使う
  const encoded = useMemo(
    () => encodeMotdForProperties(text, 'java', mcVersion),
    [text, mcVersion],
  )
  // バリデーション (行数など)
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
    // 描画後にカーソル位置を復元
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
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}
    >
      <div className="card-puffy w-full max-w-xl p-6 relative max-h-[90vh] overflow-y-auto">
        <button onClick={onClose}
          className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface"
          aria-label={t('motd_editor.close')}>
          <X size={18} />
        </button>

        <h2 className="text-xl font-black text-gray-800 dark:text-white mb-1">
          {t('motd_editor.title')}
        </h2>
        <p className="text-xs text-gray-400 mb-3">{t('motd_editor.desc')}</p>

        <MotdStarterTemplatesBar currentText={text} onApply={setText} />

        {/* 編集エリア */}
        <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
          {t('motd_editor.input_label', { max: MOTD_MAX_LINES })}
        </label>
        <textarea
          ref={areaRef}
          value={text}
          onChange={e => setText(e.target.value)}
          rows={MOTD_MAX_LINES}
          placeholder={t('motd_editor.input_placeholder')}
          className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white font-mono text-sm"
        />
        <p className="text-xs text-gray-400 mt-1">
          {t('motd_editor.line_count', { count: lineCount, max: MOTD_MAX_LINES })}
        </p>

        {/* バリデーション表示 */}
        {errors.length > 0 && (
          <div className="mt-2 px-3 py-2 rounded-xl bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-700/40">
            {errors.map(k => (
              <p key={k} className="text-xs font-bold text-red-500">{t(k)}</p>
            ))}
          </div>
        )}

        {/* 色パレット (16 色) */}
        <p className="text-sm font-bold text-gray-700 dark:text-white mt-4 mb-2">
          {t('motd_editor.colors')}
        </p>
        <div className="grid grid-cols-8 gap-1.5">
          {MOTD_COLORS.map(c => (
            <button
              key={c.code}
              type="button"
              title={t(`motd_editor.color_${c.key}`)}
              onClick={() => insertColor(c.code)}
              className="h-8 rounded-lg border-2 border-black/30 hover:scale-110 transition-transform"
              style={{ backgroundColor: c.hex }}
            />
          ))}
        </div>

        {/* 装飾 + 改行 */}
        <p className="text-sm font-bold text-gray-700 dark:text-white mt-4 mb-2">
          {t('motd_editor.formats')}
        </p>
        <div className="flex flex-wrap gap-1.5">
          {MOTD_FORMATS.map(f => (
            <button
              key={f.code}
              type="button"
              onClick={() => insertFormat(f.code)}
              className="flex items-center gap-1 px-3 py-1.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border text-xs font-bold text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/10"
            >
              {formatIcon(f.code)} {t(`motd_editor.fmt_${f.key}`)}
            </button>
          ))}
          <button
            type="button"
            onClick={insertBreak}
            className="flex items-center gap-1 px-3 py-1.5 rounded-xl border-2 border-pastel-pink/40 text-xs font-bold text-gray-600 dark:text-gray-300 hover:bg-pastel-pink/10"
          >
            ↵ {t('motd_editor.newline')}
          </button>
        </div>

        {/* ライブプレビュー */}
        <p className="text-sm font-bold text-gray-700 dark:text-white mt-4 mb-2">
          {t('motd_editor.preview')}
        </p>
        <MotdPreview text={text} placeholder={t('motd_editor.preview_placeholder')} />

        {/* コピー可能な出力表示 (server.properties 保存形式) */}
        <p className="text-sm font-bold text-gray-700 dark:text-white mt-4 mb-2">
          {t('motd_editor.output_label')}
        </p>
        <div className="flex gap-2">
          <code className="flex-1 px-3 py-2 rounded-xl bg-gray-100 dark:bg-dream-bg text-xs font-mono text-gray-600 dark:text-gray-300 break-all">
            {encoded}
          </code>
          <button
            type="button"
            onClick={copyEncoded}
            className="px-3 py-2 rounded-xl border-2 border-pastel-blue/40 text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/10"
            title={t('motd_editor.copy')}
          >
            <Copy size={15} />
          </button>
        </div>
        <p className="text-[11px] text-gray-400 mt-1">{t('motd_editor.output_hint')}</p>

        {/* アクション */}
        <div className="flex gap-3 mt-6">
          <button
            type="button"
            onClick={onClose}
            className="flex-1 py-2.5 rounded-2xl border-2 border-gray-200 dark:border-dream-border font-bold text-gray-500 hover:bg-gray-50 dark:hover:bg-dream-surface"
          >
            {t('common.cancel')}
          </button>
          <button
            type="button"
            onClick={handleSave}
            disabled={errors.length > 0}
            className="flex-1 btn-puffy py-2.5 font-black text-gray-700 disabled:opacity-50"
          >
            {t('motd_editor.apply')}
          </button>
        </div>
      </div>
    </div>
  )
}
