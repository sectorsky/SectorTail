'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Grant staging form for adding a permission override to a user group.
 * JA: ユーザーグループへ個別権限オーバーライドを追加ステージングするフォーム。
 */
import { useState } from 'react'
import { Plus } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { isServerScopedPermission } from '@/lib/permissions'
import Tooltip from '@/components/Tooltip'
import PermissionPicker from '@/components/rbac/PermissionPicker'
import type { Permission } from '@/types'

/**
 * EN: Staged pending permission grant queued for batch saving.
 * JA: 保存前に「付与」ボタンで積み上げる保留中の個別権限エントリ。
 */
export interface PendingGroupGrant {
  tempId: string
  permission_key: string
  effect: 'allow' | 'deny'
  server_id: string | null
  expires_at: string | null
  reason: string
}

interface ServerOption {
  id: string
  name: string
  display_name?: string
}

interface GroupGrantFormProps {
  permMaster: Permission[]
  servers: ServerOption[]
  submitting: boolean
  onStageAdd: (grant: Omit<PendingGroupGrant, 'tempId'>) => void
}

const INPUT_SM_CLS =
  'w-full px-3 py-2 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border ' +
  'dark:bg-dream-surface dark:text-white text-sm font-semibold focus:outline-none disabled:opacity-50'

/**
 * EN: Renders searchable single-select PermissionPicker and scope/expiry controls for group grants.
 * JA: 検索可能な単一選択 PermissionPicker とサーバースコープ・期限設定フォームを描画。
 */
export default function GroupGrantForm({
  permMaster,
  servers,
  submitting,
  onStageAdd,
}: GroupGrantFormProps) {
  const { t } = useI18n()
  const [grantKey, setGrantKey] = useState('')
  const [grantEffect, setGrantEffect] = useState<'allow' | 'deny'>('allow')
  const [scopeAll, setScopeAll] = useState(true)
  const [scopeServerId, setScopeServerId] = useState('')
  const [expiresAt, setExpiresAt] = useState('')
  const [reason, setReason] = useState('')

  const isScopedKey = isServerScopedPermission(grantKey)

  const handleStage = () => {
    if (!grantKey) return
    onStageAdd({
      permission_key: grantKey,
      effect: grantEffect,
      server_id: isScopedKey && !scopeAll && scopeServerId ? scopeServerId : null,
      expires_at: expiresAt ? new Date(expiresAt).toISOString() : null,
      reason,
    })
    setGrantKey('')
    setGrantEffect('allow')
    setScopeAll(true)
    setScopeServerId('')
    setExpiresAt('')
    setReason('')
  }

  const renderFieldLabel = (label: string, tip: string) => (
    <label className="mb-1 flex flex-wrap items-center gap-1 text-xs font-bold text-gray-500 dark:text-gray-300">
      <span className="break-words">{label}</span>
      <Tooltip text={tip} />
    </label>
  )

  return (
    <div className="space-y-3 border border-pastel-blue/20 dark:border-dream-border rounded-xl p-3">
      <label className="block text-xs font-bold text-gray-500 dark:text-gray-300">
        {t('groups.grant_add_section')}
      </label>

      <div>
        {renderFieldLabel(t('groups.grant_field_permission'), t('groups.grant_field_permission_tip'))}
        <PermissionPicker
          permissions={permMaster}
          mode="single"
          selectedKey={grantKey}
          onSelect={key => {
            setGrantKey(key)
            setScopeAll(true)
            setScopeServerId('')
          }}
          maxHeightClass="max-h-[190px]"
        />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
        <div>
          {renderFieldLabel(t('groups.grant_field_effect'), t('groups.grant_field_effect_tip'))}
          <select value={grantEffect} onChange={e => setGrantEffect(e.target.value as 'allow' | 'deny')} className={INPUT_SM_CLS}>
            <option value="allow">{t('groups.grant_effect_allow')}</option>
            <option value="deny">{t('groups.grant_effect_deny')}</option>
          </select>
        </div>
        <div>
          {renderFieldLabel(t('groups.grant_field_scope'), t('groups.grant_field_scope_tip'))}
          <select
            value={scopeAll ? '*' : scopeServerId}
            onChange={e => {
              if (e.target.value === '*') { setScopeAll(true); setScopeServerId('') }
              else { setScopeAll(false); setScopeServerId(e.target.value) }
            }}
            disabled={!isScopedKey}
            className={INPUT_SM_CLS}
          >
            <option value="*">{t('groups.grant_scope_all')}</option>
            {servers.map(s => <option key={s.id} value={s.id}>{s.display_name || s.name}</option>)}
          </select>
        </div>
        <div>
          {renderFieldLabel(t('groups.grant_field_expires'), t('groups.grant_field_expires_tip'))}
          <input type="datetime-local" value={expiresAt} onChange={e => setExpiresAt(e.target.value)} className={INPUT_SM_CLS} />
        </div>
      </div>

      <div>
        {renderFieldLabel(t('groups.grant_field_reason'), t('groups.grant_field_reason_tip'))}
        <input
          type="text"
          value={reason}
          onChange={e => setReason(e.target.value)}
          placeholder={t('groups.grant_reason_placeholder')}
          className={INPUT_SM_CLS}
        />
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={handleStage}
          disabled={submitting || !grantKey}
          className="btn-puffy px-4 py-2 text-gray-700 font-bold text-sm flex items-center gap-2 disabled:opacity-60"
        >
          <Plus size={14} /> {t('groups.grant_add_btn')}
        </button>
        <p className="text-[11px] text-gray-400">{t('groups.grants_pending_hint')}</p>
      </div>
    </div>
  )
}
