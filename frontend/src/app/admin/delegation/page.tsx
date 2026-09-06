'use client'
/**
 * 委任管理画面 (/admin/delegation)
 *
 * ・委任ルール一覧 (委任元 / 委任先 / 制限内容)
 * ・委任ルールの新規作成 / 編集 / 削除
 * ・自分の委任内容の確認 (ログイン中ユーザー)
 *
 * 権限は delegation.read / create / update / delete に基づく。
 * 既存 admin ユーザーは全アクションが実行可能。
 * 委任制約の強制はバックエンド (services/delegation_service.py +
 * routers/users.py / routers/groups.py) が行う。
 *
 * ▼ 今回の改修:
 *   [改修⑧] 追加 / 編集モーダルの右上に ✕ 閉じるボタンを新設
 *     (これまでタイトルのみで閉じる手段が背景クリックだけだった)。
 *   [改修⑨] 編集時にも委任先 (delegatee) を変更可能にする。
 *     変更がある場合のみ PATCH に delegatee_id を同梱する
 *     (バックエンド routers/delegation.py で存在チェック / admin 禁止 /
 *      自分自身禁止 / 重複禁止を検証)。
 *   [改修⑩] 委任ルール一覧テーブルに最小幅 (min-w-[960px]) を設定し、
 *     スマホ等の縦長画面ではユーザー管理 / ロール管理と同様に
 *     横スクロールで表示する (縦に間延びさせない)。
 *
 * ▼ 今回の改修 (改修⑤):
 *   委任ルール追加 / 編集モーダル下部の保存ボタンに加えてキャンセルボタンを追加した。
 *   キャンセルは変更を保存せずモーダルを閉じるだけ (API は呼ばない)。
 *   文言はすべて i18n キー (ja_JP / en_US) 経由でハードコーディングなし。
 */
import { useCallback, useEffect, useMemo, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Plus, Trash2, Pencil, Info, X } from 'lucide-react'
import toast from 'react-hot-toast'
import AppLayout from '@/components/layout/AppLayout'
import { delegationApi, roleApi, serverApi, userApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { useAuth } from '@/contexts/AuthContext'
import { extractErrorMessage } from '@/lib/utils'
import type { DelegationRule, DelegationSummary, Permission, Role, User } from '@/types'

export default function DelegationPage() {
  const { t } = useI18n()
  const { hasPermission } = useAuth()
  const [rules, setRules] = useState<DelegationRule[]>([])
  const [users, setUsers] = useState<User[]>([])
  const [roles, setRoles] = useState<Role[]>([])
  const [permMaster, setPermMaster] = useState<Permission[]>([])
  const [servers, setServers] = useState<{ id: string; name: string; display_name?: string }[]>([])
  const [mySummary, setMySummary] = useState<DelegationSummary | null>(null)
  const [loading, setLoading] = useState(false)
  const [showCreate, setShowCreate] = useState(false)
  const [editTarget, setEditTarget] = useState<DelegationRule | null>(null)

  const canCreate = hasPermission('delegation.create')
  const canUpdate = hasPermission('delegation.update')
  const canDelete = hasPermission('delegation.delete')

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [ruleRes, mineRes] = await Promise.all([delegationApi.list(), delegationApi.mine()])
      setRules(ruleRes.data as DelegationRule[])
      setMySummary(mineRes.data as DelegationSummary)
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('delegation.load_error'), t))
    } finally {
      setLoading(false)
    }
  }, [t])

  useEffect(() => { load() }, [load])

  useEffect(() => {
    Promise.allSettled([userApi.list(), roleApi.list(), roleApi.permissions(), serverApi.list()])
      .then(([u, r, p, s]) => {
        if (u.status === 'fulfilled') setUsers(u.value.data as User[])
        if (r.status === 'fulfilled') setRoles(r.value.data as Role[])
        if (p.status === 'fulfilled') setPermMaster(p.value.data as Permission[])
        if (s.status === 'fulfilled') setServers(s.value.data as { id: string; name: string; display_name?: string }[])
      })
      .catch(() => {})
  }, [])

  const usernameMap = useMemo(() => {
    const m: Record<string, string> = {}
    for (const u of users) m[u.id] = u.display_name || u.username
    return m
  }, [users])

  const serverNameMap = useMemo(() => {
    const m: Record<string, string> = {}
    for (const s of servers) m[s.id] = s.display_name || s.name || s.id
    return m
  }, [servers])

  const del = async (r: DelegationRule) => {
    if (!confirm(t('delegation.delete_confirm'))) return
    try {
      await delegationApi.remove(r.id)
      toast.success(t('delegation.delete_success'))
      load()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('delegation.delete_error'), t))
    }
  }

  const renderServers = (ids: string[]) => {
    if (ids.includes('*')) return t('delegation.all_servers')
    if (ids.length === 0) return '—'
    return ids.map(id => serverNameMap[id] || id).join(', ')
  }

  return (
    <AppLayout title={t('delegation.title')}>
      <div className="space-y-4">
        {/* 説明文と追加ボタンは別行 (縦長画面での間延び防止) */}
        <p className="text-sm text-gray-500 dark:text-gray-400">{t('delegation.description')}</p>
        {canCreate && (
          <div className="flex justify-end">
            <motion.button
              whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
              onClick={() => { setEditTarget(null); setShowCreate(true) }}
              className="btn-puffy px-4 py-2.5 text-gray-700 font-bold text-sm flex items-center gap-2"
            >
              <Plus size={14} /> {t('delegation.add_rule')}
            </motion.button>
          </div>
        )}

        {/* 自分への委任内容 */}
        {mySummary && mySummary.active && (
          <div className="card-puffy p-4 flex flex-wrap items-center gap-x-6 gap-y-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-black text-gray-700 dark:text-gray-200">
              <Info size={13} className="text-blue-400" /> {t('delegation.my_delegation')}
            </span>
            <span className="text-xs text-gray-500 dark:text-gray-300">
              {t('delegation.my_max_level', { level: mySummary.max_permission_level })}
            </span>
            <span className="text-xs text-gray-500 dark:text-gray-300">
              {t('delegation.my_roles_count', { count: mySummary.allowed_role_ids.length })}
            </span>
            <span className="text-xs text-gray-500 dark:text-gray-300">
              {t('delegation.my_permissions_count', { count: mySummary.allowed_permission_keys.length })}
            </span>
            <span className="text-xs text-gray-500 dark:text-gray-300">
              {t('delegation.my_servers', {
                servers: mySummary.allowed_server_ids.includes('*')
                  ? t('delegation.my_servers_all')
                  : mySummary.allowed_server_ids.map(id => serverNameMap[id] || id).join(', ') || '—',
              })}
            </span>
          </div>
        )}

        <div className="card-puffy p-4">
          {loading ? (
            <p className="text-sm text-gray-400 text-center py-6">{t('common.loading')}</p>
          ) : rules.length === 0 ? (
            <p className="text-sm text-gray-400 text-center py-6">{t('delegation.no_rules')}</p>
          ) : (
            /* [改修⑩] 最小幅を確保して横スクロールにする (ユーザー / ロール管理と同仕様) */
            <div className="overflow-x-auto">
              <table className="w-full min-w-[960px] text-sm">
                <thead>
                  <tr className="text-left text-xs font-black text-gray-400 uppercase tracking-wider">
                    <th className="px-3 py-2">{t('delegation.col_granter')}</th>
                    <th className="px-3 py-2">{t('delegation.col_delegatee')}</th>
                    <th className="px-3 py-2">{t('delegation.col_max_level')}</th>
                    <th className="px-3 py-2">{t('delegation.col_roles')}</th>
                    <th className="px-3 py-2">{t('delegation.col_permissions')}</th>
                    <th className="px-3 py-2">{t('delegation.col_servers')}</th>
                    <th className="px-3 py-2 text-right">{t('delegation.col_actions')}</th>
                  </tr>
                </thead>
                <tbody>
                  {rules.map(r => (
                    <tr key={r.id} className="border-t border-pastel-blue/10 dark:border-dream-border">
                      <td className="px-3 py-2 font-bold text-gray-800 dark:text-white">{usernameMap[r.granter_id] || r.granter_name}</td>
                      <td className="px-3 py-2 font-bold text-gray-800 dark:text-white">{usernameMap[r.delegatee_id] || r.delegatee_name}</td>
                      <td className="px-3 py-2 text-gray-600 dark:text-gray-300">{r.max_permission_level}</td>
                      <td className="px-3 py-2 text-xs text-gray-600 dark:text-gray-300 max-w-[160px] truncate" title={(r.allowed_roles || []).map(x => x.name).join(', ')}>
                        {r.allowed_roles && r.allowed_roles.length > 0 ? r.allowed_roles.map(x => x.name).join(', ') : '—'}
                      </td>
                      <td className="px-3 py-2 text-xs text-gray-600 dark:text-gray-300 max-w-[160px] truncate" title={r.allowed_permission_keys.join(', ')}>
                        {r.allowed_permission_keys.length > 0 ? t('delegation.permissions_count', { count: r.allowed_permission_keys.length }) : '—'}
                      </td>
                      <td className="px-3 py-2 text-xs text-gray-600 dark:text-gray-300">
                        {renderServers(r.allowed_server_ids)}
                      </td>
                      <td className="px-3 py-2 text-right">
                        <div className="inline-flex items-center gap-1">
                          {canUpdate && (
                            <button onClick={() => { setShowCreate(false); setEditTarget(r) }}
                              className="p-2 rounded-xl hover:bg-pastel-blue/20 text-blue-500"
                              title={t('delegation.edit_modal_title')}>
                              <Pencil size={14} />
                            </button>
                          )}
                          {canDelete && (
                            <button onClick={() => del(r)}
                              className="p-2 rounded-xl hover:bg-red-50 dark:hover:bg-red-900/30 text-red-400"
                              title={t('common.delete')}>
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
          <DelegationEditModal
            rule={showCreate ? null : editTarget}
            users={users}
            roles={roles}
            permMaster={permMaster}
            servers={servers}
            onClose={() => { setShowCreate(false); setEditTarget(null) }}
            onSaved={() => { setShowCreate(false); setEditTarget(null); load() }}
          />
        )}
      </AnimatePresence>
    </AppLayout>
  )
}

// ────────────────────────────────────────────────────────────
// 委任ルール編集モーダル
// ────────────────────────────────────────────────────────────
function DelegationEditModal({
  rule, users, roles, permMaster, servers, onClose, onSaved,
}: {
  rule: DelegationRule | null
  users: User[]
  roles: Role[]
  permMaster: Permission[]
  servers: { id: string; name: string; display_name?: string }[]
  onClose: () => void
  onSaved: () => void
}) {
  const { t } = useI18n()
  const [delegateeId, setDelegateeId] = useState(rule?.delegatee_id || '')
  const [maxLevel, setMaxLevel] = useState(rule?.max_permission_level ?? 100)
  const [roleIds, setRoleIds] = useState<Set<string>>(new Set(rule?.allowed_role_ids || []))
  const [permKeys, setPermKeys] = useState<Set<string>>(new Set(rule?.allowed_permission_keys || []))
  const [allServers, setAllServers] = useState<boolean>(rule ? (rule.allowed_server_ids || []).includes('*') : true)
  const [serverIds, setServerIds] = useState<Set<string>>(new Set((rule?.allowed_server_ids || []).filter(x => x !== '*')))
  const [submitting, setSubmitting] = useState(false)

  const inputCls =
    'w-full px-3 py-2 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border ' +
    'dark:bg-dream-surface dark:text-white text-sm font-semibold focus:outline-none disabled:opacity-50'

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitting(true)
    try {
      const payload: any = {
        max_permission_level: Number(maxLevel) || 100,
        allowed_role_ids: Array.from(roleIds),
        allowed_permission_keys: Array.from(permKeys),
        allowed_server_ids: allServers ? ['*'] : Array.from(serverIds),
      }
      if (rule) {
        // [改修⑨] 委任先が変更されている場合のみ delegatee_id を同梱する。
        if (delegateeId && delegateeId !== rule.delegatee_id) {
          payload.delegatee_id = delegateeId
        }
        await delegationApi.update(rule.id, payload)
        toast.success(t('delegation.update_success'))
      } else {
        payload.delegatee_id = delegateeId
        await delegationApi.create(payload)
        toast.success(t('delegation.create_success'))
      }
      onSaved()
    } catch (err: any) {
      const fallback = rule ? t('delegation.update_error') : t('delegation.create_error')
      toast.error(extractErrorMessage(err, fallback, t))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}>
      <motion.div initial={{ scale: 0.9 }} animate={{ scale: 1 }} exit={{ scale: 0.9 }}
        className="card-puffy w-full max-w-2xl p-6 relative max-h-[90vh] overflow-y-auto">
        {/* [改修⑧] 閉じるボタンを右上に新設 */}
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100" aria-label={t('common.cancel')}>
          <X size={18} />
        </button>
        <h2 className="text-xl font-black text-gray-800 dark:text-white mb-3 pr-8">
          {rule ? t('delegation.edit_modal_title') : t('delegation.create_modal_title')}
        </h2>
        <form onSubmit={submit} className="space-y-4">
          {/* [改修⑨] 委任先は編集時も変更可能 */}
          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">{t('delegation.delegatee_label')}</label>
            <select required value={delegateeId} onChange={e => setDelegateeId(e.target.value)} className={inputCls}>
              <option value="">—</option>
              {users.filter(u => u.role !== 'admin').map(u => (
                <option key={u.id} value={u.id}>{u.display_name || u.username} ({u.username})</option>
              ))}
            </select>
            <p className="text-[11px] text-gray-400 mt-1">
              {rule ? t('delegation.delegatee_hint_edit') : t('delegation.delegatee_hint')}
            </p>
          </div>

          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">{t('delegation.max_level_label')}</label>
            <input type="number" min={1} max={100} value={maxLevel}
              onChange={e => setMaxLevel(Number(e.target.value))} className={inputCls} />
            <p className="text-[11px] text-gray-400 mt-1">{t('delegation.max_level_hint')}</p>
          </div>

          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">{t('delegation.allowed_roles_label')}</label>
            <div className="border border-pastel-blue/20 dark:border-dream-border rounded-xl p-2 max-h-[160px] overflow-y-auto space-y-1">
              {roles.filter(r => !(r.is_system_role && r.name === 'admin')).map(r => (
                <label key={r.id} className="flex items-center gap-2 py-1 px-2 rounded-lg hover:bg-pastel-blue/10 cursor-pointer">
                  <input type="checkbox" checked={roleIds.has(r.id)}
                    onChange={() => setRoleIds(prev => {
                      const n = new Set(prev)
                      if (n.has(r.id)) n.delete(r.id); else n.add(r.id)
                      return n
                    })} className="mt-0.5" />
                  <span className="text-xs font-bold text-gray-700 dark:text-gray-200 flex-1">{r.name}</span>
                </label>
              ))}
            </div>
            <p className="text-[11px] text-gray-400 mt-1">{t('delegation.allowed_roles_hint')}</p>
          </div>

          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">{t('delegation.allowed_permissions_label')}</label>
            <div className="border border-pastel-blue/20 dark:border-dream-border rounded-xl p-2 max-h-[180px] overflow-y-auto space-y-1">
              {permMaster.map(p => {
                const localized = t(`perm_desc.${p.key}`)
                const label = localized !== `perm_desc.${p.key}` ? localized : (p.description || p.key)
                return (
                  <label key={p.key} className="flex items-center gap-2 py-1 px-2 rounded-lg hover:bg-pastel-blue/10 cursor-pointer">
                    <input type="checkbox" checked={permKeys.has(p.key)}
                      onChange={() => setPermKeys(prev => {
                        const n = new Set(prev)
                        if (n.has(p.key)) n.delete(p.key); else n.add(p.key)
                        return n
                      })} className="mt-0.5" />
                    <span className="text-xs font-bold text-gray-700 dark:text-gray-200 flex-1 break-words" title={p.key}>{label}</span>
                  </label>
                )
              })}
            </div>
            <p className="text-[11px] text-gray-400 mt-1">{t('delegation.allowed_permissions_hint')}</p>
          </div>

          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">{t('delegation.allowed_servers_label')}</label>
            <label className="flex items-center gap-2 py-1 text-sm text-gray-700 dark:text-gray-200 cursor-pointer">
              <input type="checkbox" checked={allServers}
                onChange={e => { setAllServers(e.target.checked); if (e.target.checked) setServerIds(new Set()) }} />
              {t('delegation.all_servers')}
            </label>
            {!allServers && (
              <div className="border border-pastel-blue/20 dark:border-dream-border rounded-xl p-2 max-h-[140px] overflow-y-auto space-y-1">
                {servers.map(s => (
                  <label key={s.id} className="flex items-center gap-2 py-1 px-2 rounded-lg hover:bg-pastel-blue/10 cursor-pointer">
                    <input type="checkbox" checked={serverIds.has(s.id)}
                      onChange={() => setServerIds(prev => {
                        const n = new Set(prev)
                        if (n.has(s.id)) n.delete(s.id); else n.add(s.id)
                        return n
                      })} className="mt-0.5" />
                    <span className="text-xs font-bold text-gray-700 dark:text-gray-200 flex-1">{s.display_name || s.name}</span>
                  </label>
                ))}
              </div>
            )}
            <p className="text-[11px] text-gray-400 mt-1">{t('delegation.allowed_servers_hint')}</p>
          </div>

          {/* [改修⑤] 保存ボタンに加えてキャンセルボタンを追加
              (キャンセルは変更を保存せずモーダルを閉じる)。 */}
          <div className="flex gap-2">
            <button type="button" onClick={onClose} disabled={submitting}
              className="flex-1 py-3 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border text-gray-600 dark:text-gray-300 font-black hover:bg-pastel-blue/10 dark:hover:bg-dream-surface disabled:opacity-60">
              {t('common.cancel')}
            </button>
            <button type="submit" disabled={submitting || !delegateeId}
              className="flex-1 btn-puffy py-3 text-gray-700 font-black disabled:opacity-60">
              {submitting ? t('common.saving') : t('delegation.save_btn')}
            </button>
          </div>
        </form>
      </motion.div>
    </motion.div>
  )
}
