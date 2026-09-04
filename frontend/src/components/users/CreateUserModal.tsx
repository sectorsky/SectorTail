'use client'
import { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import { X } from 'lucide-react'
import toast from 'react-hot-toast'
import { userApi, roleApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { useAuth } from '@/contexts/AuthContext'
import { extractErrorMessage } from '@/lib/utils'
import { Role } from '@/types'
import UserRoleSelector from './UserRoleSelector'
import UserPermissionPanel from './UserPermissionPanel'

interface Props {
  onClose: () => void
  onCreated: () => void
}

/**
 * ユーザー追加モーダル
 *
 * ▼ 今回の改修:
 *   [仕様変更] 「アクセス可能サーバー」(ユーザー単位スコープ) の選択項目を削除。
 *     アクセス可能なサーバーの管理はロール単位のみで行う仕様に変更されたため、
 *     ユーザー作成画面からはサーバー直接指定を撤廃した。
 *     (作成されるユーザーのスコープは割り当てたロールから導出される。
 *      ロール未指定時に自動割り当てされるシステムロールは全サーバー許可。)
 *   [用語分離] 従前通り「アカウント種別 (account_type)」「ロール (roles_section)」表記。
 *
 * ▼ 今回の改修 (改修①②):
 *   [改修①] 保存後にユーザー編集モーダルへ自動遷移する挙動を廃止
 *     (onCreatedEdit prop を削除。作成成功時は一覧再読み込み + モーダル終了のみ)。
 *   [改修②] 下部に保存ボタンに加えてキャンセルボタンを追加し、
 *     「基本情報」「個別権限」の両タブから常に見えるように、
 *     ボタン行をフォームの外 (タブ共通のフッター) に移動した。
 *   文言はすべて i18n キー (ja_JP / en_US) 経由でハードコーディングなし。
 */
export default function CreateUserModal({ onClose, onCreated }: Props) {
  const { t, availableLanguages } = useI18n()
  const { hasPermission } = useAuth()
  const [form, setForm] = useState({
    // NOTE: `role` は API 互換のため名称維持 (UI 表示上は「アカウント種別」)
    username: '', password: '', display_name: '', role: 'user',
    language_preference: 'en_US', permission_level: 100,
  })
  
  const canReadRoles = hasPermission('role.read')
  const [allRoles, setAllRoles] = useState<Role[]>([])
  const [selectedRoleIds, setSelectedRoleIds] = useState<Set<string>>(new Set())
  const [rolesLoaded, setRolesLoaded] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    if (!canReadRoles) {
      setRolesLoaded(true)
      return
    }
    let alive = true
    roleApi.list().then(res => {
      if (alive) {
        setAllRoles(res.data)
        setRolesLoaded(true)
      }
    }).catch(() => {
      if (alive) setRolesLoaded(true)
    })
    return () => { alive = false }
  }, [canReadRoles])

  const toggleRole = (roleId: string) => {
    setSelectedRoleIds(prev => {
      const n = new Set(prev)
      if (n.has(roleId)) n.delete(roleId)
      else n.add(roleId)
      return n
    })
  }

  // [今回改修③] 「基本情報」「個別権限」のタブ切り替え (ユーザー編集と同一構成)。
  const [activeTab, setActiveTab] = useState<'basic' | 'grants'>('basic')
  // 個別権限タブのプレビュー用: 選択中ロールが持つ権限キーの和集合。
  // (個別権限そのものの付与はユーザー ID が必要なため作成後に行う)
  const selectedPermKeys = new Set<string>(
    allRoles.filter(r => selectedRoleIds.has(r.id)).flatMap(r => r.permissions || [])
  )

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitting(true)
    try {
      const payload: any = { 
        ...form, 
        permission_level: Number(form.permission_level) 
      }
      // [今回改修] allowed_servers (ユーザー個別スコープ) は廃止。
      // サーバーへのアクセスは割り当てたロールの「アクセス可能なサーバー」から導出される。
      if (selectedRoleIds.size > 0) {
        payload.role_ids = Array.from(selectedRoleIds)
      }
      await userApi.create(payload)
      toast.success(t('users.create_success'))
      // [改修①] 作成直後のユーザー編集モーダルへの自動遷移は廃止。
      // 従来通り一覧の再読み込み + このモーダルを閉じるだけにする。
      onCreated(); onClose()
    } catch (err: any) {
      toast.error(extractErrorMessage(err, t('users.create_error'), t))
    } finally {
      setSubmitting(false)
    }
  }

  const FIELDS = [
    { key: 'username',     label: t('users.username'),     type: 'text',     required: true },
    { key: 'password',     label: t('users.password'),     type: 'password', required: true },
    { key: 'display_name', label: t('users.display_name'), type: 'text',     required: false },
  ] as const

  const inputCls =
    'w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border ' +
    'dark:bg-dream-surface dark:text-white font-semibold focus:outline-none disabled:opacity-50'

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}>
      <motion.div initial={{ scale: 0.9 }} animate={{ scale: 1 }} exit={{ scale: 0.9 }}
        className="card-puffy w-full max-w-lg p-8 relative max-h-[90vh] flex flex-col">
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100" aria-label={t('common.cancel')}>
          <X size={18} />
        </button>
        <h2 className="text-xl font-black text-gray-800 dark:text-white mb-3 flex-shrink-0">{t('users.add_modal_title')}</h2>

        {/* [今回改修③] タブ: 基本情報 / 個別権限 (ユーザー編集と同一構成) */}
        <div className="flex gap-1 mb-4 flex-shrink-0 border-b border-pastel-blue/20 dark:border-dream-border">
          {(['basic', 'grants'] as const).map(tab => (
            <button key={tab} type="button" onClick={() => setActiveTab(tab)}
              className={`px-4 py-2 text-sm font-bold rounded-t-xl transition-colors ${
                activeTab === tab
                  ? 'bg-pastel-blue/20 dark:bg-dream-surface text-gray-800 dark:text-white border-b-2 border-pastel-blue'
                  : 'text-gray-400 hover:text-gray-600 dark:hover:text-gray-300'
              }`}>
              {tab === 'basic' ? t('users.tab_basic') : t('users.tab_grants')}
            </button>
          ))}
        </div>

        {/* [改修②] 保存 / キャンセルボタンを両タブ共通にするため、
            フォーム (type=submit) をタブコンテンツ全体に広げ、
            ボタン行をタブ表示の外 (下部) に配置する。 */}
        <form onSubmit={submit} className="flex-1 flex flex-col min-h-0">
        <div className="overflow-y-auto flex-1 pr-1 pb-1">
        {activeTab === 'grants' ? (
          <UserPermissionPanel
            isAdminUser={form.role === 'admin'}
            createSelectedKeys={selectedPermKeys}
          />
        ) : (
        <div className="space-y-4">
          <div><label className="block text-xs font-bold text-gray-500 mb-1">{t('language.language')}</label><select value={form.language_preference} onChange={e => setForm({ ...form, language_preference: e.target.value })} className={inputCls}>{availableLanguages.map(l => <option key={l.code} value={l.code}>{l.label}</option>)}</select></div>
          {FIELDS.map(({ key, label, type, required }) => (
            <div key={key}>
              <label className="block text-xs font-bold text-gray-500 mb-1">{label}</label>
              <input type={type} required={required}
                value={(form as any)[key]} onChange={e => setForm({ ...form, [key]: e.target.value })}
                className={inputCls} />
              {/* [今回改修] パスワード欄の直下に強度ルールのヒントを表示する。
                  パスワード変更モーダル・ユーザー編集モーダルとの表記の統一。
                  文言は i18n キー users.password_rules_hint を使用 (ja/en 対応)。 */}
              {key === 'password' && (
                <p className="text-[11px] text-gray-400 mt-1 leading-tight">{t('users.password_rules_hint')}</p>
              )}
            </div>
          ))}
          
          <div className="grid grid-cols-2 gap-3">
            {/* [i18n] 旧「ロール」→「アカウント種別」。API 上は role のまま。 */}
            <div>
              <label className="block text-xs font-bold text-gray-500 mb-1">{t('users.account_type')}</label>
              <select value={form.role} onChange={e => setForm({ ...form, role: e.target.value })} className={inputCls}>
                <option value="user">{t('users.account_type_user')}</option>
                <option value="admin">{t('users.account_type_admin')}</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold text-gray-500 mb-1">{t('users.permission_level')}</label>
              <input type="number" min={1} max={100} disabled={form.role === 'admin'}
                value={form.permission_level}
                onChange={e => setForm({ ...form, permission_level: Number(e.target.value) })}
                className={inputCls} />
              <p className="text-[11px] text-gray-400 mt-1 leading-tight">
                {form.role === 'admin' ? t('users.permission_admin') : t('users.permission_hint')}
              </p>
            </div>
          </div>

          {/* [i18n] 旧「割り当てられたロール」→「ロール」。 */}
          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">{t('users.roles_section_label')}</label>
            <UserRoleSelector
              allRoles={allRoles}
              selectedRoleIds={selectedRoleIds}
              onToggleRole={toggleRole}
              loaded={rolesLoaded}
            />
            <p className="text-[11px] text-gray-400 mt-1 leading-tight">{t('users.roles_section_hint')}</p>
          </div>

          {/* [仕様変更] 「アクセス可能サーバー」(ユーザー単位スコープ) の
              選択項目は廃止。代わりにロール単位管理である旨の案内を表示する。 */}
          <p className="text-[11px] text-gray-400 leading-tight">{t('users.scope_managed_by_role_hint')}</p>
        </div>
        )}
        </div>

        {/* [改修②] 保存 / キャンセルボタン: 基本情報・個別権限の
            どちらのタブでも常に表示される共通フッター。 */}
        <div className="pt-3 mt-2 flex-shrink-0 border-t border-pastel-blue/20 dark:border-dream-border flex gap-2">
          <button type="button" onClick={onClose} disabled={submitting}
            className="flex-1 py-3 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border text-gray-600 dark:text-gray-300 font-black hover:bg-pastel-blue/10 dark:hover:bg-dream-surface disabled:opacity-60">
            {t('common.cancel')}
          </button>
          <button type="submit" disabled={submitting} className="flex-1 btn-puffy py-3 text-gray-700 font-black disabled:opacity-70">
            {submitting ? t('common.creating') : t('users.create_btn')}
          </button>
        </div>
        </form>
      </motion.div>
    </motion.div>
  )
}
