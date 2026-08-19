'use client'
/**
 * [今回追加] ユーザー追加モーダル (admin/users/page.tsx から分離)。
 * 既存項目に加えて permission_level (1..100) を指定できる。
 * role=admin を選んだ場合はサーバー側で常に最上位レベル (1) に揃えられるため、
 * ここでは入力を無効化する。
 */
import { useState } from 'react'
import { motion } from 'framer-motion'
import { X } from 'lucide-react'
import toast from 'react-hot-toast'
import { userApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'

interface Props {
  onClose: () => void
  onCreated: () => void
}

export default function CreateUserModal({ onClose, onCreated }: Props) {
  const { t } = useI18n()
  const [form, setForm] = useState({
    username: '', password: '', display_name: '', role: 'user', permission_level: 100,
  })

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await userApi.create({ ...form, permission_level: Number(form.permission_level) })
      toast.success(t('users.create_success'))
      onCreated(); onClose()
    } catch (err: any) {
      toast.error(extractErrorMessage(err, t('users.create_error'), t))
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
        className="card-puffy w-full max-w-md p-8 relative max-h-[90vh] overflow-y-auto">
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100" aria-label={t('common.cancel')}>
          <X size={18} />
        </button>
        <h2 className="text-xl font-black text-gray-800 dark:text-white mb-5">{t('users.add_modal_title')}</h2>
        <form onSubmit={submit} className="space-y-4">
          {FIELDS.map(({ key, label, type, required }) => (
            <div key={key}>
              <label className="block text-xs font-bold text-gray-500 mb-1">{label}</label>
              <input type={type} required={required}
                value={(form as any)[key]} onChange={e => setForm({ ...form, [key]: e.target.value })}
                className={inputCls} />
            </div>
          ))}
          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">{t('users.role')}</label>
            <select value={form.role} onChange={e => setForm({ ...form, role: e.target.value })} className={inputCls}>
              <option value="user">{t('users.role_user_label')}</option>
              <option value="admin">{t('users.role_admin_label')}</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">{t('users.permission_level')}</label>
            <input type="number" min={1} max={100} disabled={form.role === 'admin'}
              value={form.permission_level}
              onChange={e => setForm({ ...form, permission_level: Number(e.target.value) })}
              className={inputCls} />
            <p className="text-[11px] text-gray-400 mt-1">
              {form.role === 'admin' ? t('users.permission_admin') : t('users.permission_hint')}
            </p>
          </div>
          <button type="submit" className="w-full btn-puffy py-3 text-gray-700 font-black">{t('users.create_btn')}</button>
        </form>
      </motion.div>
    </motion.div>
  )
}
