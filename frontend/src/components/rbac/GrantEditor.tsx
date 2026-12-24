'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Individual permissions of one user or group. Changes wait here until the surrounding dialog is saved, and a
 *     removed entry stays visible with an undo until then.
 * JA: 1 人のユーザーまたは 1 つのグループの「個別の権限」。変更は外側のダイアログを保存するまで反映せず、
 *     削除した項目も、それまでは元に戻せる形で残す。
 */
import { useState } from 'react'
import { Plus, Trash2, Undo2 } from 'lucide-react'
import GrantForm from '@/components/rbac/GrantForm'
import type { GrantDraft, PendingGrant, SavedGrant, ServerOption } from '@/components/rbac/grantTypes'
import { getPermissionLabel } from '@/components/rbac/permissionLabel'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { cn } from '@/lib/utils'
import type { Permission } from '@/types'

interface GrantEditorProps {
  permissions: Permission[]
  servers: ServerOption[]
  saved: SavedGrant[]
  pending: PendingGrant[]
  removed: ReadonlySet<string>
  canManage: boolean
  onAdd: (draft: GrantDraft) => void
  onToggleRemoved: (id: string) => void
  onDiscard: (tempId: string) => void
}

const ICON_BUTTON = 'inline-flex min-h-11 min-w-11 shrink-0 items-center justify-center rounded-2xl hover:bg-pastel-blue/20 dark:hover:bg-dream-border/50'

export default function GrantEditor({ permissions, servers, saved, pending, removed, canManage, onAdd, onToggleRemoved, onDiscard }: GrantEditorProps) {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const [adding, setAdding] = useState(false)

  const row = (id: string, grant: Omit<SavedGrant, 'id' | 'is_active'>, state: 'saved' | 'inactive' | 'new' | 'removed') => {
    const server = servers.find((item) => item.id === grant.server_id)
    const where = grant.server_id ? grant.server_name || server?.display_name || server?.name || grant.server_id : t('grants.all_servers')
    const label = getPermissionLabel(grant.permission_key, permissions.find((item) => item.key === grant.permission_key)?.description, t)
    return (
      <li key={id} className="flex items-center gap-2 rounded-2xl bg-pastel-blue/15 py-2 pl-4 pr-1.5 dark:bg-dream-bg/60">
        <div className={cn('min-w-0 flex-1', (state === 'removed' || state === 'inactive') && 'opacity-60')}>
          <p className={cn('break-words text-sm font-bold text-gray-800 dark:text-white', state === 'removed' && 'line-through')} title={grant.permission_key}>
            <span className={grant.effect === 'deny' ? 'text-red-700 dark:text-red-300' : 'text-emerald-700 dark:text-dream-neon-green'}>{t(`grants.${grant.effect}`)}</span>
            {t('grants.separator')}{label}
          </p>
          <p className="text-sm text-gray-600 dark:text-gray-300">
            {[where, grant.expires_at ? t('grants.until', { time: formatDateTZ(grant.expires_at) }) : null, state !== 'saved' && t(`grants.state_${state}`)].filter(Boolean).join(' / ')}
          </p>
        </div>
        {canManage && (
          <button
            type="button"
            aria-label={t(state === 'removed' ? 'grants.undo_remove' : 'grants.remove', { name: label })}
            onClick={() => (state === 'new' ? onDiscard(id) : onToggleRemoved(id))}
            className={ICON_BUTTON}
          >
            {state === 'removed' ? <Undo2 size={18} aria-hidden="true" /> : <Trash2 size={18} aria-hidden="true" />}
          </button>
        )}
      </li>
    )
  }

  return (
    <div className="space-y-3">
      {saved.length + pending.length === 0 ? (
        <p className="text-sm font-semibold text-gray-700 dark:text-gray-200">{t('grants.empty')}</p>
      ) : (
        <ul className="space-y-2">
          {saved.map((grant) => row(grant.id, grant, removed.has(grant.id) ? 'removed' : grant.is_active ? 'saved' : 'inactive'))}
          {pending.map((grant) => row(grant.tempId, grant, 'new'))}
        </ul>
      )}
      {canManage && (adding ? (
        <GrantForm permissions={permissions} servers={servers} onAdd={(draft) => { onAdd(draft); setAdding(false) }} onCancel={() => setAdding(false)} />
      ) : (
        <button type="button" onClick={() => setAdding(true)} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
          <Plus size={17} aria-hidden="true" /> {t('grants.add_btn')}
        </button>
      ))}
    </div>
  )
}
