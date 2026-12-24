'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Composes one individual permission: what, allow or deny, on which server, and until when.
 * JA: 個別の権限を 1 件作るフォーム。対象の権限、許可か禁止か、どのサーバーか、いつまでかを決める。
 */
import { useMemo, useState } from 'react'
import { ChevronDown } from 'lucide-react'
import type { GrantDraft, ServerOption } from '@/components/rbac/grantTypes'
import { getPermissionLabel } from '@/components/rbac/permissionLabel'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SearchPickerDialog from '@/components/ui/SearchPickerDialog'
import SegmentedTabs from '@/components/ui/SegmentedTabs'
import { useI18n } from '@/contexts/I18nContext'
import { isServerScopedPermission } from '@/lib/permissions'
import { cn, translateKeySafe } from '@/lib/utils'
import type { Permission } from '@/types'

interface GrantFormProps {
  permissions: Permission[]
  servers: ServerOption[]
  onAdd: (draft: GrantDraft) => void
  onCancel: () => void
}

export default function GrantForm({ permissions, servers, onAdd, onCancel }: GrantFormProps) {
  const { t } = useI18n()
  const [picking, setPicking] = useState(false)
  const [key, setKey] = useState('')
  const [effect, setEffect] = useState<GrantDraft['effect']>('allow')
  const [serverId, setServerId] = useState('')
  const [expiresAt, setExpiresAt] = useState('')
  const [reason, setReason] = useState('')
  const chosen = permissions.find((item) => item.key === key)
  const perServer = Boolean(key) && isServerScopedPermission(key)

  const choices = useMemo(() => permissions.map((item) => {
    const resource = item.key.split('.')[0]
    return { key: item.key, label: getPermissionLabel(item.key, item.description, t), detail: translateKeySafe(t, `roles.resource_group.${resource}`, resource) }
  }), [permissions, t])

  const add = () => onAdd({
    permission_key: key,
    effect,
    server_id: perServer && serverId ? serverId : null,
    expires_at: expiresAt ? new Date(expiresAt).toISOString() : null,
    reason,
  })

  return (
    <div className="space-y-4 rounded-2xl border-2 border-pastel-blue/50 bg-white p-4 dark:border-dream-border dark:bg-dream-surface/60">
      <div>
        <p className="mb-1.5 text-sm font-bold text-gray-700 dark:text-gray-100">{t('grants.permission')}</p>
        <button type="button" onClick={() => setPicking(true)} className={cn(INPUT_CLASS, 'flex items-center justify-between gap-2 text-left')}>
          <span className="min-w-0 break-words">{chosen ? getPermissionLabel(chosen.key, chosen.description, t) : t('grants.choose')}</span>
          <ChevronDown size={18} aria-hidden="true" className="shrink-0" />
        </button>
      </div>
      <SegmentedTabs<GrantDraft['effect']>
        label={t('grants.effect')}
        value={effect}
        onChange={setEffect}
        options={[{ key: 'allow', label: t('grants.allow') }, { key: 'deny', label: t('grants.deny') }]}
        className="w-full"
      />
      <p className="text-sm text-gray-600 dark:text-gray-300">{t(`grants.${effect}_hint`)}</p>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t('grants.server')} hint={key && !perServer ? t('grants.server_all_only') : undefined}>
          <select value={perServer ? serverId : ''} onChange={(event) => setServerId(event.target.value)} disabled={!perServer} className={INPUT_CLASS}>
            <option value="">{t('grants.all_servers')}</option>
            {servers.map((server) => <option key={server.id} value={server.id}>{server.display_name || server.name}</option>)}
          </select>
        </Field>
        <Field label={t('grants.expires')} hint={t('grants.expires_hint')}>
          <input type="datetime-local" value={expiresAt} onChange={(event) => setExpiresAt(event.target.value)} className={INPUT_CLASS} />
        </Field>
      </div>
      <Field label={t('grants.reason')} hint={t('grants.reason_hint')}>
        <input value={reason} onChange={(event) => setReason(event.target.value)} className={INPUT_CLASS} />
      </Field>
      <div className="flex flex-wrap gap-2.5">
        <button type="button" onClick={add} disabled={!key} className="btn-puffy min-h-11 px-5 text-sm disabled:opacity-50">{t('grants.add')}</button>
        <button type="button" onClick={onCancel} className="btn-plain min-h-11 px-4 text-sm">{t('common.cancel')}</button>
      </div>
      <SearchPickerDialog
        open={picking}
        onClose={() => setPicking(false)}
        title={t('grants.choose')}
        placeholder={t('rbac.search_permissions')}
        emptyText={t('rbac.no_matching_permissions')}
        items={choices}
        selected={key}
        onSelect={(next) => { setKey(next); setServerId(''); setPicking(false) }}
      />
    </div>
  )
}
