/**
 * 排他グループ選択 UI。
 * - 既存プロファイルから集めた候補をプルダウンで選択
 * - 「未指定」で空にできる
 * - 「+ 新しいグループ名」で自由入力にフォールバック
 *
 * バックエンドの scheduler_service._check_global_execution は、
 * 同名 exclusive_group を宣言した別プロファイルが実行中だと当該プロファイルを
 * スキップする。つまり「同時に走らせたくないプロファイル群」を 1 つの名前で
 * くくる仕組み。UI でも同じ名前の集合をプルダウンに出すことで、何を選べば
 * よいかが判別できるようにする。
 */
'use client'
import { useMemo, useState } from 'react'

interface Props {
  value: string
  candidates: string[]
  onChange: (next: string) => void
  /** 自由入力モード時の placeholder。 */
  placeholder?: string
  /** 「未指定」選択肢のラベル。 */
  noneLabel: string
  /** 「新しいグループ名」選択肢のラベル。 */
  customLabel: string
}

const SENTINEL_NONE = '__none__'
const SENTINEL_CUSTOM = '__custom__'

const SELECT_CLS =
  'w-full min-w-0 rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-1.5 text-xs text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

export default function ExclusiveGroupPicker({
  value,
  candidates,
  onChange,
  placeholder,
  noneLabel,
  customLabel,
}: Props) {
  // 表示用に既存候補に value を merge した一覧
  const merged = useMemo(() => {
    const set = new Set(candidates || [])
    if (value) set.add(value)
    return Array.from(set).sort()
  }, [candidates, value])

  const isCustom = value !== '' && !merged.includes(value)
  const [customMode, setCustomMode] = useState<boolean>(isCustom)

  const handleSelect = (raw: string) => {
    if (raw === SENTINEL_NONE) {
      setCustomMode(false)
      onChange('')
      return
    }
    if (raw === SENTINEL_CUSTOM) {
      setCustomMode(true)
      onChange('')
      return
    }
    setCustomMode(false)
    onChange(raw)
  }

  return (
    <div className="space-y-1.5">
      <select
        value={customMode ? SENTINEL_CUSTOM : (value === '' ? SENTINEL_NONE : value)}
        onChange={(e) => handleSelect(e.target.value)}
        className={SELECT_CLS}
      >
        <option value={SENTINEL_NONE}>{noneLabel}</option>
        {merged.map((g) => (
          <option key={g} value={g}>
            {g}
          </option>
        ))}
        <option value={SENTINEL_CUSTOM}>{customLabel}</option>
      </select>
      {customMode && (
        <input
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder={placeholder || ''}
          className={SELECT_CLS}
        />
      )}
    </div>
  )
}
