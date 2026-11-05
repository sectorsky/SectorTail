'use client'

/**
 * EN: User management administration page (/admin/users) for listing, creating, editing, and filtering user accounts.
 * JA: ユーザーアカウントの一覧表示、検索・フィルタリング、作成、編集、および削除を提供するユーザー管理画面 (/admin/users)。
 */

import { useCallback, useEffect, useState } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import { userApi } from '@/lib/api'
import { ArrowDown, ArrowUp, Plus, Search } from 'lucide-react'
import { extractErrorMessage } from '@/lib/utils'
import toast from 'react-hot-toast'
import { motion, AnimatePresence } from 'framer-motion'
import { useI18n } from '@/contexts/I18nContext'
import { useAuth } from '@/contexts/AuthContext'
import { User } from '@/types'
import UserTable from '@/components/users/UserTable'
import CreateUserModal from '@/components/users/CreateUserModal'
import UserEditModal from '@/components/users/UserEditModal'

/**
 * EN: User management administration page component.
 * JA: ユーザー管理画面コンポーネント。
 */
export default function UsersPage() {
  const { t } = useI18n()
  const { hasPermission } = useAuth()
  const [users,      setUsers]      = useState<User[]>([])
  const [showCreate, setShowCreate] = useState(false)
  const [editTarget, setEditTarget] = useState<User | null>(null)
  const [q,          setQ]          = useState('')
  // EN: State retains roleFilter for backend query compatibility while UI displays account type.
  // JA: バックエンドAPIの互換性を維持するためstate名はroleFilterのまま保持し、UI上はアカウント種別として表示。
  const [roleFilter,   setRoleFilter]   = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [sortBy,  setSortBy]  = useState('username')
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc')

  const canCreate = hasPermission('user.create')
  const canUpdate = hasPermission('user.update')
  const canDelete = hasPermission('user.delete')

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

  // EN: Map column keys to sort option translation keys, labeling role as account type.
  // JA: ソートキーと翻訳キーのマッピング定義（ロール列はアカウント種別ラベルを表示）。
  const SORT_KEYS: { key: string; i18nKey: string }[] = [
    { key: 'username',         i18nKey: 'users.sort_username' },
    { key: 'display_name',     i18nKey: 'users.sort_display_name' },
    { key: 'role',             i18nKey: 'users.sort_account_type' },
    { key: 'is_active',        i18nKey: 'users.sort_is_active' },
    { key: 'permission_level', i18nKey: 'users.sort_permission_level' },
    { key: 'last_login',       i18nKey: 'users.sort_last_login' },
    { key: 'created_at',       i18nKey: 'users.sort_created_at' },
    { key: 'updated_at',       i18nKey: 'users.sort_updated_at' },
  ]
  const selectCls =
    'px-3 py-2 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border ' +
    'dark:bg-dream-surface dark:text-white text-sm font-semibold focus:outline-none'

  return (
    <AppLayout title={t('users.title')}>
      <div className="space-y-4">
        {/* EN: Toolbar: search, filter, sort, and add user. / JA: ツールバー: 検索、フィルタ、並び替え、ユーザー追加。 */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative flex-1 min-w-[180px]">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
            <input
              value={q} onChange={e => setQ(e.target.value)}
              placeholder={t('users.search_placeholder')}
              className={`${selectCls} w-full pl-8`}
            />
          </div>
          {/* EN: Account type filter dropdown. / JA: アカウント種別フィルター。 */}
          <select value={roleFilter} onChange={e => setRoleFilter(e.target.value)} className={selectCls}>
            <option value="">{t('users.filter_account_type_all')}</option>
            <option value="admin">{t('users.account_type_admin')}</option>
            <option value="user">{t('users.account_type_user')}</option>
          </select>
          <select value={statusFilter} onChange={e => setStatusFilter(e.target.value)} className={selectCls}>
            <option value="">{t('users.filter_status_all')}</option>
            <option value="active">{t('users.active')}</option>
            <option value="disabled">{t('users.inactive')}</option>
          </select>
          <select value={sortBy} onChange={e => setSortBy(e.target.value)} className={selectCls}>
            {SORT_KEYS.map(({ key, i18nKey }) => (
              <option key={key} value={key}>{t(i18nKey)}</option>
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
          
          {canCreate && (
            <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} onClick={() => setShowCreate(true)}
              className="btn-puffy px-4 py-2.5 text-gray-700 font-bold text-sm flex items-center gap-2 ml-auto">
              <Plus size={14} /> {t('users.add_user')}
            </motion.button>
          )}
        </div>

        <div className="card-puffy p-4">
          <UserTable users={users} onEdit={setEditTarget} onDelete={del} canUpdate={canUpdate} canDelete={canDelete} />
        </div>
      </div>

      <AnimatePresence>
        {showCreate && (
          <CreateUserModal
            onClose={() => setShowCreate(false)}
            onCreated={load}
            // EN: Reload user list upon creation and close modal without opening edit dialog.
            // JA: ユーザー作成成功時は一覧を再読込してモーダルを閉じる。
          />
        )}
        {editTarget && <UserEditModal user={editTarget} onClose={() => setEditTarget(null)} onSaved={load} />}
      </AnimatePresence>
    </AppLayout>
  )
}
