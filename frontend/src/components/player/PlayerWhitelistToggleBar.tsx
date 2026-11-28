'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Compact whitelist/allowlist enforcement toggle bar shown inside the Server Players view.
 * JA: サーバープレイヤー管理画面でサーバー側のホワイトリスト/アローリスト有効設定を切り替えるトグルバー。
 */

import { ShieldCheck } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  supported: boolean
  enabled: boolean
  busy: boolean
  canEdit: boolean
  onToggle: (nextEnabled: boolean) => void
}

export default function PlayerWhitelistToggleBar({
  supported,
  enabled,
  busy,
  canEdit,
  onToggle,
}: Props) {
  const { t } = useI18n()
  if (!supported) return null

  return (
    <div className="card-puffy flex flex-wrap items-center justify-between gap-3 p-4">
      <div className="flex min-w-0 flex-1 items-center gap-2.5">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-2xl bg-pastel-blue/25 text-blue-600 dark:bg-dream-neon-blue/20 dark:text-dream-neon-blue">
          <ShieldCheck size={18} />
        </div>
        <div className="min-w-0">
          <p className="text-sm font-black text-gray-800 dark:text-white">{t('players.whitelist_enforce_title')}</p>
          <p className="text-xs text-gray-500 dark:text-gray-400">{t('players.whitelist_enforce_desc')}</p>
        </div>
      </div>

      <button
        type="button"
        role="switch"
        aria-checked={enabled}
        disabled={!canEdit || busy}
        onClick={() => onToggle(!enabled)}
        className={`flex shrink-0 items-center gap-2 whitespace-nowrap rounded-2xl px-4 py-2 text-xs font-black transition disabled:cursor-not-allowed disabled:opacity-50 ${
          enabled
            ? 'bg-emerald-100 text-emerald-700 hover:bg-emerald-200 dark:bg-emerald-900/40 dark:text-emerald-200'
            : 'bg-gray-100 text-gray-600 hover:bg-gray-200 dark:bg-dream-surface dark:text-gray-300'
        }`}
      >
        <span className={`h-2.5 w-2.5 rounded-full ${enabled ? 'bg-emerald-500' : 'bg-gray-400'}`} />
        <span>{enabled ? t('players.whitelist_enforce_on') : t('players.whitelist_enforce_off')}</span>
      </button>
    </div>
  )
}
