'use client'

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
}

interface Props {
  /**
   * EN: List of offline player records to display.
   * JA: 表示対象のオフラインプレイヤー配列。
   */
  players: OfflinePlayerSummary[]
  /**
   * EN: Callback invoked with the player UUID or username when opening inventory inspection.
   * JA: 詳細確認ボタン押下時にプレイヤー UUID または名前を渡すコールバック。
   */
  onInspect: (identifier: string) => void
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
export default function PlayerOfflineTab({ players, onInspect }: Props) {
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
      {players.map((p) => (
        <div
          key={p.uuid || p.name}
          className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 px-4 py-3 bg-pastel-blue/10 dark:bg-dream-surface rounded-xl border border-pastel-blue/25 dark:border-dream-border/50 shadow-sm"
        >
          {/* EN: Avatar, name, offline badge, and breakable UUID column / JA: アバター・ユーザー名・バッジ・自然改行対応 UUID 列 */}
          <div className="flex items-start sm:items-center gap-3 min-w-0 flex-1">
            <div className="w-8 h-8 bg-pastel-blue/30 dark:bg-pastel-blue/20 rounded-xl flex items-center justify-center text-pastel-blue dark:text-dream-neon-blue font-bold text-sm shrink-0 mt-0.5 sm:mt-0">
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
              </div>
              <p className="text-[11px] sm:text-[10px] font-mono text-gray-400 dark:text-gray-400 leading-relaxed break-words">
                {renderBreakableIdentifier(p.uuid || t('players.unknown_uuid'))}
              </p>
            </div>
          </div>

          {/* EN: Last-seen date (always visible across screen sizes) and compact single-line inspect button / JA: 全画面幅で表示される最終ログイン日と縦伸び防止の詳細確認ボタン */}
          <div className="flex flex-wrap items-center justify-between sm:justify-end gap-2.5 pt-2 sm:pt-0 border-t border-pastel-blue/20 dark:border-dream-border/40 sm:border-t-0 shrink-0">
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
              className="btn-puffy px-3! py-1.5! rounded-xl! text-xs font-bold text-gray-700! dark:text-white! inline-flex items-center gap-1 whitespace-nowrap shrink-0 ml-auto sm:ml-0"
            >
              <Eye size={12} className="shrink-0" />
              <span>{t('player_detail.inspect_btn')}</span>
            </button>
          </div>
        </div>
      ))}
    </div>
  )
}
