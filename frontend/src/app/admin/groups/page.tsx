'use client';

/**
 * EN: User group administration page managing group memberships and collective permission grants.
 * JA: 所属メンバーシップおよび集団パーミッション付与を管理するユーザーグループ管理ページ。
 */

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Plus, Users, Trash2, Pencil, Lock, X, Info } from 'lucide-react'
import toast from 'react-hot-toast'
import AppLayout from '@/components/layout/AppLayout'
import { groupApi, roleApi, userApi, serverApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { useAuth } from '@/contexts/AuthContext'
import { extractErrorMessage } from '@/lib/utils'
import { isServerScopedPermission } from '@/lib/permissions'
import Tooltip from '@/components/Tooltip'
import type { Group, Permission, Role, User } from '@/types'

interface ServerOption {
  id: string
  name: string
  display_name?: string
}

type GroupTab = 'basic' | 'members' | 'roles' | 'grants'

export default function GroupsPage() {
  const { t } = useI18n()
  const { hasPermission } = useAuth()
  const [groups, setGroups] = useState<Group[]>([])
  const [users, setUsers] = useState<User[]>([])
  const [roles, setRoles] = useState<Role[]>([])
  const [permMaster, setPermMaster] = useState<Permission[]>([])
  const [servers, setServers] = useState<ServerOption[]>([])
  const [loading, setLoading] = useState(false)
  const [showCreate, setShowCreate] = useState(false)
  const [editTarget, setEditTarget] = useState<Group | null>(null)
  const [activeTab, setActiveTab] = useState<GroupTab>('basic')

  const canCreate = hasPermission('group.create')
  const canUpdate = hasPermission('group.update')
  const canDelete = hasPermission('group.delete')
  const canManageMembers = hasPermission('group.manage_members')
  const canGrant = hasPermission('group.grant')
  const canEditAny = canUpdate || canManageMembers || canGrant

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await groupApi.list()
      setGroups(res.data as Group[])
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('groups.load_error'), t))
    } finally {
      setLoading(false)
    }
  }, [t])

  useEffect(() => { load() }, [load])

  // メンバー選択 / ロール選択 / 権限マスタ / サーバー選択用のマスタデータ
  useEffect(() => {
    Promise.allSettled([userApi.list(), roleApi.list(), roleApi.permissions(), serverApi.list()])
      .then(([u, r, p, s]) => {
        if (u.status === 'fulfilled') setUsers(u.value.data as User[])
        if (r.status === 'fulfilled') setRoles(r.value.data as Role[])
        if (p.status === 'fulfilled') setPermMaster(p.value.data as Permission[])
        if (s.status === 'fulfilled') setServers(s.value.data as ServerOption[])
      })
      .catch(() => {})
  }, [])

  const del = async (g: Group) => {
    if (!confirm(t('groups.delete_confirm_name', { name: g.name }))) return
    try {
      await groupApi.remove(g.id)
      toast.success(t('groups.delete_success'))
      load()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('groups.delete_error'), t))
    }
  }

  // 編集対象を開くときは最新の詳細 (メンバー / ロール / 個別権限) を
  // 取得してからモーダルへ渡す (一覧 API には含まれないため)。
  const openEdit = async (g: Group) => {
    try {
      const res = await groupApi.get(g.id)
      setEditTarget(res.data as Group)
    } catch {
      setEditTarget(g)
    }
    setShowCreate(false)
    setActiveTab('basic')
  }

  return (
    <AppLayout requiredPermission="group.read" title={t('groups.title')}>
      <div className="space-y-4">
        {/* 説明文と追加ボタンを別行に分離し、縦長画面での間延びを防ぐ */}
        <p className="text-sm text-gray-500 dark:text-gray-400">{t('groups.description')}</p>
        {canCreate && (
          <div className="flex justify-end">
            <motion.button
              whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
              onClick={() => { setEditTarget(null); setShowCreate(true); setActiveTab('basic') }}
              className="btn-puffy px-4 py-2.5 text-gray-700 font-bold text-sm flex items-center gap-2"
            >
              <Plus size={14} /> {t('groups.add_group')}
            </motion.button>
          </div>
        )}

        <div className="card-puffy p-4">
          {loading ? (
            <p className="text-sm text-gray-400 text-center py-6">{t('common.loading')}</p>
          ) : groups.length === 0 ? (
            <p className="text-sm text-gray-400 text-center py-6">{t('groups.no_groups')}</p>
          ) : (
            /**
 * EN: Enforce minimum table width ensuring horizontal scrolling on narrow screens.
 * JA: 狭小画面で横スクロールを保証するためテーブル最小幅を設定。
 */
            <div className="overflow-x-auto">
              <table className="w-full min-w-[720px] text-sm">
                <thead>
                  <tr className="text-left text-xs font-black text-gray-400 uppercase tracking-wider">
                    <th className="px-3 py-2">{t('groups.col_name')}</th>
                    <th className="px-3 py-2">{t('groups.col_description')}</th>
                    <th className="px-3 py-2">{t('groups.col_members')}</th>
                    <th className="px-3 py-2">{t('groups.col_roles')}</th>
                    <th className="px-3 py-2 text-right">{t('groups.col_actions')}</th>
                  </tr>
                </thead>
                <tbody>
                  {groups.map(g => (
                    <tr key={g.id} className="border-t border-pastel-blue/10 dark:border-dream-border">
                      <td className="px-3 py-2 font-bold text-gray-800 dark:text-white">
                        <span className="inline-flex items-center gap-1.5">
                          <Users size={14} className="text-blue-400" />
                          {g.name}
                        </span>
                      </td>
                      <td className="px-3 py-2 text-gray-600 dark:text-gray-300 max-w-[300px] truncate">
                        {g.description || <span className="text-gray-300">—</span>}
                      </td>
                      <td className="px-3 py-2 text-gray-600 dark:text-gray-300">{g.member_count}</td>
                      <td className="px-3 py-2 text-gray-600 dark:text-gray-300">{g.role_count}</td>
                      <td className="px-3 py-2 text-right">
                        <div className="inline-flex items-center gap-1">
                          {canEditAny && (
                            <button
                              onClick={() => openEdit(g)}
                              className="p-2 rounded-xl hover:bg-pastel-blue/20 text-blue-500"
                              title={t('groups.edit_modal_title')}
                            >
                              <Pencil size={14} />
                            </button>
                          )}
                          {canDelete && (
                            <button
                              onClick={() => del(g)}
                              className="p-2 rounded-xl hover:bg-red-50 dark:hover:bg-red-900/30 text-red-400"
                              title={t('groups.delete')}
                            >
                              <Trash2 size={14} />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      <AnimatePresence>
        {(showCreate || editTarget) && (
          <GroupEditModal
            group={showCreate ? null : editTarget}
            users={users}
            roles={roles}
            permMaster={permMaster}
            servers={servers}
            activeTab={activeTab}
            setActiveTab={setActiveTab}
            canUpdate={canUpdate}
            canManageMembers={canManageMembers}
            canGrant={canGrant}
            onClose={() => { setShowCreate(false); setEditTarget(null) }}
            onSaved={() => { setShowCreate(false); setEditTarget(null); load() }}
          />
        )}
      </AnimatePresence>
    </AppLayout>
  )
}

/**
 * EN: Staged pending permission grant queued for batch saving.
 * JA: 保存前に「付与」ボタンで積み上げる保留中の個別権限エントリ。
 */
interface PendingGroupGrant {
  tempId: string
  permission_key: string
  effect: 'allow' | 'deny'
  server_id: string | null
  expires_at: string | null
  reason: string
}

// ────────────────────────────────────────────────────────────
// グループ編集モーダル (タブ: 基本 / メンバー / ロール / 個別権限)
//
// ── グループ編集モーダル (メンバー/ロール/個別権限) ──
//   ・保存ボタンはモーダル下部の共通フッター 1 つに集約し、
//     キャンセルボタンを追加。どのタブからも常に操作できる。
//   ・基本情報 / メンバー / ロール / 個別権限の変更はすべて
//     ローカル state にステージングされ、保存ボタン押下時に
//     まとめて API へ送信される (編集モードで差分がある場合のみ送信)。
//   ・作成モード: 名称 + メンバー + ロールを POST /api/groups/ に同梱して
//     作成した後、保留中の個別権限を順次付与する。
//     (作成モードでも「個別権限」タブで付与予定を積めるようになった)
//   ・タブ切替は display:none 方式で DOM を維持し、ステージング中の
//     state が失われないようにする。
// ────────────────────────────────────────────────────────────
function GroupEditModal({
  group, users, roles, permMaster, servers, activeTab, setActiveTab,
  canUpdate, canManageMembers, canGrant, onClose, onSaved,
}: {
  group: Group | null
  users: User[]
  roles: Role[]
  permMaster: Permission[]
  servers: ServerOption[]
  activeTab: GroupTab
  setActiveTab: (t: GroupTab) => void
  canUpdate: boolean
  canManageMembers: boolean
  canGrant: boolean
  onClose: () => void
  onSaved: () => void
}) {
  const { t } = useI18n()
  const [name, setName] = useState(group?.name || '')
  const [description, setDescription] = useState(group?.description || '')
  const [submitting, setSubmitting] = useState(false)
  const [selectedMembers, setSelectedMembers] = useState<Set<string>>(new Set((group?.members || []).map(m => m.id)))
  const [selectedRoles, setSelectedRoles] = useState<Set<string>>(new Set((group?.roles || []).map(r => r.id)))
  // 個別権限フォーム (ユーザー管理の個別権限と同じ選択項目)
  const [grantKey, setGrantKey] = useState('')
  const [grantEffect, setGrantEffect] = useState<'allow' | 'deny'>('allow')
  const [scopeAll, setScopeAll] = useState(true)
  const [scopeServerId, setScopeServerId] = useState('')
  const [expiresAt, setExpiresAt] = useState('')
  const [reason, setReason] = useState('')
  // 保存待ちの個別権限変更 (追加 / 削除の保留)
  const [pendingAdds, setPendingAdds] = useState<PendingGroupGrant[]>([])
  const [pendingDeletes, setPendingDeletes] = useState<Set<string>>(new Set())
  const tempIdSeq = useRef(0)

  const isCreateMode = !group
  // サーバー依存キーのみスコープ (対象サーバー) を選択可能にする。
  const isScopedKey = isServerScopedPermission(grantKey)
  // 作成モードでも個別権限の「付与予定」を積める (作成直後に適用)。
  const canEditBasic = isCreateMode || canUpdate
  const canEditGrants = isCreateMode || canGrant
  const canEditMembers = isCreateMode || canManageMembers
  const canEditRoles = isCreateMode || canGrant

  const serverNameMap = useMemo(() => {
    const m: Record<string, string> = {}
    for (const s of servers) m[s.id] = s.display_name || s.name || s.id
    return m
  }, [servers])

  /**
 * EN: Active saved permissions excluding those marked for deletion.
 * JA: 保存済みの個別権限のうち、削除予定でないもの。
 */
  const visibleGrants = useMemo(
    () => (group?.permission_grants || []).filter(g => !pendingDeletes.has(g.id)),
    [group, pendingDeletes],
  )

  // ── 付与 / 削除は保留 (ステージング) のみ行う ─────────────

  /**
 * EN: Stage permission grant to pending list without calling API immediately.
 * JA: 即座にAPIを呼ばず保留リストへの追加と画面更新のみを行う。
 */
  const stageAdd = () => {
    if (!grantKey || !canEditGrants) return
    tempIdSeq.current += 1
    setPendingAdds(prev => [...prev, {
      tempId: `pending-${tempIdSeq.current}`,
      permission_key: grantKey,
      effect: grantEffect,
      server_id: isScopedKey && !scopeAll && scopeServerId ? scopeServerId : null,
      expires_at: expiresAt ? new Date(expiresAt).toISOString() : null,
      reason,
    }])
    setGrantKey(''); setGrantEffect('allow'); setScopeAll(true)
    setScopeServerId(''); setExpiresAt(''); setReason('')
  }

  /**
 * EN: Mark existing grant for deletion pending confirmation on save.
 * JA: 既存grantの削除を「削除予定」として保留する（保存時に確定）。
 */
  const stageRemove = (grantId: string) => {
    if (!confirm(t('groups.grant_delete_confirm'))) return
    setPendingDeletes(prev => new Set(prev).add(grantId))
  }

  /**
 * EN: Revert staged pending grant without API invocation.
 * JA: 保留中の追加を取り消す（API呼び出し不要）。
 */
  const unstageAdd = (tempId: string) => {
    setPendingAdds(prev => prev.filter(p => p.tempId !== tempId))
  }

  /**
 * EN: Check whether unsaved changes exist for discard confirmation.
 * JA: 未保存の変更があるかを確認する（キャンセル時の破棄確認用）。
 */
  const dirty = useMemo(() => {
    if (pendingAdds.length > 0 || pendingDeletes.size > 0) return true
    if (name !== (group?.name || '') || description !== (group?.description || '')) return true
    const curMembers = new Set((group?.members || []).map(m => m.id))
    if (curMembers.size !== selectedMembers.size ||
        Array.from(selectedMembers).some(id => !curMembers.has(id))) return true
    const curRoles = new Set((group?.roles || []).map(r => r.id))
    if (curRoles.size !== selectedRoles.size ||
        Array.from(selectedRoles).some(id => !curRoles.has(id))) return true
    return false
  }, [group, name, description, selectedMembers, selectedRoles, pendingAdds, pendingDeletes])

  /**
 * EN: Save all tab modifications in a single batched atomic operation.
 * JA: 全タブの変更内容をまとめて1回のアトミック操作で保存する。
 */
  const submitAll = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitting(true)
    try {
      if (isCreateMode) {
        const res = await groupApi.create({
          name,
          description,
          member_ids: Array.from(selectedMembers),
          role_ids: Array.from(selectedRoles),
        })
        const created = res?.data as Group | undefined
        // 作成直後に保留中の個別権限を付与する。
        if (created?.id) {
          for (const p of pendingAdds) {
            await groupApi.upsertPermissionGrant(created.id, {
              permission_key: p.permission_key,
              effect: p.effect,
              server_id: p.server_id,
              expires_at: p.expires_at,
              reason: p.reason,
            })
          }
        }
        toast.success(t('groups.create_success'))
      } else if (group) {
        const basicChanged = name !== (group.name || '') || description !== (group.description || '')
        if (canEditBasic && basicChanged) {
          await groupApi.update(group.id, { name, description })
        }
        const curMembers = new Set((group.members || []).map(m => m.id))
        const membersChanged =
          curMembers.size !== selectedMembers.size ||
          Array.from(selectedMembers).some(id => !curMembers.has(id))
        if (membersChanged) {
          await groupApi.setMembers(group.id, Array.from(selectedMembers))
        }
        const curRoles = new Set((group.roles || []).map(r => r.id))
        const rolesChanged =
          curRoles.size !== selectedRoles.size ||
          Array.from(selectedRoles).some(id => !curRoles.has(id))
        if (rolesChanged) {
          await groupApi.setRoles(group.id, Array.from(selectedRoles))
        }
        // 保留された個別権限の削除 → 追加をまとめて反映する。
        for (const grantId of Array.from(pendingDeletes)) {
          await groupApi.deletePermissionGrant(group.id, grantId)
        }
        for (const p of pendingAdds) {
          await groupApi.upsertPermissionGrant(group.id, {
            permission_key: p.permission_key,
            effect: p.effect,
            server_id: p.server_id,
            expires_at: p.expires_at,
            reason: p.reason,
          })
        }
        toast.success(t('groups.update_success'))
      }
      onSaved()
    } catch (err: any) {
      const fallback = isCreateMode ? t('groups.create_error') : t('groups.update_error')
      toast.error(extractErrorMessage(err, fallback, t))
    } finally {
      setSubmitting(false)
    }
  }

  /**
 * EN: Cancel editing prompting for confirmation only when unsaved changes exist.
 * JA: 未保存の変更がある場合のみ破棄確認ダイアログを表示して編集をキャンセルする。
 */
  const handleCancel = () => {
    if (dirty && !confirm(t('common.discard_confirm'))) return
    onClose()
  }

  const fmtDate = (iso?: string | null) => {
    if (!iso) return t('groups.grant_no_expiry')
    const d = new Date(iso)
    if (Number.isNaN(d.getTime())) return iso
    return d.toLocaleString()
  }

  const inputCls =
    'w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border ' +
    'dark:bg-dream-surface dark:text-white font-semibold focus:outline-none disabled:opacity-50'
  const inputSmCls =
    'w-full px-3 py-2 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border ' +
    'dark:bg-dream-surface dark:text-white text-sm font-semibold focus:outline-none disabled:opacity-50'

  // タブバー (タイトル下部に独立配置。ユーザー管理のモーダルと同構成)
  const TABS: { key: GroupTab; label: string }[] = [
    { key: 'basic', label: t('groups.tab_basic') },
    { key: 'members', label: t('groups.tab_members') },
    { key: 'roles', label: t('groups.tab_roles') },
    { key: 'grants', label: t('groups.tab_grants') },
  ]

  // フィールドラベル + ツールチップ (UserPermissionPanel と同じ部品)
  const FieldLabel = ({ label, tip }: { label: string; tip?: string }) => (
    <label className="mb-1 flex flex-wrap items-center gap-1 text-xs font-bold text-gray-500">
      <span className="break-words">{label}</span>
      <Tooltip text={tip || ''} />
    </label>
  )

  // 実効見通し: 選択中ロール (未保存の変更を含む) の権限 +
  // 個別権限 (保存済み - 削除予定 + 追加予定) の簡易合成プレビュー。
  // (あくまで表示用の見通しであり、最終的な強制はバックエンドが行う)
  const effectivePreview = useMemo(() => {
    const map = new Map<string, 'role' | 'grant_allow' | 'grant_deny'>()
    for (const r of roles) {
      if (!selectedRoles.has(r.id)) continue
      for (const k of r.permissions || []) map.set(k, 'role')
    }
    for (const g of visibleGrants) {
      if (!g.is_active) continue
      map.set(g.permission_key, g.effect === 'deny' ? 'grant_deny' : 'grant_allow')
    }
    for (const p of pendingAdds) {
      map.set(p.permission_key, p.effect === 'deny' ? 'grant_deny' : 'grant_allow')
    }
    return Array.from(map.entries())
      .map(([key, source]) => ({ key, source }))
      .sort((a, b) => a.key.localeCompare(b.key))
  }, [roles, selectedRoles, visibleGrants, pendingAdds])

  /**
 * EN: UI badge indicator denoting pending unsaved changes.
 * JA: 保留中（未保存）の変更状態を示すUIバッジコンポーネント。
 */
  const pendingBadge = (
    <span className="text-[10px] font-black px-1.5 py-0.5 rounded whitespace-nowrap bg-amber-100 text-amber-700">
      {t('common.unsaved')}
    </span>
  )

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}>
      <motion.div initial={{ scale: 0.9 }} animate={{ scale: 1 }} exit={{ scale: 0.9 }}
        className="card-puffy w-full max-w-2xl p-6 relative max-h-[90vh] flex flex-col">
        {/* 閉じるボタンを右上に配置 */}
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100" aria-label={t('common.cancel')}>
          <X size={18} />
        </button>
        <h2 className="text-xl font-black text-gray-800 dark:text-white mb-3 flex-shrink-0 pr-8">
          {group ? t('groups.edit_modal_title') : t('groups.create_modal_title')}
        </h2>

        {/* タブバー: タイトルの下に独立配置 (縦長画面でも間延びしない) */}
        <div className="flex flex-wrap gap-1 mb-4 flex-shrink-0 border-b border-pastel-blue/20 dark:border-dream-border">
          {TABS.map(tab => (
            <button key={tab.key} type="button" onClick={() => setActiveTab(tab.key)}
              className={`px-4 py-2 text-sm font-bold rounded-t-xl transition-colors ${
                activeTab === tab.key
                  ? 'bg-pastel-blue/20 dark:bg-dream-surface text-gray-800 dark:text-white border-b-2 border-pastel-blue'
                  : 'text-gray-400 hover:text-gray-600 dark:hover:text-gray-300'
              }`}>
              {tab.label}
            </button>
          ))}
        </div>

        {/* 保存 / キャンセルボタンを全タブ共通にするため、
            フォーム (type=submit) をタブコンテンツ全体に広げ、
            ボタン行をタブ表示の外 (下部) に配置する。
            各タブは display:none 方式で DOM を維持し、
            タブ切替でステージング中の state が失われないようにする。 */}
        <form onSubmit={submitAll} className="flex-1 flex flex-col min-h-0">
          <div className={`overflow-y-auto flex-1 pr-1 pb-1 ${activeTab === 'basic' ? '' : 'hidden'}`}>
            <div className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-gray-500 mb-1">{t('groups.name')}</label>
                <input type="text" required minLength={1} maxLength={64} value={name}
                  disabled={!canEditBasic}
                  onChange={e => setName(e.target.value)} className={`${inputCls} disabled:opacity-60`} />
              </div>
              <div>
                <label className="block text-xs font-bold text-gray-500 mb-1">{t('groups.description_field')}</label>
                <input type="text" maxLength={256} value={description}
                  disabled={!canEditBasic}
                  onChange={e => setDescription(e.target.value)} className={`${inputCls} disabled:opacity-60`} />
              </div>
            </div>
          </div>

          {/* メンバー選択は保存ボタンでまとめて保存される */}
          <div className={`overflow-y-auto flex-1 pr-1 pb-1 ${activeTab === 'members' ? '' : 'hidden'}`}>
            <div className="space-y-4">
              <p className="text-[11px] text-gray-400">
                {isCreateMode ? t('groups.members_hint_create') : t('groups.members_hint')}
              </p>
              <div className="border border-pastel-blue/20 dark:border-dream-border rounded-xl p-3 max-h-[260px] overflow-y-auto space-y-1">
                {users.map(u => {
                  const checked = selectedMembers.has(u.id)
                  return (
                    <label key={u.id} className={`flex items-center gap-2 py-1.5 px-2 rounded-lg ${canEditMembers ? 'hover:bg-pastel-blue/10 cursor-pointer' : 'opacity-70'}`}>
                      <input type="checkbox" checked={checked} disabled={!canEditMembers}
                        onChange={() => setSelectedMembers(prev => {
                          const n = new Set(prev)
                          if (n.has(u.id)) n.delete(u.id); else n.add(u.id)
                          return n
                        })}
                        className="mt-0.5" />
                      <span className="text-xs font-bold text-gray-700 dark:text-gray-200 flex-1">
                        {u.display_name || u.username}
                      </span>
                      <span className="text-[10px] text-gray-400">{u.username}</span>
                      {u.role === 'admin' && <Lock size={11} className="text-yellow-500" />}
                    </label>
                  )
                })}
                {users.length === 0 && <p className="text-xs text-gray-400">{t('groups.no_members')}</p>}
              </div>
              {/* EN: Changes across tabs are persisted together via the shared modal save button.
                  JA: 各タブの変更内容はモーダル下部の共通保存ボタンでまとめて保存する。 */}
              <p className="text-[11px] text-gray-400">{t('groups.tab_save_hint')}</p>
            </div>
          </div>

          {/* ロール選択は保存ボタンでまとめて保存される */}
          <div className={`overflow-y-auto flex-1 pr-1 pb-1 ${activeTab === 'roles' ? '' : 'hidden'}`}>
            <div className="space-y-4">
              <p className="text-[11px] text-gray-400">
                {isCreateMode ? t('groups.members_hint_create') : t('groups.roles_hint')}
              </p>
              <div className="border border-pastel-blue/20 dark:border-dream-border rounded-xl p-3 max-h-[260px] overflow-y-auto space-y-1">
                {roles.map(r => {
                  const checked = selectedRoles.has(r.id)
                  return (
                    <label key={r.id} className={`flex items-center gap-2 py-1.5 px-2 rounded-lg ${canEditRoles ? 'hover:bg-pastel-blue/10 cursor-pointer' : 'opacity-70'}`}>
                      <input type="checkbox" checked={checked} disabled={!canEditRoles || (r.is_system_role && r.name === 'admin')}
                        onChange={() => setSelectedRoles(prev => {
                          const n = new Set(prev)
                          if (n.has(r.id)) n.delete(r.id); else n.add(r.id)
                          return n
                        })}
                        className="mt-0.5" />
                      <span className="text-xs font-bold text-gray-700 dark:text-gray-200 flex-1">
                        {r.name}
                      </span>
                      {r.is_system_role && (
                        <span className="inline-flex items-center gap-1 text-[10px] font-black px-1.5 py-0.5 rounded bg-yellow-100 text-yellow-700">
                          <Lock size={9} /> {t('roles.system_role_short')}
                        </span>
                      )}
                    </label>
                  )
                })}
                {roles.length === 0 && <p className="text-xs text-gray-400">{t('groups.no_roles_assigned')}</p>}
              </div>
              {/* EN: Changes across tabs are persisted together via the shared modal save button.
                  JA: 各タブの変更内容はモーダル下部の共通保存ボタンでまとめて保存する。 */}
              <p className="text-[11px] text-gray-400">{t('groups.tab_save_hint')}</p>
              {effectivePreview.length > 0 && (
                <div>
                  <label className="block text-xs font-bold text-gray-500 mb-1">{t('groups.role_permissions_label')}</label>
                  <div className="border border-pastel-blue/20 dark:border-dream-border rounded-xl p-2 max-h-[160px] overflow-y-auto space-y-1">
                    {Array.from(new Set(
                      roles.filter(r => selectedRoles.has(r.id)).flatMap(r => r.permissions || []),
                    )).sort().map(k => (
                      <div key={k} className="flex items-center gap-2 px-2 py-1 rounded-lg text-xs">
                        <span className="w-2 h-2 rounded-full flex-shrink-0 bg-cyan-400" />
                        <span className="font-bold text-gray-700 dark:text-gray-200 flex-1 break-words" title={k}>
                          {permLabelInline(k, permMaster, t)}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* 個別権限タブ: 付与押下時点では表示のみ更新し、
              保存ボタンで初めて API へ保存する。作成モードでも付与予定を積める。 */}
          <div className={`overflow-y-auto flex-1 pr-1 pb-1 ${activeTab === 'grants' ? '' : 'hidden'}`}>
            <div className="space-y-4">
              <p className="text-[11px] text-gray-400">{t('groups.grants_hint')}</p>

              {/* 付与フォーム (対象サーバー / 有効期限 / 理由を含む)
                  親フォームとの入れ子を避けるため div + type="button" で構成 */}
              {canEditGrants && (
                <div className="space-y-2 border border-pastel-blue/20 dark:border-dream-border rounded-xl p-3">
                  <label className="block text-xs font-bold text-gray-500">{t('groups.grant_add_section')}</label>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    <div>
                      <FieldLabel label={t('groups.grant_field_permission')} tip={t('groups.grant_field_permission_tip')} />
                      <select value={grantKey} onChange={e => { setGrantKey(e.target.value); setScopeAll(true); setScopeServerId('') }}
                        className={inputSmCls}>
                        <option value="">{t('groups.grant_permission_placeholder')}</option>
                        {permMaster.map(p => (
                          <option key={p.id} value={p.key} title={p.key}>{permLabelInline(p.key, permMaster, t)}</option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <FieldLabel label={t('groups.grant_field_effect')} tip={t('groups.grant_field_effect_tip')} />
                      <select value={grantEffect} onChange={e => setGrantEffect(e.target.value as 'allow' | 'deny')}
                        className={inputSmCls}>
                        <option value="allow">{t('groups.grant_effect_allow')}</option>
                        <option value="deny">{t('groups.grant_effect_deny')}</option>
                      </select>
                    </div>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    <div>
                      <FieldLabel label={t('groups.grant_field_scope')} tip={t('groups.grant_field_scope_tip')} />
                      <select value={scopeAll ? '*' : scopeServerId}
                        onChange={e => {
                          if (e.target.value === '*') { setScopeAll(true); setScopeServerId('') }
                          else { setScopeAll(false); setScopeServerId(e.target.value) }
                        }}
                        disabled={!isScopedKey} className={inputSmCls}>
                        <option value="*">{t('groups.grant_scope_all')}</option>
                        {servers.map(s => (
                          <option key={s.id} value={s.id}>{s.display_name || s.name}</option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <FieldLabel label={t('groups.grant_field_expires')} tip={t('groups.grant_field_expires_tip')} />
                      <input type="datetime-local" value={expiresAt}
                        onChange={e => setExpiresAt(e.target.value)} className={inputSmCls} />
                    </div>
                  </div>
                  <div>
                    <FieldLabel label={t('groups.grant_field_reason')} tip={t('groups.grant_field_reason_tip')} />
                    <input type="text" value={reason} onChange={e => setReason(e.target.value)}
                      placeholder={t('groups.grant_reason_placeholder')} className={inputSmCls} />
                  </div>
                  {/* 付与押下時点では表示のみ更新。保存はモーダル下部の
                      保存ボタンで行う旨の案内を併記する。 */}
                  <div className="flex flex-wrap items-center gap-2">
                    <button type="button" onClick={stageAdd} disabled={submitting || !grantKey}
                      className="btn-puffy px-4 py-2 text-gray-700 font-bold text-sm flex items-center gap-2 disabled:opacity-60">
                      <Plus size={14} /> {t('groups.grant_add_btn')}
                    </button>
                    <p className="text-[11px] text-gray-400">{t('groups.grants_pending_hint')}</p>
                  </div>
                </div>
              )}
              {isCreateMode && (
                <p className="text-[11px] text-gray-500 dark:text-gray-400 inline-flex items-start gap-1.5">
                  <Info size={12} className="mt-0.5 flex-shrink-0" />
                  {t('groups.grants_create_mode_hint')}
                </p>
              )}

              {/* 付与中の個別権限 (保存済み - 削除予定 + 追加予定) */}
              <div>
                <label className="block text-xs font-bold text-gray-500 mb-1">{t('groups.grants_section_label')}</label>
                {visibleGrants.length === 0 && pendingAdds.length === 0 ? (
                  <p className="text-xs text-gray-400">{t('groups.grants_empty')}</p>
                ) : (
                  <div className="border border-pastel-blue/20 dark:border-dream-border rounded-xl p-2 max-h-[220px] overflow-y-auto space-y-1">
                    {visibleGrants.map(g => (
                      <div key={g.id} className={`flex items-center gap-2 px-2 py-1.5 rounded-lg text-xs ${g.is_active ? '' : 'opacity-50'}`}>
                        <span className={`text-[10px] font-black px-1.5 py-0.5 rounded ${g.effect === 'deny' ? 'bg-red-100 text-red-700' : 'bg-green-100 text-green-700'}`}>
                          {g.effect === 'deny' ? t('groups.grant_effect_deny') : t('groups.grant_effect_allow')}
                        </span>
                        <span className="font-bold text-gray-700 dark:text-gray-200 flex-1 break-words" title={g.permission_key}>
                          {permLabelInline(g.permission_key, permMaster, t)}
                        </span>
                        <span className="text-gray-400 truncate max-w-[90px]" title={g.server_name || t('groups.grant_scope_all')}>
                          {g.server_name || t('groups.grant_scope_all')}
                        </span>
                        <span className="text-gray-400 whitespace-nowrap">{fmtDate(g.expires_at)}</span>
                        {g.reason && <span className="text-gray-400 truncate max-w-[100px]" title={g.reason}>{g.reason}</span>}
                        {!g.is_active && <span className="text-[10px] font-black text-gray-500">{t('groups.grant_expired')}</span>}
                        {canEditGrants && (
                          <button type="button" onClick={() => stageRemove(g.id)}
                            className="p-1 rounded hover:bg-red-50 text-red-400" aria-label={t('common.delete')}>
                            <Trash2 size={13} />
                          </button>
                        )}
                      </div>
                    ))}
                    {/* 保留中の追加行 (未保存バッジ付き。× で取り消し可) */}
                    {pendingAdds.map(p => (
                      <div key={p.tempId} className="flex items-center gap-2 px-2 py-1.5 rounded-lg text-xs bg-amber-50/60 dark:bg-amber-900/10">
                        <span className={`text-[10px] font-black px-1.5 py-0.5 rounded ${p.effect === 'deny' ? 'bg-red-100 text-red-700' : 'bg-green-100 text-green-700'}`}>
                          {p.effect === 'deny' ? t('groups.grant_effect_deny') : t('groups.grant_effect_allow')}
                        </span>
                        <span className="font-bold text-gray-700 dark:text-gray-200 flex-1 break-words" title={p.permission_key}>
                          {permLabelInline(p.permission_key, permMaster, t)}
                        </span>
                        <span className="text-gray-400 truncate max-w-[90px]"
                          title={p.server_id ? (serverNameMap[p.server_id] || p.server_id) : t('groups.grant_scope_all')}>
                          {p.server_id ? (serverNameMap[p.server_id] || p.server_id) : t('groups.grant_scope_all')}
                        </span>
                        <span className="text-gray-400 whitespace-nowrap">{fmtDate(p.expires_at)}</span>
                        {p.reason && <span className="text-gray-400 truncate max-w-[100px]" title={p.reason}>{p.reason}</span>}
                        {pendingBadge}
                        {canEditGrants && (
                          <button type="button" onClick={() => unstageAdd(p.tempId)}
                            className="p-1 rounded hover:bg-red-50 text-red-400" aria-label={t('common.delete')}>
                            <Trash2 size={13} />
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* 実効見通し (選択中ロール + 個別権限の保留分を含む合成プレビュー) */}
              <div>
                <label className="block text-xs font-bold text-gray-500 mb-1">{t('groups.effective_section_label')}</label>
                <p className="text-[11px] text-gray-400 mb-1">{t('groups.effective_hint')}</p>
                {effectivePreview.length === 0 ? (
                  <p className="text-xs text-gray-400">{t('groups.grants_empty')}</p>
                ) : (
                  <div className="border border-pastel-blue/20 dark:border-dream-border rounded-xl p-2 max-h-[220px] overflow-y-auto space-y-1">
                    {effectivePreview.map(ep => (
                      <div key={ep.key} className="flex items-center gap-2 px-2 py-1 rounded-lg text-xs">
                        <span className={`w-2 h-2 rounded-full flex-shrink-0 ${ep.source === 'grant_deny' ? 'bg-red-400' : 'bg-green-400'}`} />
                        <span className="font-bold text-gray-700 dark:text-gray-200 flex-1 break-words" title={ep.key}>
                          {permLabelInline(ep.key, permMaster, t)}
                        </span>
                        <span className={`text-[10px] font-black px-1.5 py-0.5 rounded whitespace-nowrap ${
                          ep.source === 'role' ? 'bg-blue-100 text-blue-700'
                          : ep.source === 'grant_allow' ? 'bg-green-100 text-green-700'
                          : 'bg-red-100 text-red-700'
                        }`}>
                          {ep.source === 'role' ? t('groups.source_role')
                            : ep.source === 'grant_allow' ? t('groups.source_grant_allow')
                            : t('groups.source_grant_deny')}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* 保存 / キャンセルボタン: 基本 / メンバー / ロール / 個別権限の
              どのタブでも常に表示される共通フッター。
              (基本情報 + メンバー + ロール + 個別権限の保留分をまとめて保存) */}
          <div className="pt-3 mt-2 flex-shrink-0 border-t border-pastel-blue/20 dark:border-dream-border flex gap-2">
            <button type="button" onClick={handleCancel} disabled={submitting}
              className="flex-1 py-3 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border text-gray-600 dark:text-gray-300 font-black hover:bg-pastel-blue/10 dark:hover:bg-dream-surface disabled:opacity-60">
              {t('common.cancel')}
            </button>
            <button type="submit" disabled={submitting || !name}
              className="flex-1 btn-puffy py-3 text-gray-700 font-black disabled:opacity-60">
              {submitting ? t('common.saving') : t('groups.save_btn')}
            </button>
          </div>
        </form>
      </motion.div>
    </motion.div>
  )
}

// 権限の表示名: perm_desc.* i18n キー → DB description → キー自体
function permLabelInline(key: string, permMaster: Permission[], t: (k: string, p?: any) => string): string {
  const master = permMaster.find(p => p.key === key)
  if (master) {
    const localized = t(`perm_desc.${master.key}`)
    return localized !== `perm_desc.${master.key}` ? localized : (master.description || master.key)
  }
  const localized = t(`perm_desc.${key}`)
  return localized !== `perm_desc.${key}` ? localized : key
}
