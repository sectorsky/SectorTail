'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Operators of the server. Java servers also show the operator level, Bedrock servers have a single level.
 * JA: サーバーの管理者 (OP) の一覧。Java 版では権限のレベルも扱い、統合版ではレベルがない。
 */
import { useState } from 'react'
import { ShieldOff } from 'lucide-react'
import PlayerAddForm from '@/components/player/PlayerAddForm'
import PlayerRow, { PlayerBadge } from '@/components/player/PlayerRow'
import { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import type { OpEntry } from '@/hooks/usePlayerManagement'
import { cn } from '@/lib/utils'

const OP_LEVELS = [1, 2, 3, 4] as const

interface PlayerOpsTabProps {
  ops: OpEntry[]
  canOp: boolean
  isBedrock: boolean
  suggestions: string[]
  onGrant: (name: string, level?: number) => void
  onUpdateLevel: (name: string, level: number) => Promise<void>
  onRevoke: (name: string) => void
}

export default function PlayerOpsTab({ ops, canOp, isBedrock, suggestions, onGrant, onUpdateLevel, onRevoke }: PlayerOpsTabProps) {
  const { t } = useI18n()
  const [level, setLevel] = useState(4)
  const levelOptions = OP_LEVELS.map((item) => <option key={item} value={item}>{t(`players.op_level_${item}`)}</option>)

  return (
    <div className="space-y-4">
      <p className="text-sm text-gray-600 dark:text-gray-300">{t(isBedrock ? 'players.op_bedrock_xuid_help' : 'players.op_level_help')}</p>
      {canOp && (
        <PlayerAddForm label={t('players.grant_op')} suggestions={suggestions} onAdd={(name) => onGrant(name, isBedrock ? undefined : level)}>
          {!isBedrock && (
            <select value={level} onChange={(event) => setLevel(Number(event.target.value))} aria-label={t('players.op_level_label')} className={cn(INPUT_CLASS, 'w-full sm:w-auto')}>{levelOptions}</select>
          )}
        </PlayerAddForm>
      )}
      {ops.length === 0 ? (
        <p className="py-8 text-center text-sm font-semibold text-gray-600 dark:text-gray-300">{t('players.ops_empty')}</p>
      ) : (
        <ul className="space-y-2.5">
          {ops.map((entry, index) => {
            const name = entry.name || entry.xuid || entry.uuid || ''
            const id = entry.xuid ? `XUID: ${entry.xuid}` : entry.uuid
            const editable = canOp && !isBedrock && Boolean(entry.name)
            return (
              <PlayerRow
                key={entry.uuid || entry.xuid || entry.name || index}
                name={name}
                badges={!editable && typeof entry.level === 'number' && <PlayerBadge>{t(`players.op_level_${entry.level}`)}</PlayerBadge>}
                detail={id && <span className="font-mono text-xs">{id}</span>}
                action={editable && (
                  <select value={entry.level ?? 4} onChange={(event) => void onUpdateLevel(entry.name as string, Number(event.target.value))} aria-label={`${name}: ${t('players.op_level_label')}`} className={cn(INPUT_CLASS, 'w-auto text-sm')}>{levelOptions}</select>
                )}
                menu={[{ key: 'deop', label: t('players.deop'), icon: ShieldOff, danger: true, onSelect: () => onRevoke(name), hidden: !canOp || !name }]}
              />
            )
          })}
        </ul>
      )}
    </div>
  )
}
