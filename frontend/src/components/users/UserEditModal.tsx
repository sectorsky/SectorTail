'use client'
/**
 * [今回追加] ユーザー編集モーダル。
 * display_name / role (管理区分) / status (active|disabled) /
 * permission_level / パスワードリセット (空欄 = 変更しない) を編集する。
 *
 * 安全装置はすべてサーバー側 (routers/users.py + services/user_service.py) で
 * 強制されるため、API 直接実行でも同じ制約が効く。ここでは admin ユーザーの
 * permission_level 入力を無効化する程度の表示上の補助のみ行う。
 */
import { useState } from 'react'
import { motion } from 'framer-motion'
import { X } from 'lucide-react'
import toast from 'react-hot-toast'
import { userApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'
import { User } from '@/types'

interface Props {
  user: User
  onClose: () => void
  onSaved: () => void
}

export default function UserEditModal({ user, onClose, onSaved }: Props) {
  const { t } = useI18n()
  const [form, setForm] = useState({
    display_name: user.display_name || '',
    role: user.role as string,
    status: (user.is_active ? 'active' : 'disabled') as string,
    permission_level: user.permission_level ?? 100,
    new_password: '',
  })
  const [submitting, setSubmitting] = useState(false)
  const isAdminUser = form.role === 'admin'

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitting(true)
    // 変更があった項目のみ送信する (部分更新)。
    const payload: any = {}
    if (form.display_name !== (user.display_name || '')) payload.display_name = form.display_name
    if (form.role !== user.role) payload.role = form.role
    if ((form.status === 'active') !== user.is_active) payload.is_active = form.status === 'active'
    if (!isAdminUser && Number(form.permission_level) !== user.permission_level) {
      payload.permission_level = Number(form.permission_level)
    }
    if (form.new_password) payload.password = form.new_password
    try {
      if (Object.keys(payload).length > 0) await userApi.update(user.id, payload)
      toast.success(t('users.update_success'))
      onSaved()
      onClose()
    } catch (err: any) {
      toast.error(extractErrorMessage(err, t('users.update_error'), t))
    } finally {
      setSubmitting(false)
    }
  }

  const inputCls =
    'w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border ' +
    'dark:bg-dream-surface dark:text-white font-semibold focus:outline-none disabled:opacity-50'

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}>
      <motion.div initial={{ scale: 0.9 }} animate={{ scale: 1 }} exit={{ scale: 0.9 }}
        className="card-puffy w-full max-w-md p-8 relative max-h-[90vh] overflow-y-auto">
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100" aria-label={t('common.cancel')}>
          <X size={18} />
        </button>
        <h2 className="text-xl font-black text-gray-800 dark:text-white mb-1">{t('users.edit_modal_title')}</h2>
        <p className="text-xs text-gray-400 mb-5 font-bold">@{user.username}</p>
        <form onSubmit={submit} className="space-y-4">
          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">{t('users.display_name')}</label>
            <input type="text" value={form.display_name}
              onChange={e => setForm({ ...form, display_name: e.target.value })} className={inputCls} />
          </div>
          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">{t('users.role')}</label>
            <select value={form.role} onChange={e => setForm({ ...form, role: e.target.value })} className={inputCls}>
              <option value="user">{t('users.role_user_label')}</option>
              <option value="admin">{t('users.role_admin_label')}</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">{t('users.status')}</label>
            <select value={form.status} onChange={e => setForm({ ...form, status: e.target.value })} className={inputCls}>
              <option value="active">{t('users.active')}</option>
              <option value="disabled">{t('users.inactive')}</option>
            </select>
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
          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">{t('users.new_password_optional')}</label>
            <input type="password" autoComplete="new-password" value={form.new_password}
              onChange={e => setForm({ ...form, new_password: e.target.value })} className={inputCls} />
            <p className="text-[11px] text-gray-400 mt-1">{t('users.password_rules_hint')}</p>
          </div>
          <button type="submit" disabled={submitting}
            className="w-full btn-puffy py-3 text-gray-700 font-black disabled:opacity-70">
            {submitting ? t('common.saving') : t('users.save_btn')}
          </button>
        </form>
      </motion.div>
    </motion.div>
  )
}
