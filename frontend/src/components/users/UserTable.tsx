'use client'
/**
 * [今回追加] ユーザー一覧テーブル。
 * username / display_name / 管理区分 (role) / status / permission_level /
 * last_login / created_at / updated_at を表示し、行ごとに編集・削除操作を提供する。
 *
 * - admin ユーザーの permission_level は常時 1 (特権) のため「特権」バッジで表示。
 * - 初期 admin (username === 'admin') と自分自身の削除ボタンは非表示
 *   (サーバー側でも同じ制約が強制される)。
 */
import { Pencil, Trash2 } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { useAuth } from '@/contexts/AuthContext'
import { formatDate } from '@/lib/utils'
import { User } from '@/types'

interface Props {
  users: User[]
  onEdit: (u: User) => void
  onDelete: (u: User) => void
}

export default function UserTable({ users, onEdit, onDelete }: Props) {
  const { t, lang } = useI18n()
  const { user: me } = useAuth()
  const locale = lang.replace('_', '-')
  const fmt = (iso?: string | null) => (iso ? formatDate(iso, 'Asia/Tokyo', locale) : '-')

  if (users.length === 0) {
    return <p className="text-sm text-gray-400 text-center py-8">{t('users.no_users')}</p>
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[860px]">
        <thead>
          <tr className="text-left text-xs font-bold text-gray-400 border-b border-pastel-blue/20 pb-2">
            <th className="pb-3 pl-2">{t('users.username')}</th>
            <th className="pb-3">{t('users.display_name')}</th>
            <th className="pb-3">{t('users.role')}</th>
            <th className="pb-3">{t('users.status')}</th>
            <th className="pb-3">{t('users.permission_level')}</th>
            <th className="pb-3">{t('users.last_login')}</th>
            <th className="pb-3">{t('users.created_at')}</th>
            <th className="pb-3">{t('users.updated_at')}</th>
            <th className="pb-3">{t('users.actions')}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-pastel-blue/10">
          {users.map(u => (
            <tr key={u.id} className="hover:bg-pastel-blue/5 transition-colors">
              <td className="py-3 pl-2 font-bold text-gray-700 dark:text-white">{u.username}</td>
              <td className="py-3 text-gray-500 dark:text-gray-400">{u.display_name || '-'}</td>
              <td className="py-3">
                <span className={`text-xs font-bold px-2.5 py-1 rounded-full ${u.role === 'admin' ? 'bg-purple-100 text-purple-700' : 'bg-blue-100 text-blue-700'}`}>
                  {u.role === 'admin' ? t('users.role_admin_label') : t('users.role_user_label')}
                </span>
              </td>
              <td className="py-3">
                <span className={`text-xs font-bold px-2.5 py-1 rounded-full ${u.is_active ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-500'}`}>
                  {u.is_active ? t('users.active') : t('users.inactive')}
                </span>
              </td>
              <td className="py-3">
                {u.role === 'admin'
                  ? <span className="text-xs font-bold px-2.5 py-1 rounded-full bg-purple-100 text-purple-700">{t('users.permission_admin')}</span>
                  : <span className="text-xs font-bold text-gray-600 dark:text-gray-300">{t('users.permission_display', { level: u.permission_level })}</span>
                }
              </td>
              <td className="py-3 text-xs text-gray-400">{fmt(u.last_login)}</td>
              <td className="py-3 text-xs text-gray-400">{fmt(u.created_at)}</td>
              <td className="py-3 text-xs text-gray-400">{fmt(u.updated_at)}</td>
              <td className="py-3 pr-2">
                <div className="flex items-center gap-1">
                  <button onClick={() => onEdit(u)}
                    className="p-1.5 rounded-lg hover:bg-blue-100 text-blue-400"
                    aria-label={t('users.edit')} title={t('users.edit')}>
                    <Pencil size={14} />
                  </button>
                  {u.username !== 'admin' && u.id !== me?.id && (
                    <button onClick={() => onDelete(u)}
                      className="p-1.5 rounded-lg hover:bg-red-100 text-red-400"
                      aria-label={t('users.delete_confirm')} title={t('users.delete_confirm')}>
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
  )
}
