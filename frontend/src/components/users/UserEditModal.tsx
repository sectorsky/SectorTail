'use client'

/**
 * EN: Modal dialog for editing user profiles, language preferences, roles, and granular permissions.
 * JA: ユーザー基本情報、表示言語、ロール割り当て、および個別権限を編集するモーダルダイアログ。
 */

import { useEffect, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import { X, Lock } from 'lucide-react'
import toast from 'react-hot-toast'
import { roleApi, userApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { useAuth } from '@/contexts/AuthContext'
import { extractErrorMessage } from '@/lib/utils'
import type { Role, User } from '@/types'
import UserRoleSelector from './UserRoleSelector'
import UserPermissionPanel from './UserPermissionPanel'
// EN: MFA management tab for admin controls. JA: 管理者用 MFA 運用区分・解除管理タブ。
import UserMfaPanel from './UserMfaPanel'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'

interface Props {
  user: User
  onClose: () => void
  onSaved: () => void
}

/**
 * EN: User edit modal coordinating basic info, role selection, MFA policy, and permission grant tabs.
 * JA: 基本情報、ロール選択、MFA 運用区分、および個別権限タブを統括するユーザー編集モーダル。
 */
export default function UserEditModal({ user, onClose, onSaved }: Props) {
  const { t, availableLanguages } = useI18n()
  const { hasPermission } = useAuth()
  const [form, setForm] = useState({
    display_name: user.display_name || '',
    // NOTE: `role` は API 互換のため名称維持 (UI 表示上は「アカウント種別」)
    role: user.role as string,
    status: (user.is_active ? 'active' : 'disabled') as string,
    permission_level: user.permission_level ?? 100,
    language_preference: user.language_preference || 'en_US',
    new_password: '',
  })
  const [submitting, setSubmitting] = useState(false)
  // アカウント種別が admin の場合はロール/スコープを操作不可にする。
  // フォーム上で種別を切り替えた場合にも即時反映されるよう state から導出する。
  const isAdminUser = form.role === 'admin'

  const canReadRoles = hasPermission('role.read')
  // EN: Show the MFA tab only when holding `mfa.policy.change` or `mfa.force_reset` (level constraints apply on the backend).
  // JA: MFA 管理タブの表示可否 (`mfa.policy.change` / `mfa.force_reset` 保持時に表示し、対象レベル制限はバックエンドで強制)。
  const canSeeMfaTab = hasPermission('mfa.policy.change') || hasPermission('mfa.force_reset')
  // 「基本情報」「個別権限」に加えて「MFA」タブを追加 (権限保持者のみ表示)。
  const [activeTab, setActiveTab] = useState<'basic' | 'grants' | 'mfa'>('basic')

  const [allRoles, setAllRoles] = useState<Role[]>([])
  const [selectedRoleIds, setSelectedRoleIds] = useState<Set<string>>(
    new Set((user.roles || []).map(r => r.id))
  )
  const [rolesLoaded, setRolesLoaded] = useState(false)

  // 個別権限タブ (UserPermissionPanel) との連携。
  // grantsSaveRef: 保存ボタン押下時に呼ぶ保留分の保存関数。
  // grantsDirty: 未保存の保留変更があるか (キャンセル時の破棄確認用)。
  const grantsSaveRef = useRef<(() => Promise<boolean>) | null>(null)
  const [grantsDirty, setGrantsDirty] = useState(false)

  useEffect(() => {
    if (!canReadRoles) {
      setRolesLoaded(true)
      return
    }
    let alive = true
    ;(async () => {
      try {
        const [rolesRes, userRolesRes] = await Promise.all([
          roleApi.list(),
          userApi.getRoles(user.id),
        ])
        if (!alive) return
        setAllRoles(rolesRes.data as Role[])
        const uroles = userRolesRes.data as { id: string }[]
        setSelectedRoleIds(new Set(uroles.map(r => r.id)))
      } catch {}
      if (alive) setRolesLoaded(true)
    })()
    return () => { alive = false }
  }, [user.id, canReadRoles])

  const toggleRole = (roleId: string) => {
    setSelectedRoleIds(prev => {
      const n = new Set(prev)
      if (n.has(roleId)) n.delete(roleId)
      else n.add(roleId)
      return n
    })
  }

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitting(true)
    const payload: any = {}
    if (form.display_name !== (user.display_name || '')) payload.display_name = form.display_name
    if (form.role !== user.role) payload.role = form.role
    if ((form.status === 'active') !== user.is_active) payload.is_active = form.status === 'active'
    if (!isAdminUser && Number(form.permission_level) !== user.permission_level) {
      payload.permission_level = Number(form.permission_level)
    }
    // EN: Include `language_preference` in the PATCH payload when changed so user locale edits persist.
    // JA: 言語設定が変更された場合のみ PATCH ペイロードに含めて対象ユーザーの言語設定を保存する。
    if (form.language_preference !== (user.language_preference || 'en_US')) {
      payload.language_preference = form.language_preference
    }
    if (form.new_password) payload.password = form.new_password
    try {
      // 個別権限タブで保留された付与 / 削除を先に保存する。
      // 失敗時はモーダルを閉じずに留まる (エラートーストは Panel 側で表示済み)。
      if (grantsSaveRef.current) {
        const grantsOk = await grantsSaveRef.current()
        if (!grantsOk) return
      }
      if (Object.keys(payload).length > 0) await userApi.update(user.id, payload)

      // EN: Admin accounts inherently hold all permissions; server scopes are managed through assigned roles.
      // JA: admin は常に全権限を持つためロール割り当て変更を行わず、サーバーアクセス範囲もロール単位で管理する。
      if (!isAdminUser) {
        const currentIds = new Set((user.roles || []).map(r => r.id))
        const changed =
          currentIds.size !== selectedRoleIds.size ||
          Array.from(selectedRoleIds).some(id => !currentIds.has(id))
        if (changed) {
          await userApi.assignRoles(user.id, Array.from(selectedRoleIds))
        }
      }
      toast.success(t('users.update_success'))
      onSaved()
      onClose()
    } catch (err: any) {
      toast.error(extractErrorMessage(err, t('users.update_error'), t))
    } finally {
      setSubmitting(false)
    }
  }

  /**
   * EN: Cancel handler prompting for discard confirmation if unsaved permission grants exist.
   * JA: 個別権限の未保存変更が存在する場合に破棄確認を表示するキャンセルハンドラー。
   */
  const handleCancel = () => {
    if (grantsDirty && !confirm(t('common.discard_confirm'))) return
    onClose()
  }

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
        <h2 className="flex items-center gap-2 text-xl font-black text-gray-800 dark:text-white mb-1 flex-shrink-0"><YumekawaIcon name="edit" tone="blue" size={20} />{t('users.edit_modal_title')}</h2>
        <p className="text-xs text-gray-400 mb-3 font-bold flex-shrink-0">@{user.username}</p>

        {/* EN: Modal section tabs (Basic Info, Permission Grants, MFA). JA: モーダル内タブ (基本情報 / 個別権限 / MFA)。 */}
        <div className="flex gap-1 mb-4 flex-shrink-0 border-b border-pastel-blue/20 dark:border-dream-border">
          {(['basic', 'grants', 'mfa'] as const).filter(tab => tab !== 'mfa' || canSeeMfaTab).map(tab => (
            <button key={tab} type="button" onClick={() => setActiveTab(tab)}
              className={`px-4 py-2 text-sm font-bold rounded-t-xl transition-colors ${
                activeTab === tab
                  ? 'bg-pastel-blue/20 dark:bg-dream-surface text-gray-800 dark:text-white border-b-2 border-pastel-blue'
                  : 'text-gray-400 hover:text-gray-600 dark:hover:text-gray-300'
              }`}>
              {tab === 'basic' ? t('users.tab_basic') : tab === 'grants' ? t('users.tab_grants') : t('users.tab_mfa')}
            </button>
          ))}
        </div>

        {/* 保存 / キャンセルボタンを両タブ共通にするため、
            フォーム (type=submit) をタブコンテンツ全体に広げ、
            ボタン行をタブ表示の外 (下部) に配置する。
            grants タブは display:none で DOM に残し、
            タブ切替で保留中の個別権限 state が失われないようにする。 */}
        <form onSubmit={submit} className="flex-1 flex flex-col min-h-0">
          <div className={`overflow-y-auto flex-1 pr-1 pb-1 ${activeTab === 'grants' ? '' : 'hidden'}`}>
            <UserPermissionPanel
              user={user}
              isAdminUser={isAdminUser}
              onDirtyChange={setGrantsDirty}
              onRegisterSave={fn => { grantsSaveRef.current = fn }}
            />
          </div>
          {/* EN: MFA management tab for updating target user policy or resetting MFA, kept mounted via CSS `hidden`.
              JA: 他ユーザーの MFA 運用区分変更・強制解除タブ (タブ切替時の状態保持のため CSS の `hidden` でマウントを維持)。 */}
          <div className={`overflow-y-auto flex-1 pr-1 pb-1 ${activeTab === 'mfa' ? '' : 'hidden'}`}>
            {canSeeMfaTab && <UserMfaPanel user={user} />}
          </div>
          <div className={`overflow-y-auto flex-1 pr-1 pb-1 ${activeTab === 'basic' ? '' : 'hidden'}`}>
          <div className="space-y-4">
          <div><label className="block text-xs font-bold text-gray-500 mb-1">{t('language.language')}</label><select value={form.language_preference} onChange={e => setForm({ ...form, language_preference: e.target.value })} className={inputCls}>{availableLanguages.map(l => <option key={l.code} value={l.code}>{l.label}</option>)}</select></div>
          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">{t('users.display_name')}</label>
            <input type="text" value={form.display_name}
              onChange={e => setForm({ ...form, display_name: e.target.value })} className={inputCls} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            {/* EN: Account type selector. JA: アカウント種別セレクター。 */}
            <div>
              <label className="block text-xs font-bold text-gray-500 mb-1">{t('users.account_type')}</label>
              <select value={form.role} onChange={e => setForm({ ...form, role: e.target.value })} className={inputCls}>
                <option value="user">{t('users.account_type_user')}</option>
                <option value="admin">{t('users.account_type_admin')}</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold text-gray-500 mb-1">{t('users.status')}</label>
              <select value={form.status} onChange={e => setForm({ ...form, status: e.target.value })} className={inputCls}>
                <option value="active">{t('users.active')}</option>
                <option value="disabled">{t('users.inactive')}</option>
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">{t('users.permission_level')}</label>
            <input type="number" min={1} max={100} disabled={isAdminUser}
              value={form.permission_level}
              onChange={e => setForm({ ...form, permission_level: Number(e.target.value) })}
              className={inputCls} />
            <p className="text-[11px] text-gray-400 mt-1">
              {isAdminUser ? t('users.permission_admin') : t('users.permission_hint')}
            </p>
          </div>

          {/* EN: Assigned roles selector; locked for admin accounts because they inherently hold all permissions.
              JA: 割り当てロール欄 (admin は常に全権限を持つため読み取り専用)。 */}
          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">{t('users.roles_section_label')}</label>
            <UserRoleSelector
              allRoles={allRoles}
              selectedRoleIds={selectedRoleIds}
              onToggleRole={toggleRole}
              loaded={rolesLoaded}
              disabled={isAdminUser}
            />
            <p className="text-[11px] text-gray-400 mt-1">
              {isAdminUser ? (
                <span className="inline-flex items-center gap-1 text-yellow-600 dark:text-yellow-400 font-bold">
                  <Lock size={11} /> {t('users.admin_roles_locked_hint')}
                </span>
              ) : t('users.roles_section_hint')}
            </p>
          </div>

          {/* EN: Accessible server scopes are managed at the role level rather than per user.
              JA: サーバーへのアクセス権は割り当てロールの「アクセス可能なサーバー」設定で管理される。 */}
          <p className="text-[11px] text-gray-400">{t('users.scope_managed_by_role_hint')}</p>

          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">{t('users.new_password_optional')}</label>
            <input type="password" autoComplete="new-password" value={form.new_password}
              onChange={e => setForm({ ...form, new_password: e.target.value })} className={inputCls} />
            <p className="text-[11px] text-gray-400 mt-1">{t('users.password_rules_hint')}</p>
          </div>
          </div>
          </div>

          {/* 保存 / キャンセルボタン: 基本情報・個別権限の
              どちらのタブでも常に表示される共通フッター。
              (ユーザー情報 + ロール + 個別権限の保留分をまとめて保存) */}
          <div className="pt-3 mt-2 flex-shrink-0 border-t border-pastel-blue/20 dark:border-dream-border flex gap-2">
            <button type="button" onClick={handleCancel} disabled={submitting}
              className="flex-1 py-3 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border text-gray-600 dark:text-gray-300 font-black hover:bg-pastel-blue/10 dark:hover:bg-dream-surface disabled:opacity-60">
              {t('common.cancel')}
            </button>
            <button type="submit" disabled={submitting}
              className="flex-1 btn-puffy py-3 text-gray-700 font-black disabled:opacity-70">
              {submitting ? t('common.saving') : t('users.save_btn')}
            </button>
          </div>
        </form>
      </motion.div>
    </motion.div>
  )
}
