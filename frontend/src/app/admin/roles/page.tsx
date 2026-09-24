'use client'
/**
 * [今回追加] ロール管理画面 (/admin/roles)
 *
 * ・ロール一覧 (システムロール優先 / name 昇順)
 * ・新規作成 / 編集 / 削除 モーダル起動
 * ・詳細 (permissions / user_count) はテーブル内に展開表示
 *
 * 権限は role.read / role.create / role.update / role.delete に基づく。
 * 既存 admin ユーザーは全アクションが実行可能。
 */
import { useCallback, useEffect, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Plus, ShieldCheck, Trash2, Pencil, Lock } from 'lucide-react'
import toast from 'react-hot-toast'
import AppLayout from '@/components/layout/AppLayout'
import { roleApi, serverApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { useAuth } from '@/contexts/AuthContext'
import { extractErrorMessage } from '@/lib/utils'
import type { Role } from '@/types'
import RoleEditModal from '@/components/roles/RoleEditModal'

export default function RolesPage() {
  const { t } = useI18n()
  const { hasPermission } = useAuth()
  const [roles, setRoles] = useState<Role[]>([])
  const [showCreate, setShowCreate] = useState(false)
  const [editTarget, setEditTarget] = useState<Role | null>(null)
  const [loading, setLoading] = useState(false)

  const canCreate = hasPermission('role.create')
  const canUpdate = hasPermission('role.update')
  const canDelete = hasPermission('role.delete')

  // [今回改修] サーバー一覧 (アクセス可能サーバーの名前解決用) を取得する。
  const [serverNameMap, setServerNameMap] = useState<Record<string, string>>({})

  useEffect(() => {
    serverApi.list()
      .then(res => {
        const m: Record<string, string> = {}
        for (const s of res.data as any[]) m[s.id] = s.display_name || s.name || s.id
        setServerNameMap(m)
      })
      .catch(() => {})
  }, [])

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await roleApi.list()
      setRoles(res.data as Role[])
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('roles.load_error'), t))
    } finally {
      setLoading(false)
    }
  }, [t])

  useEffect(() => { load() }, [load])

  const del = async (r: Role) => {
    if (r.is_system_role) {
      toast.error(t('roles.error_cannot_delete_system'))
      return
    }
    if (!confirm(t('roles.delete_confirm_name', { name: r.name }))) return
    try {
      await roleApi.remove(r.id)
      toast.success(t('roles.delete_success'))
      load()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('roles.delete_error'), t))
    }
  }

  return (
    <AppLayout title={t('roles.title')}>
      <div className="space-y-4">
        <div className="flex items-center gap-2">
          <p className="text-sm text-gray-500 dark:text-gray-400">
            {t('roles.description')}
          </p>
          {canCreate && (
            <motion.button
              whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
              onClick={() => setShowCreate(true)}
              className="btn-puffy px-4 py-2.5 text-gray-700 font-bold text-sm flex items-center gap-2 ml-auto"
            >
              <Plus size={14} /> {t('roles.add_role')}
            </motion.button>
          )}
        </div>

        <div className="card-puffy p-4">
          {loading ? (
            <p className="text-sm text-gray-400 text-center py-6">{t('common.loading')}</p>
          ) : roles.length === 0 ? (
            <p className="text-sm text-gray-400 text-center py-6">{t('roles.no_roles')}</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full text-sm">
                <thead>
                  <tr className="text-left text-xs font-black text-gray-400 uppercase tracking-wider">
                    <th className="px-3 py-2">{t('roles.col_name')}</th>
                    <th className="px-3 py-2">{t('roles.col_description')}</th>
                    {/* ロールごとの「アクセス可能なサーバー」を一覧でも可視化する。
                        [今回改修⑤] 縦長端末で 1 文字ずつ改行されないよう、
                        whitespace-nowrap と最小幅を確保する。 */}
                    <th className="px-3 py-2 whitespace-nowrap min-w-[120px]">{t('roles.col_accessible_servers')}</th>
                    <th className="px-3 py-2 whitespace-nowrap min-w-[64px]">{t('roles.col_users')}</th>
                    <th className="px-3 py-2">{t('roles.col_updated')}</th>
                    <th className="px-3 py-2 text-right">{t('roles.col_actions')}</th>
                  </tr>
                </thead>
                <tbody>
                  {roles.map(r => (
                    <tr key={r.id} className="border-t border-pastel-blue/10 dark:border-dream-border">
                      <td className="px-3 py-2 font-bold text-gray-800 dark:text-white">
                        <span className="inline-flex items-center gap-1.5">
                          <ShieldCheck size={14} className="text-blue-400" />
                          {r.name}
                          {r.is_system_role && (
                            <span
                              title={t('roles.system_role')}
                              className="inline-flex items-center gap-1 text-[10px] font-black px-1.5 py-0.5 rounded bg-yellow-100 text-yellow-700"
                            >
                              <Lock size={10} /> {t('roles.system_role_short')}
                            </span>
                          )}
                        </span>
                      </td>
                      <td className="px-3 py-2 text-gray-600 dark:text-gray-300 max-w-[280px] truncate">
                        {r.description || <span className="text-gray-300">—</span>}
                      </td>
                      {/* [今回改修⑤] 「アクセス可能なサーバー」の表示を修正。
                          従来はバックエンド RoleOut スキーマに server_scope フィールドが
                          未定義で API 応答から落ちていたため、何を設定しても
                          「アクセスなし」と表示されていた (schemas.py 側も修正済み)。
                          全許可時は「すべてのサーバー」、個別許可時はサーバー名を表示する。 */}
                      <td className="px-3 py-2 text-xs text-gray-600 dark:text-gray-300">
                        {(() => {
                          if (r.server_scope?.allow_all) return t('roles.scope_all_label')
                          const ids = r.server_scope?.server_ids ?? []
                          if (ids.length === 0) return t('roles.scope_none_label')
                          const names = ids.map(id => serverNameMap[id] || id)
                          return (
                            <span title={names.join(', ')}>
                              {names.slice(0, 3).join(', ')}
                              {names.length > 3 && t('roles.scope_more_suffix', { count: names.length - 3 })}
                            </span>
                          )
                        })()}
                      </td>
                      <td className="px-3 py-2 text-gray-600 dark:text-gray-300">{r.user_count}</td>
                      <td className="px-3 py-2 text-gray-500 dark:text-gray-400 text-xs">
                        {r.updated_at ? new Date(r.updated_at).toLocaleString() : '—'}
                      </td>
                      <td className="px-3 py-2 text-right">
                        <div className="inline-flex items-center gap-1">
                          {canUpdate && (
                            <button
                              onClick={() => setEditTarget(r)}
                              className="p-2 rounded-xl hover:bg-pastel-blue/20 text-blue-500"
                              title={t('roles.edit')}
                            >
                              <Pencil size={14} />
                            </button>
                          )}
                          {canDelete && !r.is_system_role && (
                            <button
                              onClick={() => del(r)}
                              className="p-2 rounded-xl hover:bg-red-50 dark:hover:bg-red-900/30 text-red-400"
                              title={t('roles.delete')}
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
        {showCreate && (
          <RoleEditModal
            mode="create"
            onClose={() => setShowCreate(false)}
            onSaved={() => { setShowCreate(false); load() }}
          />
        )}
        {editTarget && (
          <RoleEditModal
            mode="edit"
            role={editTarget}
            onClose={() => setEditTarget(null)}
            onSaved={() => { setEditTarget(null); load() }}
          />
        )}
      </AnimatePresence>
    </AppLayout>
  )
}
