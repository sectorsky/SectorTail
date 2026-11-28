'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tag selector filtering servers by categorized server types, runtime statuses, and custom tags.
 * JA: サーバー種別、稼働ステータス、およびカスタムタグにより対象サーバーを絞り込むタグセレクター。
 */

import { useMemo, useState } from 'react'

import type { ServerTagGroups } from './useExecutionCandidates'

interface Props {
  value: string[]
  /**
   * EN: Flat list of all available tag candidates for fallback matching.
   * JA: フォールバック照合用の利用可能な全タグ候補のフラット配列。
   */
  candidates: string[]
  /**
   * EN: Grouped tag candidates organized by type, status, and custom tags.
   * JA: 種別、ステータス、およびカスタムタグに分類された候補オブジェクト。
   */
  groups?: ServerTagGroups
  /**
   * EN: Localized section headers for each tag group.
   * JA: 各タググループの見出し多言語化ラベル。
   */
  groupLabels?: {
    type: string
    status: string
    custom: string
    saved: string
  }
  placeholder?: string
  onChange: (next: string[]) => void
  emptyHint?: string
}

const CHIP_BASE =
  'rounded-xl border px-2 py-1 text-xs font-bold transition select-none cursor-pointer break-all max-w-full'
const CHIP_ON =
  'border-pastel-pink bg-pastel-pink/30 text-gray-800 dark:bg-pastel-pink/40'
const CHIP_OFF =
  'border-pastel-blue/30 bg-white/70 text-gray-500 dark:border-dream-border dark:bg-dream-bg/60 dark:text-gray-300'

const INPUT_CLS =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-1.5 text-xs text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

interface GroupRow {
  key: 'type' | 'status' | 'custom' | 'saved'
  label: string
  tags: string[]
}

export default function TagSelector({
  value,
  candidates,
  groups,
  groupLabels,
  placeholder,
  emptyHint,
  onChange,
}: Props) {
  const [draft, setDraft] = useState<string>(value.join(', '))
  const selected = useMemo(() => new Set(value || []), [value])

  const toggle = (tag: string) => {
    const cur = new Set(selected)
    if (cur.has(tag)) cur.delete(tag)
    else cur.add(tag)
    const next = Array.from(cur)
    onChange(next)
    setDraft(next.join(', '))
  }

  const commitFreeInput = (raw: string) => {
    const list = raw
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean)
    onChange(Array.from(new Set(list)))
  }

  // 候補が一つも無いとき: 自由入力にフォールバック。
  const hasAnyCandidate =
    (candidates && candidates.length > 0) ||
    (groups &&
      (groups.typeTags.length > 0 ||
        groups.statusTags.length > 0 ||
        groups.customTags.length > 0))

  // 表示用のグループを組み立てる。
  const rows: GroupRow[] = useMemo(() => {
    const labels = groupLabels || {
      type: 'Type',
      status: 'Status',
      custom: 'Custom',
      saved: 'Saved',
    }
    const out: GroupRow[] = []
    if (groups) {
      if (groups.typeTags.length) out.push({ key: 'type', label: labels.type, tags: groups.typeTags })
      if (groups.statusTags.length) out.push({ key: 'status', label: labels.status, tags: groups.statusTags })
      if (groups.customTags.length) out.push({ key: 'custom', label: labels.custom, tags: groups.customTags })
    } else if (candidates?.length) {
      // EN: Aggregate flat tag lists under the Type heading when category groups are omitted.
      // JA: 分類情報が未指定の場合は全候補を「種別」見出し配下にまとめる。
      out.push({ key: 'type', label: labels.type, tags: candidates })
    }

    // 「現在選択されているが候補に無い」値 (保存済みカスタム値など) を末尾に残す
    const knownSet = new Set(out.flatMap((g) => g.tags))
    const savedOnly = (value || []).filter((v) => !knownSet.has(v))
    if (savedOnly.length) {
      out.push({ key: 'saved', label: labels.saved, tags: savedOnly })
    }
    return out
  }, [groups, candidates, groupLabels, value])

  if (!hasAnyCandidate && rows.length === 0) {
    return (
      <div className="space-y-1">
        <input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onBlur={(e) => commitFreeInput(e.target.value)}
          className={INPUT_CLS}
          placeholder={placeholder || ''}
        />
        {emptyHint && (
          <p className="text-[11px] text-gray-400 break-words">{emptyHint}</p>
        )}
      </div>
    )
  }

  return (
    <div className="space-y-2 max-w-full">
      {rows.map((row) => (
        <div key={row.key} className="min-w-0">
          <div className="mb-1 text-[11px] font-bold uppercase tracking-wide text-gray-400 dark:text-gray-500">
            {row.label}
          </div>
          <div className="flex max-w-full flex-wrap gap-1.5">
            {row.tags.map((tag) => {
              const on = selected.has(tag)
              return (
                <button
                  key={`${row.key}-${tag}`}
                  type="button"
                  onClick={() => toggle(tag)}
                  className={`${CHIP_BASE} ${on ? CHIP_ON : CHIP_OFF}`}
                >
                  {tag}
                </button>
              )
            })}
          </div>
        </div>
      ))}
    </div>
  )
}
