'use client'
import { Pencil, Trash2, Lock } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { useAuth } from '@/contexts/AuthContext'
import { formatDate, langToBcp47 } from '@/lib/utils'
import { User } from '@/types'

interface Props {
  users: User[]
  onEdit: (u: User) => void
  onDelete: (u: User) => void
  canUpdate?: boolean
  canDelete?: boolean
}

/**
 * ユーザー一覧テーブル
 *
 * ▼ 今回の改修 (用語分離):
 *   - カラム見出し「ロール」(admin/user) → 「アカウント種別」(users.account_type)。
 *   - カラム見出し「割り当てられたロール」 → 「ロール」(users.roles_section_label)。
 *   - バッジ表示のラベルも users.account_type_admin / account_type_user を使用。
 *
 * ▼ 今回の改修 (権限レベルによる編集制御):
 *   - 同一権限レベルのユーザー (自分自身を含む) は編集 / 削除ボタンを表示しない (1.1)。
 *     編集可能なのは自分より権限レベルが低いユーザーのみ (1.2)。
 *     最終的な強制はバックエンド (services/user_service.py can_edit) が行う。
 *   - [今回改修] 初期 admin (自動作成されたスーパーユーザー) は他のユーザーから
 *     一切編集 / 削除できないため、操作ボタン自体を表示しない。
 *     初期 admin 自身がログインしている場合のみ、追加した別の admin を編集できる
 *     (バックエンド can_edit と同じ非対称ルール)。
 */
export default function UserTable({ users, onEdit, onDelete, canUpdate = true, canDelete = true }: Props) {
  const { t, lang } = useI18n()
  const { user: me } = useAuth()
  // [今回修正] replace('_','-') は最初の 1 個しか置換しないため
  // zh_Hant_TW 等の 3 セグメントコードで不正タグとなっていた。
  const locale = langToBcp47(lang)
  const fmt = (iso?: string | null) => (iso ? formatDate(iso, 'Asia/Tokyo', locale) : '-')

  // [今回追加] 権限レベルによる編集制御 (1.1 / 1.2)。
  // 小さいほど強い (admin=0)。同一レベル・自分自身は編集不可。
  // [今回改修] 初期 admin (スーパーユーザー) の特別ルール:
  //   ・初期 admin は他の誰からも編集不可 (操作ボタン非表示)。
  //   ・初期 admin 自身からは、追加した別の admin ユーザーを編集できる (その反対は不可)。
  const SUPERUSER_USERNAME = 'admin'
  const isSuper = (u?: { username?: string; role?: string } | null): boolean =>
    !!u && u.username === SUPERUSER_USERNAME && u.role === 'admin'
  const myRank = me?.role === 'admin' ? 0 : (me?.permission_level ?? 100)
  const canEditTarget = (u: User): boolean => {
    if (u.id === me?.id) return false
    if (isSuper(u)) return false                       // 初期 admin は誰からも編集不可
    if (me?.role === 'admin') return isSuper(me) || u.role !== 'admin'
    const targetRank = u.role === 'admin' ? 0 : (u.permission_level ?? 100)
    return myRank < targetRank
  }

  if (users.length === 0) {
    return <p className="text-sm text-gray-400 text-center py-8">{t('users.no_users')}</p>
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[960px]">
        <thead>
          <tr className="text-left text-xs font-bold text-gray-400 border-b border-pastel-blue/20 pb-2">
            <th className="pb-3 pl-2">{t('users.username')}</th>
            <th className="pb-3">{t('users.display_name')}</th>
            {/* [i18n] 旧「ロール」→「アカウント種別」 */}
            <th className="pb-3">{t('users.account_type')}</th>
            {/* [i18n] 旧「割り当てられたロール」→「ロール」 */}
            <th className="pb-3">{t('users.roles_section_label')}</th>
            <th className="pb-3">{t('users.status')}</th>
            <th className="pb-3">{t('users.permission_level')}</th>
            <th className="pb-3">{t('users.last_login')}</th>
            <th className="pb-3">{t('users.created_at')}</th>
            <th className="pb-3">{t('users.updated_at')}</th>
            <th className="pb-3">{t('users.actions')}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-pastel-blue/10">
          {users.map(u => {
            const assigned = u.roles || []
            const shown = assigned.slice(0, 3)
            const extra = Math.max(0, assigned.length - shown.length)
            return (
              <tr key={u.id} className="hover:bg-pastel-blue/5 transition-colors">
                <td className="py-3 pl-2 font-bold text-gray-700 dark:text-white">{u.username}</td>
                <td className="py-3 text-gray-500 dark:text-gray-400">{u.display_name || '-'}</td>
                <td className="py-3">
                  {/* [i18n] アカウント種別バッジ */}
                  <span className={`text-xs font-bold px-2.5 py-1 rounded-full ${u.role === 'admin' ? 'bg-purple-100 text-purple-700' : 'bg-blue-100 text-blue-700'}`}>
                    {u.role === 'admin' ? t('users.account_type_admin') : t('users.account_type_user')}
                  </span>
                </td>
                <td className="py-3">
                  {shown.length === 0 ? (
                    <span className="text-xs text-gray-300" title={t('users.no_roles_assigned')}>-</span>
                  ) : (
                    <div className="flex flex-wrap gap-1 max-w-[240px]">
                      {shown.map(r => (
                        <span
                          key={r.id}
                          className={`inline-flex items-center gap-1 text-[10px] font-bold px-1.5 py-0.5 rounded ${
                            r.is_system_role
                              ? 'bg-yellow-100 text-yellow-700'
                              : 'bg-pastel-blue/20 text-blue-700 dark:text-blue-200'
                          }`}
                          title={r.name}
                        >
                          {r.is_system_role && <Lock size={9} />}
                          {r.name}
                        </span>
                      ))}
                      {extra > 0 && (
                        <span className="text-[10px] font-bold text-gray-400">+{extra}</span>
                      )}
                    </div>
                  )}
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
                    {canUpdate && canEditTarget(u) && (
                      <button onClick={() => onEdit(u)}
                        className="p-1.5 rounded-lg hover:bg-blue-100 text-blue-400"
                        aria-label={t('users.edit')} title={t('users.edit')}>
                        <Pencil size={14} />
                      </button>
                    )}
                    {/* [今回改修] 初期 admin 削除不可は isSuper() 側に集約済み */}
                    {canDelete && canEditTarget(u) && u.id !== me?.id && (
                      <button onClick={() => onDelete(u)}
                        className="p-1.5 rounded-lg hover:bg-red-100 text-red-400"
                        aria-label={t('users.delete_confirm')} title={t('users.delete_confirm')}>
                        <Trash2 size={14} />
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
