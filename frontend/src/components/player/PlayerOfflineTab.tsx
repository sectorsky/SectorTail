'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Responsive offline player list tab displaying wrapped UUIDs, last-seen date on all viewports, and compact inspect triggers.
 * JA: 自然な UUID 改行、全画面幅での最終ログイン日表示、および折り返し崩れを防ぐ詳細確認ボタンを備えたオフラインプレイヤー一覧タブ。
 */

import React from 'react'
import { Clock, Eye, UserX } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'

/**
 * EN: Summary entry for a historical or currently offline player returned by the player history API.
 * JA: プレイヤー履歴 API から返却されるオフライン／過去参加プレイヤーのサマリー情報。
 */
export interface OfflinePlayerSummary {
  uuid?: string | null
  name: string
  is_online?: boolean
  last_seen?: string | null
  dimension?: string | null
}

interface Props {
  players: OfflinePlayerSummary[]
  onInspect: (identifier: string) => void
  canBan?: boolean
  canOp?: boolean
  canWhitelist?: boolean
  opNameSet?: Set<string>
  onBan?: (name: string) => void
  onOp?: (name: string) => void
  onDeop?: (name: string) => void
  onWhitelistAdd?: (name: string) => void
}

/**
 * EN: Insert optional line-break opportunities (<wbr>) right after hyphens and colons so UUIDs wrap cleanly on narrow screens.
 * JA: 狭小画面でも UUID 等が不自然な位置で途切れないよう、ハイフン (-) およびコロン (:) の直後にのみ改行可能ポイント (<wbr>) を挿入する。
 */
function renderBreakableIdentifier(value: string): React.ReactNode {
  const tokens = value.split(/([-:])/)
  return tokens.map((part, idx) =>
    part === '-' || part === ':' ? (
      <React.Fragment key={idx}>
        {part}
        <wbr />
      </React.Fragment>
    ) : (
      <React.Fragment key={idx}>{part}</React.Fragment>
    ),
  )
}

/**
 * EN: Offline player tab component with mobile-friendly card rows and persistent last-login display.
 * JA: スマホ等の狭小画面でも崩れないレスポンシブカード行と常時表示の最終ログイン日を備えたオフラインタブコンポーネント。
 */
export default function PlayerOfflineTab({
  players,
  onInspect,
  canBan = false,
  canOp = false,
  canWhitelist = false,
  opNameSet,
  onBan,
  onOp,
  onDeop,
  onWhitelistAdd,
}: Props) {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()

  if (players.length === 0) {
    return (
      <div className="text-center py-10 text-gray-400 dark:text-gray-500">
        <UserX size={40} className="mx-auto mb-2 opacity-30" />
        <p>{t('players.no_offline_players')}</p>
      </div>
    )
  }

  return (
    <div className="space-y-2">
      {players.map((p) => {
        const isOp = opNameSet?.has((p.name || '').toLowerCase()) ?? false
        return (
          <div
            key={p.uuid || p.name}
            className="flex flex-col gap-3 rounded-xl border border-pastel-blue/25 bg-pastel-blue/10 px-4 py-3 shadow-sm transition hover:bg-pastel-blue/15 dark:border-dream-border/50 dark:bg-dream-surface dark:hover:bg-dream-bg/60 lg:flex-row lg:items-center lg:justify-between"
          >
            <div className="flex min-w-0 flex-1 items-start gap-3 lg:items-center">
              <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-pastel-blue/30 text-sm font-bold text-pastel-blue dark:bg-pastel-blue/20 dark:text-dream-neon-blue lg:mt-0">
                {(p.name || 'P')[0]?.toUpperCase()}
              </div>
              <div className="min-w-0 flex-1 space-y-0.5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-bold text-gray-700 dark:text-white break-words min-w-0">
                    {p.name}
                  </span>
                  <span className="text-[10px] font-bold px-1.5 py-0.5 rounded-full bg-gray-200 dark:bg-dream-bg text-gray-600 dark:text-gray-300 whitespace-nowrap shrink-0">
                    {t('player_detail.offline')}
                  </span>
                  {p.dimension && (
                    <span className="text-[10px] font-mono font-bold px-1.5 py-0.5 rounded-full bg-pastel-purple/25 text-purple-700 dark:bg-dream-neon-purple/20 dark:text-dream-neon-purple whitespace-nowrap shrink-0">
                      {p.dimension}
                    </span>
                  )}
                </div>
                <p className="text-[11px] sm:text-[10px] font-mono text-gray-400 dark:text-gray-400 leading-relaxed break-words">
                  {renderBreakableIdentifier(p.uuid || t('players.unknown_uuid'))}
                </p>
              </div>
            </div>

            <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-t border-pastel-blue/20 pt-2 dark:border-dream-border/40 lg:justify-end lg:border-t-0 lg:pt-0">
              {p.last_seen && (
                <span className="inline-flex items-center gap-1 text-[11px] font-medium text-gray-500 dark:text-gray-400 whitespace-nowrap">
                  <Clock size={12} className="text-pastel-blue dark:text-dream-neon-blue shrink-0" />
                  <span>
                    {t('player_detail.last_seen')}:{' '}
                    {formatDateTZ(p.last_seen, {
                      year: 'numeric',
                      month: '2-digit',
                      day: '2-digit',
                      hour: undefined,
                      minute: undefined,
                      second: undefined,
                    })}
                  </span>
                </span>
              )}
              <button
                type="button"
                onClick={() => onInspect(p.uuid || p.name)}
                className="btn-puffy px-3! py-1.5! rounded-xl! text-xs font-bold text-gray-700! dark:text-white! inline-flex items-center gap-1 whitespace-nowrap shrink-0"
              >
                <Eye size={12} className="shrink-0" />
                <span>{t('player_detail.inspect_btn')}</span>
              </button>
              {canWhitelist && onWhitelistAdd && p.name && (
                <button
                  type="button"
                  onClick={() => onWhitelistAdd(p.name)}
                  className="shrink-0 whitespace-nowrap rounded-xl bg-pastel-yellow/40 px-2.5 py-1.5 text-xs font-bold text-amber-800 shadow-sm transition hover:bg-pastel-yellow/60 dark:bg-amber-900/35 dark:text-amber-200"
                >
                  + {t('players.whitelist')}
                </button>
              )}
              {canOp && p.name && (isOp ? onDeop : onOp) && (
                <button
                  type="button"
                  onClick={() => (isOp ? onDeop?.(p.name) : onOp?.(p.name))}
                  className={`shrink-0 whitespace-nowrap rounded-xl px-2.5 py-1.5 text-xs font-bold shadow-sm transition ${
                    isOp
                      ? 'bg-red-100 text-red-700 hover:bg-red-200 dark:bg-red-900/40 dark:text-red-300'
                      : 'bg-blue-100 text-blue-700 hover:bg-blue-200 dark:bg-blue-900/40 dark:text-blue-300'
                  }`}
                >
                  {isOp ? t('players.deop') : t('players.op')}
                </button>
              )}
              {canBan && onBan && p.name && (
                <button
                  type="button"
                  onClick={() => onBan(p.name)}
                  className="shrink-0 whitespace-nowrap rounded-xl bg-red-100 px-2.5 py-1.5 text-xs font-bold text-red-700 shadow-sm transition hover:bg-red-200 dark:bg-red-900/40 dark:text-red-300"
                >
                  {t('players.ban_btn')}
                </button>
              )}
            </div>
          </div>
        )
      })}
    </div>
  )
}
