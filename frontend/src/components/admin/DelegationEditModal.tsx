'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modal editor for creating or modifying permission delegation rules including pause status and expiration timestamp.
 * JA: 一時停止状態や有効期限を含めて権限委任ルールを作成・編集するモーダルコンポーネント。
 */

import { useState, type Dispatch, type SetStateAction } from 'react'
import { motion } from 'framer-motion'
import { X } from 'lucide-react'
import toast from 'react-hot-toast'

import { useI18n } from '@/contexts/I18nContext'
import { delegationApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import PermissionPicker from '@/components/rbac/PermissionPicker'
import type { DelegationRule, Permission, Role, User } from '@/types'

interface DelegationEditModalProps {
  rule: DelegationRule | null
  users: User[]
  roles: Role[]
  permMaster: Permission[]
  servers: { id: string; name: string; display_name?: string }[]
  onClose: () => void
  onSaved: () => void
}

function isoToLocalDatetime(iso?: string | null): string {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

function toggleSetKey(setter: Dispatch<SetStateAction<Set<string>>>, key: string) {
  setter((prev) => {
    const next = new Set(prev)
    if (next.has(key)) next.delete(key)
    else next.add(key)
    return next
  })
}

const INPUT_CLS =
  'w-full px-3 py-2 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border ' +
  'dark:bg-dream-surface dark:text-white text-sm font-semibold focus:outline-none disabled:opacity-50'

/**
 * EN: Render permission delegation creation/editing dialog with expiration and pause controls.
 * JA: 有効期限と一時停止スイッチを備えた権限委任ルール作成・編集ダイアログを描画する。
 */
export default function DelegationEditModal({
  rule,
  users,
  roles,
  permMaster,
  servers,
  onClose,
  onSaved,
}: DelegationEditModalProps) {
  const { t } = useI18n()
  const [delegateeId, setDelegateeId] = useState(rule?.delegatee_id || '')
  const [maxLevel, setMaxLevel] = useState(rule?.max_permission_level ?? 100)
  const [roleIds, setRoleIds] = useState<Set<string>>(new Set(rule?.allowed_role_ids || []))
  const [permKeys, setPermKeys] = useState<Set<string>>(new Set(rule?.allowed_permission_keys || []))
  const [allServers, setAllServers] = useState<boolean>(
    rule ? (rule.allowed_server_ids || []).includes('*') : true,
  )
  const [serverIds, setServerIds] = useState<Set<string>>(
    new Set((rule?.allowed_server_ids || []).filter((x) => x !== '*')),
  )
  const [isActive, setIsActive] = useState<boolean>(rule?.is_active ?? true)
  const [expiresAtLocal, setExpiresAtLocal] = useState<string>(() => isoToLocalDatetime(rule?.expires_at))
  const [submitting, setSubmitting] = useState(false)

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitting(true)
    try {
      const payload: Record<string, any> = {
        max_permission_level: Number(maxLevel) || 100,
        allowed_role_ids: Array.from(roleIds),
        allowed_permission_keys: Array.from(permKeys),
        allowed_server_ids: allServers ? ['*'] : Array.from(serverIds),
        is_active: isActive,
        expires_at: expiresAtLocal ? new Date(expiresAtLocal).toISOString() : null,
      }
      if (rule) {
        if (delegateeId && delegateeId !== rule.delegatee_id) payload.delegatee_id = delegateeId
        await delegationApi.update(rule.id, payload)
        toast.success(t('delegation.update_success'))
      } else {
        payload.delegatee_id = delegateeId
        await delegationApi.create(payload)
        toast.success(t('delegation.create_success'))
      }
      onSaved()
    } catch (err: any) {
      toast.error(extractErrorMessage(err, rule ? t('delegation.update_error') : t('delegation.create_error'), t))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.9, y: 20 }}
        transition={{ type: 'spring', damping: 26, stiffness: 310 }}
        className="card-puffy relative max-h-[90vh] w-full max-w-2xl overflow-y-auto p-6"
      >
        <button
          type="button"
          onClick={onClose}
          className="absolute right-4 top-4 rounded-xl p-2 hover:bg-gray-100 dark:hover:bg-dream-surface"
          aria-label={t('common.cancel')}
        >
          <X size={18} />
        </button>
        <h2 className="mb-3 pr-8 text-xl font-black text-gray-800 dark:text-white">
          {rule ? t('delegation.edit_modal_title') : t('delegation.create_modal_title')}
        </h2>
        <form onSubmit={submit} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">{t('delegation.delegatee_label')}</label>
            <select required value={delegateeId} onChange={(e) => setDelegateeId(e.target.value)} className={INPUT_CLS}>
              <option value="">—</option>
              {users.filter((u) => u.role !== 'admin').map((u) => (
                <option key={u.id} value={u.id}>{u.display_name || u.username} ({u.username})</option>
              ))}
            </select>
            <p className="mt-1 text-[11px] text-gray-400">{rule ? t('delegation.delegatee_hint_edit') : t('delegation.delegatee_hint')}</p>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">{t('delegation.max_level_label')}</label>
              <input type="number" min={1} max={100} value={maxLevel} onChange={(e) => setMaxLevel(Number(e.target.value))} className={INPUT_CLS} />
              <p className="mt-1 text-[11px] text-gray-400">{t('delegation.max_level_hint')}</p>
            </div>
            <div>
              <label className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">{t('delegation.expires_at_label')}</label>
              <div className="flex gap-1.5">
                <input type="datetime-local" value={expiresAtLocal} onChange={(e) => setExpiresAtLocal(e.target.value)} className={INPUT_CLS} />
                {expiresAtLocal && (
                  <button
                    type="button"
                    onClick={() => setExpiresAtLocal('')}
                    className="rounded-xl border border-pastel-blue/40 px-2.5 text-xs font-bold text-gray-500 hover:bg-pastel-blue/10 dark:border-dream-border dark:text-gray-300"
                    title={t('delegation.clear_expiry')}
                  >
                    <X size={14} />
                  </button>
                )}
              </div>
              <p className="mt-1 text-[11px] text-gray-400">{t('delegation.expires_at_hint')}</p>
            </div>
          </div>

          <label className="flex cursor-pointer items-center gap-2.5 rounded-2xl border border-pastel-blue/30 bg-white/70 px-3.5 py-2.5 text-sm font-bold text-gray-700 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200">
            <input type="checkbox" checked={isActive} onChange={(e) => setIsActive(e.target.checked)} className="h-4 w-4 accent-pink-500" />
            <span>{t('delegation.is_active_label')}</span>
          </label>

          <div>
            <label className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">{t('delegation.allowed_roles_label')}</label>
            <div className="max-h-[140px] space-y-1 overflow-y-auto rounded-xl border border-pastel-blue/20 p-2 dark:border-dream-border">
              {roles.filter((r) => !(r.is_system_role && r.name === 'admin')).map((r) => (
                <label key={r.id} className="flex cursor-pointer items-center gap-2 rounded-lg px-2 py-1 hover:bg-pastel-blue/10">
                  <input type="checkbox" checked={roleIds.has(r.id)} onChange={() => toggleSetKey(setRoleIds, r.id)} className="mt-0.5" />
                  <span className="flex-1 text-xs font-bold text-gray-700 dark:text-gray-200">{r.name}</span>
                </label>
              ))}
            </div>
            <p className="mt-1 text-[11px] text-gray-400">{t('delegation.allowed_roles_hint')}</p>
          </div>

          <div>
            <label className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">{t('delegation.allowed_permissions_label')}</label>
            <PermissionPicker
              permissions={permMaster}
              mode="multi"
              selectedKeys={permKeys}
              onToggle={(key) => toggleSetKey(setPermKeys, key)}
              onBulkChange={(keys, checked) => {
                setPermKeys((prev) => {
                  const next = new Set(prev)
                  for (const k of keys) {
                    if (checked) next.add(k)
                    else next.delete(k)
                  }
                  return next
                })
              }}
              maxHeightClass="max-h-[220px]"
            />
            <p className="mt-1 text-[11px] text-gray-400">{t('delegation.allowed_permissions_hint')}</p>
          </div>

          <div>
            <label className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">{t('delegation.allowed_servers_label')}</label>
            <label className="flex cursor-pointer items-center gap-2 py-1 text-sm text-gray-700 dark:text-gray-200">
              <input
                type="checkbox"
                checked={allServers}
                onChange={(e) => { setAllServers(e.target.checked); if (e.target.checked) setServerIds(new Set()) }}
              />
              {t('delegation.all_servers')}
            </label>
            {!allServers && (
              <div className="max-h-[120px] space-y-1 overflow-y-auto rounded-xl border border-pastel-blue/20 p-2 dark:border-dream-border">
                {servers.map((s) => (
                  <label key={s.id} className="flex cursor-pointer items-center gap-2 rounded-lg px-2 py-1 hover:bg-pastel-blue/10">
                    <input type="checkbox" checked={serverIds.has(s.id)} onChange={() => toggleSetKey(setServerIds, s.id)} className="mt-0.5" />
                    <span className="flex-1 text-xs font-bold text-gray-700 dark:text-gray-200">{s.display_name || s.name}</span>
                  </label>
                ))}
              </div>
            )}
            <p className="mt-1 text-[11px] text-gray-400">{t('delegation.allowed_servers_hint')}</p>
          </div>

          <div className="flex gap-2">
            <button
              type="button"
              onClick={onClose}
              disabled={submitting}
              className="flex-1 rounded-xl border-2 border-pastel-blue/40 py-3 font-black text-gray-600 hover:bg-pastel-blue/10 disabled:opacity-60 dark:border-dream-border dark:text-gray-300 dark:hover:bg-dream-surface"
            >
              {t('common.cancel')}
            </button>
            <button type="submit" disabled={submitting || !delegateeId} className="btn-puffy flex-1 py-3 font-black text-gray-700 disabled:opacity-60">
              {submitting ? t('common.saving') : t('delegation.save_btn')}
            </button>
          </div>
        </form>
      </motion.div>
    </motion.div>
  )
}
