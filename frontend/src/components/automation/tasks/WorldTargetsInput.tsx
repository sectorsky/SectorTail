'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Checkbox list of dimensions and additional worlds that a world reset erases.
 * JA: ワールドリセットで消去する次元と追加ワールドを選ぶチェックボックス一覧。
 */

import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import { translateI18nText } from '@/lib/utils'

import type { WorldResetTargetsState } from './useWorldResetTargets'

const MAIN_TARGETS = ['overworld', 'nether', 'the_end'] as const

interface Props {
  value: unknown
  info: WorldResetTargetsState | null
  onChange: (value: string[]) => void
  disabled?: boolean
}

export default function WorldTargetsInput({ value, info, onChange, disabled }: Props) {
  const { t } = useI18n()
  const selected = Array.isArray(value) ? value.map(String) : []
  const known = info?.targets ?? []
  const extras = known.filter((target) => target.kind !== 'main')
  // EN: Keep vanished worlds visible so that a stale selection can be noticed and removed.
  // JA: 見つからなくなったワールドも表示し、古い選択に気付いて外せるようにする。
  const missing =
    info?.status === 'ready'
      ? selected.filter((id) => !MAIN_TARGETS.some((main) => main === id) && !extras.some((target) => target.id === id))
      : []

  const toggle = (id: string) =>
    onChange(selected.includes(id) ? selected.filter((item) => item !== id) : [...selected, id])

  const option = (id: string, label: string, unclear = false) => (
    <label
      key={id}
      className="flex min-w-0 items-center gap-2 rounded-2xl border border-pastel-blue/30 bg-white/70 px-3 py-2 text-xs text-gray-600 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
    >
      <input
        type="checkbox"
        checked={selected.includes(id)}
        onChange={() => toggle(id)}
        disabled={disabled}
        className="h-4 w-4 shrink-0 accent-pink-500 disabled:cursor-not-allowed disabled:opacity-50"
      />
      <span className="min-w-0 break-words">
        {unclear ? t('automation.world_reset.ambiguous_target', { name: label }) : label}
      </span>
    </label>
  )

  return (
    <div className="space-y-2">
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
        {MAIN_TARGETS.map((id) =>
          option(id, t(`world_manager.${id}`), known.some((target) => target.id === id && target.ambiguous)),
        )}
      </div>
      {info?.status === 'loading' && <LoadingSpinner className="py-2" />}
      {info?.status === 'no_server' && (
        <p className="text-[11px] text-gray-500 dark:text-gray-400">{t('automation.world_reset.select_server')}</p>
      )}
      {info?.status === 'error' && (
        <p className="text-[11px] text-red-500 dark:text-red-300">{t('automation.world_reset.load_error')}</p>
      )}
      {info?.problem && (
        <p className="text-[11px] text-red-500 dark:text-red-300">{translateI18nText(info.problem, t)}</p>
      )}
      {extras.length + missing.length > 0 && (
        <fieldset className="space-y-1.5">
          <legend className="text-[11px] font-bold text-gray-500 dark:text-gray-300">
            {t('automation.world_reset.extra_worlds')}
          </legend>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            {extras.map((target) => option(target.id, target.label))}
            {missing.map((id) => option(id, t('automation.world_reset.missing_target', { name: id.replace(/^(world|dim):/, '') })))}
          </div>
        </fieldset>
      )}
    </div>
  )
}
