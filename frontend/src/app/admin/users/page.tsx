'use client'
import { useEffect, useState } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import { userApi } from '@/lib/api'
import { Plus, Trash2, X } from 'lucide-react'
import { formatDate, extractErrorMessage } from '@/lib/utils'
import toast from 'react-hot-toast'
import { motion, AnimatePresence } from 'framer-motion'
import { useI18n } from '@/contexts/I18nContext'

function CreateUserModal({ onClose, onCreated }: any) {
  const { t } = useI18n()
  const [form, setForm] = useState({ username: '', password: '', display_name: '', role: 'user' })
  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await userApi.create(form)
      toast.success(t('users.create_success'))
      onCreated(); onClose()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('users.create_error')))
    }
  }
  const FIELDS = [
    { key: 'username',     label: t('users.username'),     type: 'text',     required: true },
    { key: 'password',     label: t('users.password'),     type: 'password', required: true },
    { key: 'display_name', label: t('users.display_name'), type: 'text',     required: false },
  ]
  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}>
      <motion.div initial={{ scale: 0.9 }} animate={{ scale: 1 }} exit={{ scale: 0.9 }} className="card-puffy w-full max-w-md p-8 relative">
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100"><X size={18} /></button>
        <h2 className="text-xl font-black text-gray-800 dark:text-white mb-5">{t('users.add_modal_title')}</h2>
        <form onSubmit={submit} className="space-y-4">
          {FIELDS.map(({ key, label, type, required }) => (
            <div key={key}>
              <label className="block text-xs font-bold text-gray-500 mb-1">{label}</label>
              <input type={type} required={required}
                value={(form as any)[key]} onChange={e => setForm({ ...form, [key]: e.target.value })}
                className="w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none" />
            </div>
          ))}
          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">{t('users.role')}</label>
            <select value={form.role} onChange={e => setForm({ ...form, role: e.target.value })}
              className="w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none">
              <option value="user">{t('users.role_user_label')}</option>
              <option value="admin">{t('users.role_admin_label')}</option>
            </select>
          </div>
          <button type="submit" className="w-full btn-puffy py-3 text-gray-700 font-black">{t('users.create_btn')}</button>
        </form>
      </motion.div>
    </motion.div>
  )
}

export default function UsersPage() {
  const { t } = useI18n()
  const [users, setUsers]       = useState<any[]>([])
  const [showCreate, setShowCreate] = useState(false)

  const load = () => userApi.list().then(r => setUsers(r.data)).catch(() => {})
  useEffect(() => { load() }, [])

  const del = async (id: string, name: string) => {
    if (!confirm(t('users.delete_confirm_name', { name }))) return
    await userApi.delete(id)
    toast.success(t('users.delete_success'))
    load()
  }

  return (
    <AppLayout title={t('users.title')}>
      <div className="space-y-4">
        <div className="flex justify-end">
          <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} onClick={() => setShowCreate(true)}
            className="btn-puffy px-4 py-2.5 text-gray-700 font-bold text-sm flex items-center gap-2">
            <Plus size={14} /> {t('users.add_user')}
          </motion.button>
        </div>

        <div className="card-puffy p-4">
          <table className="w-full">
            <thead>
              <tr className="text-left text-xs font-bold text-gray-400 border-b border-pastel-blue/20 pb-2">
                <th className="pb-3 pl-2">{t('users.username')}</th>
                <th className="pb-3">{t('users.display_name')}</th>
                <th className="pb-3">{t('users.role')}</th>
                <th className="pb-3">{t('common.confirm')}</th>
                <th className="pb-3">{t('users.last_login')}</th>
                <th className="pb-3"></th>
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
                  <td className="py-3 text-xs text-gray-400">{u.last_login ? formatDate(u.last_login) : '-'}</td>
                  <td className="py-3 pr-2">
                    {u.username !== 'admin' && (
                      <button onClick={() => del(u.id, u.username)} className="p-1.5 rounded-lg hover:bg-red-100 text-red-400">
                        <Trash2 size={14} />
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <AnimatePresence>
        {showCreate && <CreateUserModal onClose={() => setShowCreate(false)} onCreated={load} />}
      </AnimatePresence>
    </AppLayout>
  )
}
