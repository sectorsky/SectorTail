'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Whitelist and banned player tabs displaying add/remove whitelist and unban management rows.
 * JA: ホワイトリスト追加/削除および BAN プレイヤー解除を管理するタブパネルコンポーネント。
 */

import { useState } from 'react'
import { useI18n } from '@/contexts/I18nContext'

export interface WhitelistTabProps {
  whitelist: Array<{ uuid?: string; name: string }>
  canWhitelist: boolean
  onAdd: (name: string) => Promise<void>
  onRemove: (name: string) => Promise<void>
}

/**
 * EN: Render whitelist add form and configured player entries.
 * JA: ホワイトリスト追加フォームおよび登録済みプレイヤー一覧を描画する。
 */
export function PlayerWhitelistTab({
  whitelist,
  canWhitelist,
  onAdd,
  onRemove,
}: WhitelistTabProps) {
  const { t } = useI18n()
  const [playerInput, setPlayerInput] = useState('')

  const handleAdd = async () => {
    const trimmed = playerInput.trim()
    if (!trimmed) return
    await onAdd(trimmed)
    setPlayerInput('')
  }

  return (
    <div>
      {canWhitelist && (
        <div className="mb-4 flex max-w-2xl flex-col gap-2 sm:flex-row">
          <input
            value={playerInput}
            onChange={(e) => setPlayerInput(e.target.value)}
            placeholder={t('players.player_placeholder')}
            className="flex-1 px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none min-w-0"
          />
          <button
            type="button"
            disabled={!playerInput.trim()}
            onClick={handleAdd}
            className={`btn-puffy px-4! py-2.5! rounded-xl! text-gray-700! dark:text-white! font-bold text-sm whitespace-nowrap shrink-0 transition ${
              !playerInput.trim() ? 'opacity-50 cursor-not-allowed' : ''
            }`}
          >
            {t('players.add')}
          </button>
        </div>
      )}
      {whitelist.length === 0 ? (
        <p className="text-center text-gray-400 dark:text-gray-500 py-6">
          {t('players.whitelist_empty')}
        </p>
      ) : (
        <div className="grid grid-cols-1 gap-2 lg:grid-cols-2">
          {whitelist.map((p) => (
            <div
              key={p.uuid || p.name}
              className="flex items-center justify-between gap-2 rounded-xl border border-pastel-blue/25 bg-pastel-blue/10 px-4 py-3 transition hover:bg-pastel-blue/15 dark:border-dream-border/50 dark:bg-dream-surface dark:hover:bg-dream-bg/60"
            >
              <span className="font-bold text-gray-700 dark:text-white break-words min-w-0">
                {p.name}
              </span>
              {canWhitelist && (
                <button
                  type="button"
                  onClick={() => onRemove(p.name)}
                  className="text-xs px-3 py-1.5 rounded-xl bg-red-100 dark:bg-red-900/40 text-red-700 dark:text-red-300 font-bold hover:bg-red-200 dark:hover:bg-red-900/60 whitespace-nowrap shrink-0 shadow-sm transition"
                >
                  {t('players.remove')}
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export interface BannedTabProps {
  banned: Array<{ uuid?: string; name: string; reason?: string }>
  canBan: boolean
  onUnban: (name: string) => Promise<void>
}

/**
 * EN: Render banned player entries with reason and pardon/unban control.
 * JA: BAN 理由および BAN 解除ボタン付きの BAN プレイヤー一覧を描画する。
 */
export function PlayerBannedTab({ banned, canBan, onUnban }: BannedTabProps) {
  const { t } = useI18n()

  if (banned.length === 0) {
    return (
      <p className="text-center text-gray-400 dark:text-gray-500 py-6">
        {t('players.ban_empty')}
      </p>
    )
  }

  return (
    <div className="grid grid-cols-1 gap-2 lg:grid-cols-2">
      {banned.map((p) => (
        <div
          key={p.uuid || p.name}
          className="flex items-center justify-between gap-2 rounded-xl border border-red-200/60 bg-red-50 px-4 py-3 transition hover:bg-red-100/70 dark:border-red-800/40 dark:bg-red-900/20 dark:hover:bg-red-900/30"
        >
          <div className="min-w-0 flex-1">
            <span className="font-bold text-gray-700 dark:text-white break-words">{p.name}</span>
            {p.reason && (
              <p className="text-xs text-gray-400 dark:text-gray-300 break-words">
                {t('players.ban_reason', { reason: p.reason })}
              </p>
            )}
          </div>
          {canBan && (
            <button
              type="button"
              onClick={() => onUnban(p.name)}
              className="text-xs px-3 py-1.5 rounded-xl bg-green-100 dark:bg-green-900/40 text-green-700 dark:text-green-300 font-bold hover:bg-green-200 dark:hover:bg-green-900/60 whitespace-nowrap shrink-0 shadow-sm transition"
            >
              {t('players.unban')}
            </button>
          )}
        </div>
      ))}
    </div>
  )
}
