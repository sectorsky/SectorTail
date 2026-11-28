'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unified searchable and grouped permission picker supporting single-select and multi-select modes.
 * JA: 検索・カテゴリ別一括選択・内部キー表示切替に対応した単一／複数選択共通パーミッションピッカー。
 */
import { useMemo, useState } from 'react'
import { Search, Server, SlidersHorizontal, Code2 } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { isServerScopedPermission } from '@/lib/permissions'
import type { Permission } from '@/types'

/**
 * EN: Resolve human-friendly localized permission label falling back to DB description or raw key.
 * JA: `perm_desc.*` の翻訳名を解決し、未登録時は説明または生の権限キーへフォールバック。
 */
export function getPermissionLabel(
  key: string,
  description: string | undefined | null,
  t: (k: string) => string,
): string {
  const translated = t(`perm_desc.${key}`)
  if (translated !== `perm_desc.${key}`) return translated
  return description || key
}

interface PermissionPickerProps {
  permissions: Permission[]
  mode: 'multi' | 'single'
  selectedKeys?: Set<string>
  onToggle?: (key: string) => void
  onBulkChange?: (keys: string[], checked: boolean) => void
  selectedKey?: string
  onSelect?: (key: string) => void
  disabled?: boolean
  forceAllChecked?: boolean
  maxHeightClass?: string
}

/**
 * EN: Renders categorized permission items separated into server-scoped and general sections.
 * JA: サーバー関連権限とその他全般権限を分離した検索可能なパーミッション一覧を描画。
 */
export default function PermissionPicker({
  permissions,
  mode,
  selectedKeys,
  onToggle,
  onBulkChange,
  selectedKey = '',
  onSelect,
  disabled = false,
  forceAllChecked = false,
  maxHeightClass = 'max-h-[340px]',
}: PermissionPickerProps) {
  const { t } = useI18n()
  const [query, setQuery] = useState('')
  const [showRawKeys, setShowRawKeys] = useState(false)

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    if (!q) return permissions
    return permissions.filter(p => {
      const label = getPermissionLabel(p.key, p.description, t).toLowerCase()
      return label.includes(q) || p.key.toLowerCase().includes(q)
    })
  }, [permissions, query, t])

  const grouped = useMemo(() => {
    const serverGroups: Record<string, Permission[]> = {}
    const otherGroups: Record<string, Permission[]> = {}
    for (const p of filtered) {
      const resource = p.key.split('.')[0] || 'other'
      const target = isServerScopedPermission(p.key) ? serverGroups : otherGroups
      if (!target[resource]) target[resource] = []
      target[resource].push(p)
    }
    const sortEntries = (g: Record<string, Permission[]>) =>
      Object.entries(g).sort((a, b) => a[0].localeCompare(b[0]))
    return { server: sortEntries(serverGroups), other: sortEntries(otherGroups) }
  }, [filtered])

  const isDisabled = disabled || forceAllChecked

  const renderSection = (
    groups: [string, Permission[]][],
    titleKey: string,
    hintKey: string,
    icon: 'server' | 'general',
  ) => (
    <div className="border border-pastel-blue/20 dark:border-dream-border rounded-2xl p-3 space-y-3 bg-white/50 dark:bg-dream-bg/40">
      <div>
        <p className="text-xs font-black text-gray-600 dark:text-gray-300 flex items-center gap-1.5">
          {icon === 'server' ? <Server size={13} /> : <SlidersHorizontal size={13} />}
          {t(titleKey)}
        </p>
        <p className="text-[11px] text-gray-400 leading-tight mt-0.5">{t(hintKey)}</p>
      </div>

      {groups.length === 0 ? (
        <p className="text-xs text-gray-400">{t('roles.no_permissions')}</p>
      ) : (
        groups.map(([resource, perms]) => {
          const groupTitle = t(`roles.resource_group.${resource}`)
          const displayGroup = groupTitle !== `roles.resource_group.${resource}` ? groupTitle : resource
          const keysInGroup = perms.map(p => p.key)
          const allSelected =
            mode === 'multi' && keysInGroup.every(k => forceAllChecked || Boolean(selectedKeys?.has(k)))

          return (
            <div key={resource} className="space-y-1">
              <div className="flex items-center justify-between gap-2">
                <p className="text-[11px] font-black text-gray-400 uppercase tracking-wider">
                  {displayGroup}
                </p>
                {mode === 'multi' && !isDisabled && onBulkChange && perms.length > 1 && (
                  <button
                    type="button"
                    onClick={() => onBulkChange(keysInGroup, !allSelected)}
                    className="text-[10px] font-black text-blue-500 dark:text-dream-neon-blue hover:underline"
                  >
                    {allSelected ? t('rbac.clear_group') : t('rbac.select_all_group')}
                  </button>
                )}
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-1">
                {perms.map(p => {
                  const shown = getPermissionLabel(p.key, p.description, t)
                  const checked =
                    mode === 'multi'
                      ? forceAllChecked || Boolean(selectedKeys?.has(p.key))
                      : selectedKey === p.key

                  return (
                    <label
                      key={p.key}
                      title={p.key}
                      className={`flex items-start gap-2 py-1.5 px-2 rounded-xl transition-colors ${
                        isDisabled
                          ? 'opacity-60 cursor-not-allowed'
                          : checked
                            ? 'bg-pastel-blue/20 dark:bg-dream-surface cursor-pointer'
                            : 'hover:bg-pastel-blue/10 dark:hover:bg-dream-surface/70 cursor-pointer'
                      }`}
                    >
                      <input
                        type={mode === 'multi' ? 'checkbox' : 'radio'}
                        name={mode === 'single' ? 'permission-picker-single' : undefined}
                        checked={checked}
                        onChange={() => {
                          if (isDisabled) return
                          if (mode === 'multi') onToggle?.(p.key)
                          else onSelect?.(p.key)
                        }}
                        disabled={isDisabled}
                        className="mt-0.5 flex-shrink-0"
                      />
                      <div className="flex-1 min-w-0">
                        <p className="text-xs font-bold text-gray-700 dark:text-gray-200 break-words leading-snug">
                          {shown}
                        </p>
                        {showRawKeys && (
                          <p className="text-[10px] font-mono text-gray-400 dark:text-gray-400 truncate mt-0.5">
                            {p.key}
                          </p>
                        )}
                      </div>
                    </label>
                  )
                })}
              </div>
            </div>
          )
        })
      )}
    </div>
  )

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative flex-1 min-w-[180px]">
          <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            type="text"
            value={query}
            onChange={e => setQuery(e.target.value)}
            placeholder={t('rbac.search_permissions')}
            className="w-full pl-8 pr-3 py-1.5 rounded-xl border border-pastel-blue/40 dark:border-dream-border bg-white dark:bg-dream-surface text-xs font-semibold text-gray-700 dark:text-white focus:outline-none"
          />
        </div>
        <button
          type="button"
          onClick={() => setShowRawKeys(prev => !prev)}
          aria-pressed={showRawKeys}
          className={`inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-[11px] font-bold border transition-colors ${
            showRawKeys
              ? 'border-pastel-pink/60 bg-pastel-pink/20 text-gray-800 dark:text-white'
              : 'border-pastel-blue/30 dark:border-dream-border bg-white/80 dark:bg-dream-surface text-gray-500 dark:text-gray-300'
          }`}
        >
          <Code2 size={12} />
          <span>{t('rbac.show_raw_keys')}</span>
        </button>
      </div>

      {filtered.length === 0 ? (
        <p className="text-xs text-gray-400 py-4 text-center">{t('rbac.no_matching_permissions')}</p>
      ) : (
        <div className={`space-y-3 ${maxHeightClass} overflow-y-auto pr-1`}>
          {renderSection(grouped.server, 'roles.permissions_server_section', 'roles.permissions_server_section_hint', 'server')}
          {renderSection(grouped.other, 'roles.permissions_general_section', 'roles.permissions_general_section_hint', 'general')}
        </div>
      )}
    </div>
  )
}
