'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Chooses between every server and a selection of them.
 * JA: すべてのサーバーを対象にするか、選んだサーバーだけにするかを決める部品。
 */
import type { ReactNode } from 'react'
import CheckList from '@/components/ui/CheckList'
import SegmentedTabs from '@/components/ui/SegmentedTabs'
import type { ServerOption } from '@/components/rbac/grantTypes'
import { useI18n } from '@/contexts/I18nContext'

interface ServerScopeFieldProps {
  label: string
  hint?: ReactNode
  servers: ServerOption[]
  all: boolean
  onAllChange: (all: boolean) => void
  selected: ReadonlySet<string>
  onToggle: (id: string) => void
  /** EN: Shown while nothing is selected. JA: 1 台も選んでいないときの注意。 */
  emptyWarning: string
}

export default function ServerScopeField({ label, hint, servers, all, onAllChange, selected, onToggle, emptyWarning }: ServerScopeFieldProps) {
  const { t } = useI18n()
  return (
    <div className="space-y-2">
      <p className="text-sm font-bold text-gray-700 dark:text-gray-100">{label}</p>
      <SegmentedTabs<'all' | 'some'>
        label={label}
        value={all ? 'all' : 'some'}
        onChange={(next) => onAllChange(next === 'all')}
        options={[{ key: 'all', label: t('server_scope.allow_all') }, { key: 'some', label: t('server_scope.selected_only') }]}
        className="w-full"
      />
      {!all && (
        <CheckList
          label={label}
          items={servers.map((server) => ({ id: server.id, label: server.display_name || server.name }))}
          selected={selected}
          onToggle={onToggle}
          emptyText={t('server_scope.no_servers')}
        />
      )}
      {!all && selected.size === 0 && <p role="status" className="text-sm font-bold text-amber-800 dark:text-amber-200">{emptyWarning}</p>}
      {hint && <p className="text-sm text-gray-600 dark:text-gray-300">{hint}</p>}
    </div>
  )
}
