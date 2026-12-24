'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: MOTD input field component rendering inline preview and modal editor trigger button.
 * JA: インラインプレビューおよびモーダル編集トリガーボタンを備えた MOTD 入力フィールドコンポーネント。
 */

import React, { useState } from 'react'
import { Pencil } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import MotdPreview from '@/components/server/MotdPreview'
import MotdEditorModal from '@/components/server/MotdEditorModal'
import { validateBedrockServerName } from '@/lib/motd'

interface MotdFieldProps {
  /**
   * EN: Server type identifier ('bedrock' renders single-line input).
   * JA: サーバー種別識別子（'bedrock' の場合は単一行モードとして描画）。
   */
  serverType: string
  /**
   * EN: Minecraft version for storage preview evaluation.
   * JA: 保存形式プレビュー判定用の Minecraft バージョン。
   */
  mcVersion: string
  /**
   * EN: Current value in internal representation (§ notation + real line breaks for Java).
   * JA: 現在値（内部表現: Java 版は § 記法+実改行、Bedrock 版は単一行）。
   */
  value: string
  /**
   * EN: Change callback receiving raw internal representation.
   * JA: 値変更時に内部表現を返すコールバック。
   */
  onChange: (value: string) => void
  /**
   * EN: CSS class name applied to input elements.
   * JA: 入力欄要素に適用するスタイルクラス名。
   */
  inputClassName: string
}

export default function MotdField({
  serverType, mcVersion, value, onChange, inputClassName,
}: MotdFieldProps) {
  const { t } = useI18n()
  const [editorOpen, setEditorOpen] = useState(false)
  const isBedrock = (serverType || '').toLowerCase() === 'bedrock'

  // ── Bedrock 版: 既存テキストボックス形式を維持 (server-name) ──
  if (isBedrock) {
    const errKey = validateBedrockServerName(value)
    return (
      <div>
        <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
          {t('server_settings.server_name_bedrock')}
        </label>
        <input
          value={value}
          onChange={e => {
            // server-name は単一行文字列: 改行の混入を防ぐ
            onChange(e.target.value.replace(/\r?\n/g, ' '))
          }}
          placeholder={t('server_settings.server_name_placeholder')}
          className={inputClassName}
        />
        <p className="text-sm text-gray-600 dark:text-gray-300 mt-1">{t('server_settings.server_name_hint')}</p>
        {errKey && (
          <p className="text-sm font-bold text-red-500 mt-1">{t(errKey)}</p>
        )}
      </div>
    )
  }

  // ── Java 版: MOTD 表示エリア + 編集ボタン (ポップアップ専用エディタ) ──
  return (
    <div>
      <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
        {t('server_settings.motd')}
      </label>
      <div className="flex items-start gap-2">
        <div className="flex-1 min-w-0">
          <MotdPreview text={value} placeholder={t('server_settings.motd_placeholder')} />
        </div>
        <button
          type="button"
          onClick={() => setEditorOpen(true)}
          className="flex items-center gap-1.5 px-4 py-2.5 btn-puffy text-gray-700 font-bold text-sm rounded-2xl flex-shrink-0"
        >
          <Pencil size={16} /> {t('server_settings.motd_edit_btn')}
        </button>
      </div>
      <p className="text-sm text-gray-600 dark:text-gray-300 mt-1">{t('server_settings.motd_hint')}</p>

      {editorOpen && (
        <MotdEditorModal
          initialValue={value}
          mcVersion={mcVersion}
          onSave={onChange}
          onClose={() => setEditorOpen(false)}
        />
      )}
    </div>
  )
}
