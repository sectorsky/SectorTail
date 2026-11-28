'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Granular permission management panel for staged granting, revocation, and previewing effective rights.
 * JA: 個別権限のステージング付与・削除および実効権限プレビューを提供する権限管理パネル。
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Lock, Trash2, Info } from 'lucide-react'
import toast from 'react-hot-toast'
import { roleApi, serverApi, userApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { useAuth } from '@/contexts/AuthContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { extractErrorMessage } from '@/lib/utils'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import { getPermissionLabel } from '@/components/rbac/PermissionPicker'
import UserGrantForm, { type PendingUserGrantPayload } from '@/components/users/UserGrantForm'
import { SOURCE_BADGE_MAP, computeMergedEffective } from '@/components/users/userPermissionPreview'
import type { EffectivePermission, Permission, User, UserPermissionGrant } from '@/types'

interface Props {
  user?: User
  isAdminUser: boolean
  createSelectedKeys?: ReadonlySet<string>
  onDirtyChange?: (dirty: boolean) => void
  onRegisterSave?: (fn: (() => Promise<boolean>) | null) => void
}

interface ServerOption {
  id: string
  name: string
  display_name?: string
}

interface PendingGrant extends PendingUserGrantPayload {
  tempId: string
}

/**
 * EN: Dedicated panel for inspecting and staging granular user permission overrides.
 * JA: ユーザーの個別権限オーバーライドを検査およびステージング管理する専用パネル。
 */
export default function UserPermissionPanel({
  user,
  isAdminUser,
  createSelectedKeys,
  onDirtyChange,
  onRegisterSave,
}: Props) {
  const { t } = useI18n()
  const { hasPermission } = useAuth()
  const { formatDateTZ } = useAppSettings()
  const isCreateMode = !user
  const userId = user?.id
  const canManage = !isCreateMode && hasPermission('user.update') && !isAdminUser

  const [grants, setGrants] = useState<UserPermissionGrant[]>([])
  const [effective, setEffective] = useState<EffectivePermission[]>([])
  const [permMaster, setPermMaster] = useState<Permission[]>([])
  const [servers, setServers] = useState<ServerOption[]>([])
  const [loaded, setLoaded] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [pendingAdds, setPendingAdds] = useState<PendingGrant[]>([])
  const [pendingDeletes, setPendingDeletes] = useState<Set<string>>(new Set())
  const [removeTargetId, setRemoveTargetId] = useState<string | null>(null)
  const tempIdSeq = useRef(0)

  const serverNameMap = useMemo(() => {
    const m: Record<string, string> = {}
    for (const s of servers) m[s.id] = s.display_name || s.name || s.id
    return m
  }, [servers])

  const permDescMap = useMemo(() => new Map(permMaster.map(p => [p.key, p.description])), [permMaster])

  const load = useCallback(async () => {
    try {
      if (!userId) {
        const [p, s] = await Promise.all([roleApi.permissions(), serverApi.list()])
        setPermMaster(p.data as Permission[])
        setServers(s.data as ServerOption[])
      } else {
        const [g, e, p, s] = await Promise.all([
          userApi.listPermissionGrants(userId),
          userApi.effectivePermissions(userId),
          roleApi.permissions(),
          serverApi.list(),
        ])
        setGrants(g.data as UserPermissionGrant[])
        setEffective((e.data as { permissions: EffectivePermission[] }).permissions || [])
        setPermMaster(p.data as Permission[])
        setServers(s.data as ServerOption[])
      }
    } catch {
      toast.error(t('users.grants_load_error'))
    } finally {
      setLoaded(true)
    }
  }, [userId, t])

  useEffect(() => { void load() }, [load])

  const stageAdd = (payload: PendingUserGrantPayload) => {
    if (!userId || !canManage) return
    tempIdSeq.current += 1
    setPendingAdds(prev => [...prev, { tempId: `pending-${tempIdSeq.current}`, ...payload }])
  }

  const unstageAdd = (tempId: string) => setPendingAdds(prev => prev.filter(p => p.tempId !== tempId))
  const dirty = pendingAdds.length > 0 || pendingDeletes.size > 0
  useEffect(() => { onDirtyChange?.(dirty) }, [dirty, onDirtyChange])

  const persistChanges = useCallback(async (): Promise<boolean> => {
    if (!userId || (pendingAdds.length === 0 && pendingDeletes.size === 0)) return true
    setSubmitting(true)
    try {
      for (const grantId of Array.from(pendingDeletes)) {
        await userApi.deletePermissionGrant(userId, grantId)
      }
      for (const p of pendingAdds) {
        await userApi.upsertPermissionGrant(userId, {
          permission_key: p.permission_key,
          effect: p.effect,
          server_id: p.server_id,
          expires_at: p.expires_at,
          reason: p.reason,
        })
      }
      setPendingAdds([])
      setPendingDeletes(new Set())
      toast.success(t('users.grant_save_success'))
      await load()
      return true
    } catch (err: unknown) {
      toast.error(extractErrorMessage(err, t('users.grant_save_error'), t))
      return false
    } finally {
      setSubmitting(false)
    }
  }, [userId, pendingAdds, pendingDeletes, t, load])

  useEffect(() => {
    onRegisterSave?.(persistChanges)
    return () => onRegisterSave?.(null)
  }, [onRegisterSave, persistChanges])

  const visibleGrants = useMemo(() => grants.filter(g => !pendingDeletes.has(g.id)), [grants, pendingDeletes])
  const mergedEffective = useMemo(
    () => computeMergedEffective(effective, grants, pendingAdds, pendingDeletes, dirty, isAdminUser),
    [effective, grants, pendingAdds, pendingDeletes, dirty, isAdminUser],
  )

  const renderSourceBadge = (src: EffectivePermission['source']) => {
    const m = SOURCE_BADGE_MAP[src] || SOURCE_BADGE_MAP.none
    return <span className={`text-[10px] font-black px-1.5 py-0.5 rounded whitespace-nowrap ${m.cls}`}>{t(m.key)}</span>
  }

  if (!loaded) return <p className="text-xs text-gray-400">{t('common.loading')}</p>

  if (isCreateMode) {
    const keys = Array.from(createSelectedKeys || [])
    return (
      <div className="space-y-4">
        <p className="text-[11px] text-gray-500 dark:text-gray-400 inline-flex items-start gap-1.5">
          <Info size={12} className="mt-0.5 flex-shrink-0" />
          {t('users.grants_create_mode_hint')}
        </p>
        <div>
          <label className="block text-xs font-bold text-gray-500 dark:text-gray-300 mb-1">{t('users.effective_section_label')}</label>
          {keys.length === 0 ? (
            <p className="text-xs text-gray-400">{t('users.grants_create_mode_empty')}</p>
          ) : (
            <div className="border border-pastel-blue/20 dark:border-dream-border rounded-xl p-2 max-h-[260px] overflow-y-auto space-y-1">
              {keys.map(k => (
                <div key={k} className="flex items-center gap-2 px-2 py-1 rounded-lg text-xs">
                  <span className="w-2 h-2 rounded-full flex-shrink-0 bg-emerald-400" />
                  <span className="font-bold text-gray-700 dark:text-gray-200 flex-1 break-words" title={k}>
                    {getPermissionLabel(k, permDescMap.get(k), t)}
                  </span>
                  {renderSourceBadge('role')}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      {isAdminUser && (
        <p className="text-[11px] text-amber-600 dark:text-dream-neon-yellow font-bold inline-flex items-center gap-1">
          <Lock size={11} /> {t('users.admin_grants_locked_hint')}
        </p>
      )}
      <UserGrantForm permMaster={permMaster} servers={servers} canManage={canManage} submitting={submitting} onStageAdd={stageAdd} />

      <div>
        <label className="block text-xs font-bold text-gray-500 dark:text-gray-300 mb-1">{t('users.grants_section_label')}</label>
        {visibleGrants.length === 0 && pendingAdds.length === 0 ? (
          <p className="text-xs text-gray-400">{t('users.grants_empty')}</p>
        ) : (
          <div className="border border-pastel-blue/20 dark:border-dream-border rounded-xl p-2 max-h-[180px] overflow-y-auto space-y-1">
            {visibleGrants.map(g => (
              <div key={g.id} className={`flex items-center gap-2 px-2 py-1.5 rounded-lg text-xs ${g.is_active ? '' : 'opacity-50'}`}>
                <span className={`text-[10px] font-black px-1.5 py-0.5 rounded ${g.effect === 'deny' ? 'bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-300' : 'bg-emerald-100 dark:bg-emerald-900/30 text-emerald-700 dark:text-emerald-300'}`}>
                  {g.effect === 'deny' ? t('users.grant_effect_deny') : t('users.grant_effect_allow')}
                </span>
                <span className="font-bold text-gray-700 dark:text-gray-200 flex-1 break-words" title={g.permission_key}>
                  {getPermissionLabel(g.permission_key, permDescMap.get(g.permission_key), t)}
                </span>
                <span className="text-gray-400 truncate max-w-[90px]">{g.server_id ? (g.server_name || serverNameMap[g.server_id] || g.server_id) : t('users.grant_scope_all')}</span>
                <span className="text-gray-400 whitespace-nowrap">{g.expires_at ? formatDateTZ(g.expires_at) : t('users.grant_no_expiry')}</span>
                {canManage && (
                  <button type="button" onClick={() => setRemoveTargetId(g.id)} className="p-1 rounded hover:bg-red-50 dark:hover:bg-red-900/30 text-red-400" aria-label={t('common.delete')}>
                    <Trash2 size={13} />
                  </button>
                )}
              </div>
            ))}
            {pendingAdds.map(p => (
              <div key={p.tempId} className="flex items-center gap-2 px-2 py-1.5 rounded-lg text-xs bg-amber-50/60 dark:bg-amber-900/20">
                <span className={`text-[10px] font-black px-1.5 py-0.5 rounded ${p.effect === 'deny' ? 'bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-300' : 'bg-emerald-100 dark:bg-emerald-900/30 text-emerald-700 dark:text-emerald-300'}`}>
                  {p.effect === 'deny' ? t('users.grant_effect_deny') : t('users.grant_effect_allow')}
                </span>
                <span className="font-bold text-gray-700 dark:text-gray-200 flex-1 break-words" title={p.permission_key}>
                  {getPermissionLabel(p.permission_key, permDescMap.get(p.permission_key), t)}
                </span>
                <span className="text-gray-400 truncate max-w-[90px]">{p.server_id ? (serverNameMap[p.server_id] || p.server_id) : t('users.grant_scope_all')}</span>
                <span className="text-gray-400 whitespace-nowrap">{p.expires_at ? formatDateTZ(p.expires_at) : t('users.grant_no_expiry')}</span>
                <span className="text-[10px] font-black px-1.5 py-0.5 rounded whitespace-nowrap bg-amber-100 dark:bg-amber-900/40 text-amber-700 dark:text-dream-neon-yellow">{t('common.unsaved')}</span>
                {canManage && (
                  <button type="button" onClick={() => unstageAdd(p.tempId)} className="p-1 rounded hover:bg-red-50 dark:hover:bg-red-900/30 text-red-400" aria-label={t('common.delete')}>
                    <Trash2 size={13} />
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      <div>
        <label className="block text-xs font-bold text-gray-500 dark:text-gray-300 mb-1">{t('users.effective_section_label')}</label>
        <p className="text-[11px] text-gray-400 mb-1">{t('users.effective_section_hint')}</p>
        <div className="border border-pastel-blue/20 dark:border-dream-border rounded-xl p-2 max-h-[220px] overflow-y-auto space-y-1">
          {mergedEffective.map(ep => (
            <div key={ep.key} className="flex items-center gap-2 px-2 py-1 rounded-lg text-xs">
              <span className={`w-2 h-2 rounded-full flex-shrink-0 ${ep.allowed ? 'bg-emerald-400' : 'bg-gray-300'}`} />
              <span className="font-bold text-gray-700 dark:text-gray-200 flex-1 break-words" title={ep.key}>
                {getPermissionLabel(ep.key, permDescMap.get(ep.key), t)}
              </span>
              {renderSourceBadge(ep.source)}
            </div>
          ))}
        </div>
      </div>

      <ConfirmActionModal
        open={Boolean(removeTargetId)}
        title={t('common.delete')}
        description={t('users.grant_delete_confirm')}
        confirmLabel={t('common.delete')}
        tone="danger"
        zIndexClass="z-[60]"
        onConfirm={() => {
          if (removeTargetId) setPendingDeletes(prev => new Set(prev).add(removeTargetId))
          setRemoveTargetId(null)
        }}
        onCancel={() => setRemoveTargetId(null)}
      />
    </div>
  )
}
