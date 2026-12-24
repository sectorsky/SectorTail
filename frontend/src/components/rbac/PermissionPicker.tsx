'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Chooses any number of permissions. They are grouped by area, and each group shows how many of its entries are on,
 *     so a role can be reviewed without opening every group.
 * JA: 権限をいくつでも選ぶ部品。分野ごとにまとめ、選ばれている数を見出しに出すことで、すべて開かなくても
 *     ロールの内容を把握できるようにする。
 */
import { useMemo, useState } from 'react'
import { ChevronDown, Search } from 'lucide-react'
import { getPermissionLabel } from '@/components/rbac/permissionLabel'
import { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import { isServerScopedPermission } from '@/lib/permissions'
import { cn, translateKeySafe } from '@/lib/utils'
import type { Permission } from '@/types'

interface PermissionPickerProps {
  permissions: Permission[]
  selected: ReadonlySet<string>
  onChange: (keys: string[], checked: boolean) => void
  /** EN: Every permission is on and cannot be changed. JA: すべてオンのまま変更できない状態。 */
  allLocked?: boolean
}

interface PermissionGroup {
  key: string
  label: string
  items: Permission[]
}

export default function PermissionPicker({ permissions, selected, onChange, allLocked = false }: PermissionPickerProps) {
  const { t } = useI18n()
  const [query, setQuery] = useState('')
  const [showKeys, setShowKeys] = useState(false)
  const [opened, setOpened] = useState<Record<string, boolean>>({})
  const words = query.trim().toLowerCase()

  const sections = useMemo(() => {
    const groups = new Map<string, PermissionGroup & { server: boolean }>()
    for (const item of permissions) {
      const label = getPermissionLabel(item.key, item.description, t)
      if (words && !`${label} ${item.key}`.toLowerCase().includes(words)) continue
      const resource = item.key.split('.')[0] || 'other'
      const server = isServerScopedPermission(item.key)
      const key = `${server}-${resource}`
      const group = groups.get(key) ?? { key, server, label: translateKeySafe(t, `roles.resource_group.${resource}`, resource), items: [] }
      group.items.push(item)
      groups.set(key, group)
    }
    const all = [...groups.values()].sort((a, b) => a.key.localeCompare(b.key))
    return [
      { key: 'server', groups: all.filter((group) => group.server) },
      { key: 'general', groups: all.filter((group) => !group.server) },
    ].filter((section) => section.groups.length > 0)
  }, [permissions, t, words])

  const isOn = (key: string) => allLocked || selected.has(key)

  return (
    <div className="space-y-4">
      <div className="relative">
        <Search size={17} aria-hidden="true" className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-500 dark:text-gray-300" />
        <input type="search" value={query} onChange={(event) => setQuery(event.target.value)} aria-label={t('rbac.search_permissions')} placeholder={t('rbac.search_permissions')} className={cn(INPUT_CLASS, 'pl-10')} />
      </div>
      {sections.length === 0 && <p className="py-3 text-center text-sm text-gray-600 dark:text-gray-300">{t('rbac.no_matching_permissions')}</p>}
      {sections.map((section) => (
        <section key={section.key} className="space-y-2">
          <div>
            <h4 className="text-sm font-extrabold text-gray-800 dark:text-white">{t(`roles.permissions_${section.key}_section`)}</h4>
            <p className="text-sm text-gray-600 dark:text-gray-300">{t(`roles.permissions_${section.key}_section_hint`)}</p>
          </div>
          {section.groups.map((group) => {
            const on = group.items.filter((item) => isOn(item.key)).length
            const open = Boolean(words) || (opened[group.key] ?? false)
            return (
              <div key={group.key} className="rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border">
                <button type="button" aria-expanded={open} onClick={() => setOpened((current) => ({ ...current, [group.key]: !open }))} className="flex min-h-12 w-full items-center gap-3 rounded-2xl px-4 text-left">
                  <span className="min-w-0 flex-1 text-sm font-bold text-gray-800 dark:text-white">{group.label}</span>
                  <span className={cn('shrink-0 rounded-full px-2.5 py-0.5 text-xs font-bold tabular-nums', on > 0 ? 'bg-pastel-blue/40 text-ink dark:bg-dream-neon-blue/25 dark:text-dream-neon-blue' : 'text-gray-600 dark:text-gray-300')}>
                    {t('rbac.selected_count', { count: on, total: group.items.length })}
                  </span>
                  <ChevronDown size={17} aria-hidden="true" className={cn('shrink-0 transition-transform', open && 'rotate-180')} />
                </button>
                {open && (
                  <div className="space-y-1 px-2 pb-2">
                    {!allLocked && group.items.length > 1 && (
                      <button type="button" onClick={() => onChange(group.items.map((item) => item.key), on < group.items.length)} className="min-h-9 rounded-xl px-2 text-sm font-bold text-blue-600 underline-offset-4 hover:underline dark:text-dream-neon-blue">
                        {t(on < group.items.length ? 'rbac.select_all_group' : 'rbac.clear_group')}
                      </button>
                    )}
                    {group.items.map((item) => (
                      <label key={item.key} className={cn('flex min-h-11 items-center gap-3 rounded-xl px-2 py-1.5', allLocked ? 'cursor-not-allowed opacity-70' : 'cursor-pointer hover:bg-pastel-blue/15 dark:hover:bg-dream-border/40')}>
                        <input type="checkbox" checked={isOn(item.key)} disabled={allLocked} onChange={(event) => onChange([item.key], event.target.checked)} className="h-5 w-5 shrink-0 accent-blue-500" />
                        <span className="min-w-0 text-sm text-gray-800 dark:text-gray-100">
                          {getPermissionLabel(item.key, item.description, t)}
                          {showKeys && <span className="block break-all font-mono text-xs text-gray-600 dark:text-gray-300">{item.key}</span>}
                        </span>
                      </label>
                    ))}
                  </div>
                )}
              </div>
            )
          })}
        </section>
      ))}
      <label className="flex min-h-11 cursor-pointer items-center gap-3 text-sm text-gray-600 dark:text-gray-300">
        <input type="checkbox" checked={showKeys} onChange={(event) => setShowKeys(event.target.checked)} className="h-5 w-5 shrink-0 accent-blue-500" />
        {t('rbac.show_raw_keys')}
      </label>
    </div>
  )
}
