'use client'
/**
 * [今回拡張] ユーザー管理画面。
 *
 * 既存機能 (一覧 / ユーザー追加 / 削除) を壊さずに以下を拡張:
 *   - 一覧に status / permission_level / created_at / updated_at を追加表示
 *   - 検索 (ユーザー名・表示名) / ロール・状態フィルタ / 並び替え
 *   - 編集モーダル (display_name / role / status / permission_level / パスワードリセット)
 *
 * 安全装置 (最後の admin 保護 / 上位権限者の編集禁止 / 自己操作の制約) は
 * すべてサーバー側で強制され、本画面はエラーメッセージを i18n 表示するだけに留める。
 */
import { useCallback, useEffect, useState } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import { userApi } from '@/lib/api'
import { ArrowDown, ArrowUp, Plus, Search } from 'lucide-react'
import { extractErrorMessage } from '@/lib/utils'
import toast from 'react-hot-toast'
import { motion, AnimatePresence } from 'framer-motion'
import { useI18n } from '@/contexts/I18nContext'
import { User } from '@/types'
import UserTable from '@/components/users/UserTable'
import CreateUserModal from '@/components/users/CreateUserModal'
import UserEditModal from '@/components/users/UserEditModal'

export default function UsersPage() {
  const { t } = useI18n()
  const [users,      setUsers]      = useState<User[]>([])
  const [showCreate, setShowCreate] = useState(false)
  const [editTarget, setEditTarget] = useState<User | null>(null)
  const [q,          setQ]          = useState('')
  const [roleFilter,   setRoleFilter]   = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [sortBy,  setSortBy]  = useState('username')
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc')

  const load = useCallback(() => {
    return userApi.list({
      q: q || undefined,
      role: roleFilter || undefined,
      status: statusFilter || undefined,
      sort_by: sortBy,
      sort_dir: sortDir,
    }).then(r => setUsers(r.data)).catch(() => {})
  }, [q, roleFilter, statusFilter, sortBy, sortDir])

  useEffect(() => { load() }, [load])

  const del = async (u: User) => {
    if (!confirm(t('users.delete_confirm_name', { name: u.username }))) return
    try {
      await userApi.delete(u.id)
      toast.success(t('users.delete_success'))
      load()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('users.delete_error'), t))
    }
  }

  const SORT_KEYS = [
    'username', 'display_name', 'role', 'is_active',
    'permission_level', 'last_login', 'created_at', 'updated_at',
  ]
  const selectCls =
    'px-3 py-2 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border ' +
    'dark:bg-dream-surface dark:text-white text-sm font-semibold focus:outline-none'

  return (
    <AppLayout title={t('users.title')}>
      <div className="space-y-4">
        {/* ツールバー: 検索 / フィルタ / 並び替え / ユーザー追加 */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative flex-1 min-w-[180px]">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
            <input
              value={q} onChange={e => setQ(e.target.value)}
              placeholder={t('users.search_placeholder')}
              className={`${selectCls} w-full pl-8`}
            />
          </div>
          <select value={roleFilter} onChange={e => setRoleFilter(e.target.value)} className={selectCls}>
            <option value="">{t('users.filter_role_all')}</option>
            <option value="admin">{t('users.role_admin_label')}</option>
            <option value="user">{t('users.role_user_label')}</option>
          </select>
          <select value={statusFilter} onChange={e => setStatusFilter(e.target.value)} className={selectCls}>
            <option value="">{t('users.filter_status_all')}</option>
            <option value="active">{t('users.active')}</option>
            <option value="disabled">{t('users.inactive')}</option>
          </select>
          <select value={sortBy} onChange={e => setSortBy(e.target.value)} className={selectCls}>
            {SORT_KEYS.map(k => (
              <option key={k} value={k}>{t(`users.sort_${k}`)}</option>
            ))}
          </select>
          <button
            onClick={() => setSortDir(d => (d === 'asc' ? 'desc' : 'asc'))}
            className={`${selectCls} flex items-center gap-1`}
            aria-label={sortDir === 'asc' ? t('users.sort_asc') : t('users.sort_desc')}
            title={sortDir === 'asc' ? t('users.sort_asc') : t('users.sort_desc')}
          >
            {sortDir === 'asc' ? <ArrowUp size={14} /> : <ArrowDown size={14} />}
          </button>
          <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} onClick={() => setShowCreate(true)}
            className="btn-puffy px-4 py-2.5 text-gray-700 font-bold text-sm flex items-center gap-2 ml-auto">
            <Plus size={14} /> {t('users.add_user')}
          </motion.button>
        </div>

        <div className="card-puffy p-4">
          <UserTable users={users} onEdit={setEditTarget} onDelete={del} />
        </div>
      </div>

      <AnimatePresence>
        {showCreate && <CreateUserModal onClose={() => setShowCreate(false)} onCreated={load} />}
        {editTarget && <UserEditModal user={editTarget} onClose={() => setEditTarget(null)} onSaved={load} />}
      </AnimatePresence>
    </AppLayout>
  )
}
