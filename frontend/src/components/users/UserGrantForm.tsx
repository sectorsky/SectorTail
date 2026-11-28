'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Grant staging form component allowing administrators to configure a single user permission override.
 * JA: 管理者がユーザー個別の権限オーバーライドをステージング追加するための入力フォームコンポーネント。
 */
import { useState } from 'react'
import { Plus } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { isServerScopedPermission } from '@/lib/permissions'
import Tooltip from '@/components/Tooltip'
import PermissionPicker from '@/components/rbac/PermissionPicker'
import type { Permission } from '@/types'

/**
 * EN: Staged user grant payload queued prior to batched persistence.
 * JA: 一括保存前にキュー積載される個別権限付与ペイロード。
 */
export interface PendingUserGrantPayload {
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

interface UserGrantFormProps {
  permMaster: Permission[]
  servers: ServerOption[]
  canManage: boolean
  submitting: boolean
  onStageAdd: (payload: PendingUserGrantPayload) => void
}

const INPUT_CLS =
  'w-full px-3 py-2 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border ' +
  'dark:bg-dream-surface dark:text-white text-sm font-semibold focus:outline-none disabled:opacity-50'

/**
 * EN: Renders searchable PermissionPicker, effect selector, server scope, expiration, and audit reason inputs.
 * JA: 検索可能な PermissionPicker、許可/拒否、サーバースコープ、有効期限、および監査理由フォームを描画。
 */
export default function UserGrantForm({
  permMaster,
  servers,
  canManage,
  submitting,
  onStageAdd,
}: UserGrantFormProps) {
  const { t } = useI18n()
  const [permKey, setPermKey] = useState('')
  const [effect, setEffect] = useState<'allow' | 'deny'>('allow')
  const [scopeAll, setScopeAll] = useState(true)
  const [scopeServerId, setScopeServerId] = useState('')
  const [expiresAt, setExpiresAt] = useState('')
  const [reason, setReason] = useState('')

  const isScopedKey = isServerScopedPermission(permKey)

  const handleStage = () => {
    if (!permKey || !canManage) return
    onStageAdd({
      permission_key: permKey,
      effect,
      server_id: isScopedKey && !scopeAll && scopeServerId ? scopeServerId : null,
      expires_at: expiresAt ? new Date(expiresAt).toISOString() : null,
      reason,
    })
    setPermKey('')
    setEffect('allow')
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
    <div className="space-y-2.5 border border-pastel-blue/20 dark:border-dream-border rounded-xl p-3">
      <label className="block text-xs font-bold text-gray-500 dark:text-gray-300">
        {t('users.grant_add_section')}
      </label>

      <div>
        {renderFieldLabel(t('users.grant_field_permission'), t('users.grant_field_permission_tip'))}
        <PermissionPicker
          permissions={permMaster}
          mode="single"
          selectedKey={permKey}
          onSelect={key => {
            setPermKey(key)
            setScopeAll(true)
            setScopeServerId('')
          }}
          disabled={!canManage}
          maxHeightClass="max-h-[190px]"
        />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
        <div>
          {renderFieldLabel(t('users.grant_field_effect'), t('users.grant_field_effect_tip'))}
          <select
            value={effect}
            onChange={e => setEffect(e.target.value as 'allow' | 'deny')}
            disabled={!canManage}
            className={INPUT_CLS}
          >
            <option value="allow">{t('users.grant_effect_allow')}</option>
            <option value="deny">{t('users.grant_effect_deny')}</option>
          </select>
        </div>

        <div>
          {renderFieldLabel(t('users.grant_field_scope'), t('users.grant_field_scope_tip'))}
          <select
            value={scopeAll ? '*' : scopeServerId}
            onChange={e => {
              if (e.target.value === '*') {
                setScopeAll(true)
                setScopeServerId('')
              } else {
                setScopeAll(false)
                setScopeServerId(e.target.value)
              }
            }}
            disabled={!canManage || !isScopedKey}
            className={INPUT_CLS}
          >
            <option value="*">{t('users.grant_scope_all')}</option>
            {servers.map(s => (
              <option key={s.id} value={s.id}>
                {s.display_name || s.name}
              </option>
            ))}
          </select>
        </div>

        <div>
          {renderFieldLabel(t('users.grant_field_expires'), t('users.grant_field_expires_tip'))}
          <input
            type="datetime-local"
            value={expiresAt}
            onChange={e => setExpiresAt(e.target.value)}
            disabled={!canManage}
            className={INPUT_CLS}
            title={t('users.grant_expires_at')}
          />
        </div>
      </div>

      {!isScopedKey && permKey && (
        <p className="text-[11px] text-gray-400">{t('users.grant_scope_global_only_hint')}</p>
      )}

      <div>
        {renderFieldLabel(t('users.grant_field_reason'), t('users.grant_field_reason_tip'))}
        <input
          type="text"
          value={reason}
          onChange={e => setReason(e.target.value)}
          placeholder={t('users.grant_reason_placeholder')}
          disabled={!canManage}
          className={INPUT_CLS}
        />
      </div>

      {canManage && (
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleStage}
            disabled={submitting || !permKey}
            className="btn-puffy px-4 py-2 text-gray-700 font-bold text-sm flex items-center gap-2 disabled:opacity-60"
          >
            <Plus size={14} /> {t('users.grant_add_btn')}
          </button>
          <p className="text-[11px] text-gray-400">{t('users.grants_pending_hint')}</p>
        </div>
      )}
    </div>
  )
}
