'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modal dialog for creating, cloning, and editing user roles, permissions, and server scopes.
 * JA: ロールの新規作成、複製、編集、権限割り当て、およびサーバースコープを設定するモーダルダイアログ。
 */
import { useEffect, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import { X, Lock, Sparkles } from 'lucide-react'
import toast from 'react-hot-toast'
import { roleApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'
import type { Permission, Role } from '@/types'
import ServerScopeEditor, { ServerScopeEditorHandle } from '@/components/server-scope/ServerScopeEditor'
import PermissionPicker from '@/components/rbac/PermissionPicker'
import { ROLE_PRESETS } from '@/components/rbac/rolePresets'

export interface RoleCloneDraft {
  name: string
  description: string
  permissions: string[]
  server_scope?: { allow_all: boolean; server_ids: string[] }
}

interface Props {
  mode: 'create' | 'edit'
  role?: Role
  initialClone?: RoleCloneDraft
  onClose: () => void
  onSaved: () => void
}

/**
 * EN: Role creation and editing modal with preset templates, unified PermissionPicker, and server scope control.
 * JA: プリセットテンプレート、共通 PermissionPicker、およびサーバースコープ設定を備えたロール編集モーダル。
 */
export default function RoleEditModal({ mode, role, initialClone, onClose, onSaved }: Props) {
  const { t } = useI18n()
  const [name, setName] = useState(role?.name ?? initialClone?.name ?? '')
  const [description, setDescription] = useState(role?.description ?? initialClone?.description ?? '')
  const [selected, setSelected] = useState<Set<string>>(
    () => new Set(role?.permissions ?? initialClone?.permissions ?? []),
  )
  const [allPerms, setAllPerms] = useState<Permission[]>([])
  const [submitting, setSubmitting] = useState(false)
  const [loadingPerms, setLoadingPerms] = useState(true)
  const scopeRef = useRef<ServerScopeEditorHandle>(null)

  const isSystem = mode === 'edit' && !!role?.is_system_role
  // EN: Admin system role preserves fixed full access and locked scope controls.
  // JA: システム admin ロールは常に全権限・全サーバーアクセス固定のため編集不可とする。
  const isSystemAdmin = mode === 'edit' && !!role?.is_system_role && role?.name === 'admin'

  useEffect(() => {
    let alive = true
    roleApi
      .permissions()
      .then(res => {
        if (alive) setAllPerms(res.data as Permission[])
      })
      .catch(() => {})
      .finally(() => {
        if (alive) setLoadingPerms(false)
      })
    return () => {
      alive = false
    }
  }, [])

  const toggle = (key: string) => {
    setSelected(prev => {
      const next = new Set(prev)
      if (next.has(key)) next.delete(key)
      else next.add(key)
      return next
    })
  }

  const bulkToggle = (keys: string[], checked: boolean) => {
    setSelected(prev => {
      const next = new Set(prev)
      for (const k of keys) {
        if (checked) next.add(k)
        else next.delete(k)
      }
      return next
    })
  }

  const applyPreset = (presetId: string) => {
    const preset = ROLE_PRESETS.find(p => p.id === presetId)
    if (!preset) return
    setSelected(new Set(preset.permissions))
    if (!description.trim()) {
      setDescription(t(preset.descriptionKey))
    }
  }

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitting(true)
    try {
      const permission_keys = Array.from(selected)
      if (mode === 'create') {
        const scopePayload = scopeRef.current?.getPayload()
        await roleApi.create({
          name,
          description,
          permission_keys,
          ...(scopePayload ? { server_scope: scopePayload } : {}),
        })
        toast.success(t('roles.create_success'))
      } else if (role) {
        const payload: Record<string, unknown> = { description }
        if (!isSystem) payload.name = name
        if (!isSystemAdmin) payload.permission_keys = permission_keys
        await roleApi.update(role.id, payload)
        if (!isSystemAdmin) {
          const scopeSaved = await scopeRef.current?.save()
          if (scopeSaved === false) return
        }
        toast.success(t('roles.update_success'))
      }
      onSaved()
    } catch (err: unknown) {
      const fallback = mode === 'create' ? t('roles.create_error') : t('roles.update_error')
      toast.error(extractErrorMessage(err, fallback, t))
    } finally {
      setSubmitting(false)
    }
  }

  const inputCls =
    'w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border ' +
    'dark:bg-dream-surface dark:text-white font-semibold focus:outline-none disabled:opacity-50'

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.9, y: 20 }}
        transition={{ type: 'spring', damping: 26, stiffness: 310 }}
        className="card-puffy w-full max-w-2xl p-6 sm:p-8 relative max-h-[90vh] overflow-y-auto"
      >
        <button
          type="button"
          onClick={onClose}
          className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface"
          aria-label={t('common.cancel')}
        >
          <X size={18} />
        </button>

        <h2 className="text-xl font-black text-gray-800 dark:text-white mb-1 pr-8">
          {mode === 'create' ? t('roles.create_modal_title') : t('roles.edit_modal_title')}
        </h2>

        {isSystem && !isSystemAdmin && (
          <p className="text-[11px] text-amber-600 dark:text-dream-neon-yellow mb-3 font-bold flex items-center gap-1">
            <Lock size={12} /> {t('roles.system_role_hint')}
          </p>
        )}
        {isSystemAdmin && (
          <p className="text-[11px] text-amber-600 dark:text-dream-neon-yellow mb-3 font-bold flex items-center gap-1">
            <Lock size={12} /> {t('roles.admin_role_locked_hint')}
          </p>
        )}

        <form onSubmit={submit} className="space-y-4">
          {mode === 'create' && (
            <div className="rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-pastel-blue/10 dark:bg-dream-surface/60 p-3 space-y-2">
              <p className="text-xs font-black text-gray-700 dark:text-gray-200 flex items-center gap-1.5">
                <Sparkles size={13} className="text-pastel-pink" />
                {t('roles.presets_title')}
              </p>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                {ROLE_PRESETS.map(preset => (
                  <button
                    key={preset.id}
                    type="button"
                    onClick={() => applyPreset(preset.id)}
                    title={t(preset.descriptionKey)}
                    className="px-2.5 py-2 rounded-xl border border-pastel-blue/40 dark:border-dream-border bg-white/90 dark:bg-dream-bg/80 hover:bg-pastel-blue/25 dark:hover:bg-dream-surface text-left transition-colors"
                  >
                    <p className="text-xs font-black text-gray-800 dark:text-white truncate">{t(preset.labelKey)}</p>
                    <p className="text-[10px] font-semibold text-gray-400 truncate mt-0.5">{t(preset.descriptionKey)}</p>
                  </button>
                ))}
              </div>
            </div>
          )}

          <div>
            <label className="block text-xs font-bold text-gray-500 dark:text-gray-300 mb-1">{t('roles.name')}</label>
            <input
              type="text"
              required
              minLength={1}
              maxLength={64}
              value={name}
              onChange={e => setName(e.target.value)}
              disabled={isSystem}
              className={inputCls}
            />
          </div>

          <div>
            <label className="block text-xs font-bold text-gray-500 dark:text-gray-300 mb-1">{t('roles.description')}</label>
            <input
              type="text"
              maxLength={256}
              value={description}
              onChange={e => setDescription(e.target.value)}
              className={inputCls}
            />
          </div>

          <div>
            <label className="block text-xs font-bold text-gray-500 dark:text-gray-300 mb-2">{t('roles.permissions')}</label>
            {loadingPerms ? (
              <p className="text-sm text-gray-400">{t('common.loading')}</p>
            ) : allPerms.length === 0 ? (
              <p className="text-sm text-gray-400">{t('roles.no_permission_master')}</p>
            ) : (
              <PermissionPicker
                permissions={allPerms}
                mode="multi"
                selectedKeys={selected}
                onToggle={toggle}
                onBulkChange={bulkToggle}
                forceAllChecked={isSystemAdmin}
                maxHeightClass="max-h-[320px]"
              />
            )}
            <p className="text-[11px] text-gray-400 mt-1">
              {isSystemAdmin ? t('roles.admin_role_locked_hint') : t('roles.permissions_hint')}
            </p>
          </div>

          <div>
            <label className="block text-xs font-bold text-gray-500 dark:text-gray-300 mb-1">{t('server_scope.role_title')}</label>
            <ServerScopeEditor
              ref={scopeRef}
              kind="role"
              targetId={mode === 'edit' && role ? role.id : ''}
              disabled={isSystemAdmin}
              showSaveButton={false}
              initialScope={mode === 'create' ? initialClone?.server_scope : undefined}
            />
            {!isSystemAdmin && (
              <p className="text-[11px] text-gray-400 mt-1">{t('server_scope.role_hint')}</p>
            )}
          </div>

          <div className="flex gap-2">
            <button
              type="button"
              onClick={onClose}
              disabled={submitting}
              className="flex-1 py-3 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border text-gray-600 dark:text-gray-300 font-black hover:bg-pastel-blue/10 dark:hover:bg-dream-surface disabled:opacity-60"
            >
              {t('common.cancel')}
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="flex-1 btn-puffy py-3 text-gray-700 font-black disabled:opacity-70"
            >
              {submitting ? t('common.saving') : t('roles.save_btn')}
            </button>
          </div>
        </form>
      </motion.div>
    </motion.div>
  )
}
