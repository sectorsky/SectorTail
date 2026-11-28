'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Operator management tab displaying configured Java/Bedrock OPs with grant and revoke controls.
 * JA: Java / Bedrock の OP 設定一覧を表示し、OP 付与および解除操作を提供する管理タブコンポーネント。
 */

import { useState } from 'react'
import { Crown } from 'lucide-react'

import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'

export interface OpEntry {
  name?: string
  uuid?: string
  xuid?: string
  level?: number
  permission?: string
  bypassesPlayerLimit?: boolean
}

const OP_LEVELS = [1, 2, 3, 4] as const

interface PlayerOpsTabProps {
  /** EN: Operator list retrieved from /api/players/{serverId}/ops. / JA: API から取得した OP 一覧。 */
  ops: OpEntry[]
  /** EN: Whether the current user holds server.player.op permission. / JA: OP 操作権限を保持しているか。 */
  canOp: boolean
  /** EN: Whether the target server is Bedrock Edition (disables Java OP levels). / JA: Bedrock サーバーかどうか。 */
  isBedrock?: boolean
  /** EN: Handler to grant OP privilege to a named player with optional Java level. / JA: 指定プレイヤーへ OP 権限を付与するコールバック。 */
  onGrantOp: (playerName: string, level?: number) => Promise<void>
  /** EN: Handler to update an existing Java operator's OP level (1-4). / JA: 既存 Java OP の権限レベルを更新するコールバック。 */
  onUpdateLevel?: (playerName: string, level: number) => Promise<void>
  /** EN: Handler to revoke OP privilege from an operator entry. / JA: 指定プレイヤーから OP 権限を解除するコールバック。 */
  onRevokeOp: (playerName: string) => Promise<void>
}

export default function PlayerOpsTab({
  ops,
  canOp,
  isBedrock = false,
  onGrantOp,
  onUpdateLevel,
  onRevokeOp,
}: PlayerOpsTabProps) {
  const { t } = useI18n()
  const [opInput, setOpInput] = useState('')
  const [opLevel, setOpLevel] = useState<number>(4)

  const handleSubmit = async () => {
    const target = opInput.trim()
    if (!target) return
    await onGrantOp(target, isBedrock ? undefined : opLevel)
    setOpInput('')
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2 text-xs font-bold text-gray-500 dark:text-gray-300">
        <span>{isBedrock ? t('players.op_bedrock_mode') : t('players.op_java_mode')}</span>
        <Tooltip
          text={isBedrock ? t('players.op_bedrock_xuid_help') : t('players.op_level_help')}
          ariaLabel={t('players.op_help_aria')}
        />
      </div>

      {canOp && (
        <div className="flex max-w-2xl flex-col gap-2 sm:flex-row">
          <input
            value={opInput}
            onChange={(e) => setOpInput(e.target.value)}
            placeholder={t('players.player_placeholder')}
            className="min-w-0 flex-1 rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2.5 font-semibold focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
          />
          {!isBedrock && (
            <select
              value={opLevel}
              onChange={(e) => setOpLevel(Number(e.target.value))}
              aria-label={t('players.op_level_label')}
              className="rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2.5 text-sm font-bold text-gray-700 focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
            >
              {OP_LEVELS.map((lvl) => (
                <option key={lvl} value={lvl}>
                  {t('players.op_level_option', { level: lvl })}
                </option>
              ))}
            </select>
          )}
          <button
            type="button"
            disabled={!opInput.trim()}
            onClick={handleSubmit}
            className={`btn-puffy shrink-0 whitespace-nowrap rounded-xl! px-4! py-2.5! text-sm font-bold text-gray-700! transition dark:text-white! ${
              !opInput.trim() ? 'cursor-not-allowed opacity-50' : ''
            }`}
          >
            {t('players.grant_op')}
          </button>
        </div>
      )}

      {ops.length === 0 ? (
        <div className="py-8 text-center text-gray-400 dark:text-gray-500">
          <Crown size={36} className="mx-auto mb-2 opacity-30" />
          <p>{t('players.ops_empty')}</p>
        </div>
      ) : (
        <div className="space-y-2">
          {ops.map((entry, idx) => {
            const targetName = entry.name || entry.xuid || entry.uuid || ''
            const currentLevel = typeof entry.level === 'number' ? entry.level : 4
            return (
              <div
                key={`${entry.uuid || entry.xuid || entry.name || idx}`}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-pastel-blue/25 bg-pastel-blue/10 px-4 py-3 shadow-sm transition hover:bg-pastel-blue/15 dark:border-dream-border/50 dark:bg-dream-surface dark:hover:bg-dream-bg/60"
              >
                <div className="min-w-0 flex-1 space-y-0.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="min-w-0 break-words font-bold text-gray-700 dark:text-white">
                      {targetName}
                    </span>
                    {typeof entry.level === 'number' && (
                      <span className="rounded-full bg-pastel-purple/30 px-1.5 py-0.5 text-[10px] font-bold text-purple-700 dark:bg-dream-neon-purple/20 dark:text-dream-neon-purple">
                        Lv.{entry.level}
                      </span>
                    )}
                  </div>
                  {(entry.uuid || entry.xuid) && (
                    <p className="break-all font-mono text-[11px] text-gray-400 dark:text-gray-400">
                      {entry.xuid ? `XUID: ${entry.xuid}` : entry.uuid}
                    </p>
                  )}
                </div>

                <div className="flex shrink-0 items-center gap-2">
                  {canOp && !isBedrock && onUpdateLevel && entry.name && (
                    <select
                      value={currentLevel}
                      onChange={(e) => void onUpdateLevel(entry.name as string, Number(e.target.value))}
                      aria-label={t('players.op_level_label')}
                      className="rounded-xl border border-pastel-purple/40 bg-white px-2.5 py-1 text-xs font-bold text-gray-700 focus:outline-none dark:border-dream-border dark:bg-dream-bg dark:text-white"
                    >
                      {OP_LEVELS.map((lvl) => (
                        <option key={lvl} value={lvl}>Lv.{lvl}</option>
                      ))}
                    </select>
                  )}
                  {canOp && targetName && (
                    <button
                      type="button"
                      onClick={() => onRevokeOp(targetName)}
                      className="shrink-0 whitespace-nowrap rounded-xl bg-red-100 px-3 py-1.5 text-xs font-bold text-red-700 shadow-sm transition hover:bg-red-200 dark:bg-red-900/40 dark:text-red-300 dark:hover:bg-red-900/60"
                    >
                      {t('players.deop')}
                    </button>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
