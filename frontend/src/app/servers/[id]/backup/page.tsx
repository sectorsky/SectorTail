'use client'
import { useEffect, useState, useCallback } from 'react'
import { useParams } from 'next/navigation'
import AppLayout from '@/components/layout/AppLayout'
import BackButton from '@/components/BackButton'
import LoadingSpinner from '@/components/LoadingSpinner'
import { backupApi } from '@/lib/api'
import { Archive, Plus, RotateCcw, Trash2 } from 'lucide-react'
import { formatBytes, formatDate, extractErrorMessage } from '@/lib/utils'
import toast from 'react-hot-toast'
import { motion } from 'framer-motion'
import { useI18n } from '@/contexts/I18nContext'

export default function BackupPage() {
  const { t } = useI18n()
  const params   = useParams()
  const serverId = params.id as string
  const [backups,  setBackups]  = useState<any[]>([])
  const [loading,  setLoading]  = useState(true)
  const [creating, setCreating] = useState(false)

  const load = useCallback(async () => {
    try {
      const res = await backupApi.list(serverId)
      setBackups(res.data.backups)
    } catch {} finally { setLoading(false) }
  }, [serverId])

  useEffect(() => { load() }, [load])

  const create = async () => {
    setCreating(true)
    try {
      await backupApi.create(serverId)
      toast.success(t('backup.create_success'))
      window.dispatchEvent(new CustomEvent('task-started'))
      setTimeout(load, 2000)
    } catch (e: any) { toast.error(extractErrorMessage(e, t('backup.create_error'))) }
    finally   { setCreating(false) }
  }

  const restore = async (path: string) => {
    if (!confirm(t('backup.restore_confirm'))) return
    try {
      window.dispatchEvent(new CustomEvent('task-started'))
      await backupApi.restore(serverId, path)
      toast.success(t('backup.restore_success'))
    } catch (e: any) { toast.error(extractErrorMessage(e, t('backup.restore_error'))) }
  }

  const del = async (path: string) => {
    if (!confirm(t('backup.delete_confirm'))) return
    await backupApi.delete(serverId, path)
    toast.success(t('backup.delete_success'))
    load()
  }

  return (
    <AppLayout title={t('backup.management_title')}>
      <div className="space-y-4">
        <BackButton serverId={serverId} />

        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Archive size={20} className="text-purple-400" />
            <h2 className="font-black text-gray-800 dark:text-white">{t('backup.management_title')}</h2>
            <p className="text-sm text-gray-500 font-semibold">
              {t('backup.count', { count: backups.length })}
            </p>
          </div>
          <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
            onClick={create} disabled={creating}
            className="btn-puffy px-4 py-2.5 text-gray-700 font-bold text-sm flex items-center gap-2 disabled:opacity-70">
            <Plus size={14} /> {creating ? t('backup.creating') : t('backup.create')}
          </motion.button>
        </div>

        <div className="card-puffy p-4">
          {loading ? (
            <LoadingSpinner className="py-10" />
          ) : backups.length === 0 ? (
            <div className="text-center py-16">
              <Archive size={48} className="mx-auto mb-3 text-gray-300" />
              <p className="font-semibold text-gray-400">{t('backup.no_backups')}</p>
            </div>
          ) : (
            <div className="space-y-2">
              {backups.map(b => (
                <div key={b.path} className="flex items-center justify-between p-4 bg-pastel-blue/10 dark:bg-dream-surface rounded-2xl">
                  <div className="flex items-center gap-3 min-w-0">
                    <Archive size={18} className="text-blue-400 flex-shrink-0" />
                    <div className="min-w-0">
                      <p className="font-bold text-gray-700 dark:text-white truncate">{b.name}</p>
                      <p className="text-xs text-gray-400">{formatDate(b.created_at)} · {formatBytes(b.size_bytes)}</p>
                    </div>
                  </div>
                  <div className="flex gap-2 flex-shrink-0">
                    <button onClick={() => restore(b.path)} className="p-2 rounded-xl hover:bg-blue-100 dark:hover:bg-blue-900/30 text-blue-500" title={t('backup.restore')}>
                      <RotateCcw size={16} />
                    </button>
                    <button onClick={() => del(b.path)} className="p-2 rounded-xl hover:bg-red-100 dark:hover:bg-red-900/30 text-red-400" title={t('backup.delete')}>
                      <Trash2 size={16} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </AppLayout>
  )
}
