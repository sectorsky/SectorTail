'use client'
/**
 * MotdField — サーバー設定画面の MOTD / server-name 入力欄
 * ==========================================================
 *
 * [今回追加] (MOTD 改修: Java / Bedrock 分岐の統括コンポーネント)
 *
 * サーバー種別 (server_type) に応じて、同じ設定欄の位置で
 * UI・ラベル・補助説明・バリデーションを切り替える。
 *
 * - Java 版 (vanilla / paper / forge / neoforge / fabric):
 *     ・単純なテキストボックスではなく、色・装飾・改行を反映した
 *       「MOTD 表示エリア」(MotdPreview) を表示する。
 *     ・横の「編集」ボタンから MOTD 専用エディタ (MotdEditorModal)
 *       をポップアップ表示し、保存内容を表示エリアへ即時反映する。
 *     ・保存先は server.properties の ``motd`` キー。
 * - Bedrock 版:
 *     ・既存のテキストボックス形式を維持する (専用エディタにはしない)。
 *     ・保存先は server.properties の ``server-name`` キーであり、
 *       単一行文字列として扱う (セミコロン禁止 / 前後空白・改行は正規化)。
 *     ・ラベルは「MOTD」ではなく「サーバー名 (server-name)」とし、
 *       Java 版との違いが分かる補助文を表示する (すべて i18n)。
 */
import React, { useState } from 'react'
import { Pencil } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import MotdPreview from '@/components/server/MotdPreview'
import MotdEditorModal from '@/components/server/MotdEditorModal'
import { validateBedrockServerName } from '@/lib/motd'

interface MotdFieldProps {
  /** サーバー種別 ('bedrock' なら統合版扱い) */
  serverType: string
  /** MC バージョン (Java 版の保存形式プレビューで 1.19 以下判定に利用) */
  mcVersion: string
  /** 現在値 (UI 内部表現: Java=§ 記法+実改行 / Bedrock=単一行) */
  value: string
  /** 値変更時コールバック (内部表現のまま返す) */
  onChange: (value: string) => void
  /** 入力欄のクラス (ページ側の INPUT_CLS を踏襲する) */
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
        <p className="text-xs text-gray-400 mt-1">{t('server_settings.server_name_hint')}</p>
        {errKey && (
          <p className="text-xs font-bold text-red-500 mt-1">{t(errKey)}</p>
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
          <Pencil size={14} /> {t('server_settings.motd_edit_btn')}
        </button>
      </div>
      <p className="text-xs text-gray-400 mt-1">{t('server_settings.motd_hint')}</p>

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
