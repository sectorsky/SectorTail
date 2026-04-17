'use client'
import { useEffect, useState, useCallback } from 'react'
import { useParams } from 'next/navigation'
import AppLayout from '@/components/layout/AppLayout'
import BackButton from '@/components/BackButton'
import LoadingSpinner from '@/components/LoadingSpinner'
import { backupApi } from '@/lib/api'
import { Archive, Plus, RotateCcw, Trash2, Play, Settings, Upload, Calendar } from 'lucide-react'
import { formatBytes, formatDate, extractErrorMessage } from '@/lib/utils'
import toast from 'react-hot-toast'
import { motion, AnimatePresence } from 'framer-motion'
import { useI18n } from '@/contexts/I18nContext'
import { BackupProfile } from '@/types'
import BackupProfileModal from '@/components/backup/BackupProfileModal'
import RestoreModal from '@/components/backup/RestoreModal'

export default function BackupPage() {
  const { t } = useI18n()
  const params   = useParams()
  const serverId = params.id as string
  const [profiles, setProfiles] = useState<BackupProfile[]>([])
  const[backups,  setBackups]  = useState<any[]>([])
  const [loading,  setLoading]  = useState(true)
  const [showModal, setShowModal] = useState(false)
  const[editProfile, setEditProfile] = useState<BackupProfile | null>(null)
  
  const[restoreTarget, setRestoreTarget] = useState<any>(null)
  const [filterDate, setFilterDate] = useState('')
  const[uploading, setUploading] = useState(false)

  const load = useCallback(async () => {
    try {
      const [pRes, bRes] = await Promise.all([
        backupApi.listProfiles(serverId),
        backupApi.list(serverId)
      ])
      setProfiles(pRes.data)
      setBackups(bRes.data.backups)
    } catch {} finally { setLoading(false) }
  }, [serverId])

  useEffect(() => { load() }, [load])

  const handleSaveProfile = async (data: any) => {
    try {
      if (editProfile) {
        await backupApi.updateProfile(serverId, editProfile.id, data)
        toast.success(t('common.success'))
      } else {
        await backupApi.createProfile(serverId, data)
        toast.success(t('common.success'))
      }
      setShowModal(false)
      load()
    } catch (e: any) { toast.error(extractErrorMessage(e, t('common.error'))) }
  }

  const handleDeleteProfile = async (id: string) => {
    if (!confirm(t('common.confirm'))) return
    try {
      await backupApi.deleteProfile(serverId, id)
      toast.success(t('common.success'))
      load()
    } catch { toast.error(t('common.error')) }
  }

  const runProfile = async (id: string) => {
    try {
      await backupApi.runProfile(serverId, id)
      toast.success(t('backup.create_success'))
    } catch { toast.error(t('backup.create_error')) }
  }

  const handleRestore = async (options: any) => {
    try {
      await backupApi.restore(serverId, restoreTarget.path, options)
      toast.success(t('backup.restore_success'))
      setRestoreTarget(null)
    } catch (e: any) { toast.error(extractErrorMessage(e, t('backup.restore_error'))) }
  }

  const del = async (path: string) => {
    if (!confirm(t('backup.delete_confirm'))) return
    await backupApi.delete(serverId, path)
    toast.success(t('backup.delete_success'))
    load()
  }

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setUploading(true)
    try {
      await backupApi.upload(serverId, file)
      toast.success(t('common.success'))
      load()
    } catch { toast.error(t('common.error')) }
    finally { setUploading(false) }
  }

  const filteredBackups = backups.filter(b => {
    if (!filterDate) return true
    return b.created_at.startsWith(filterDate)
  })

  return (
    <AppLayout title={t('backup.management_title')}>
      <div className="space-y-6">
        <BackButton serverId={serverId} />

        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Archive size={20} className="text-purple-400" />
            <h2 className="font-black text-gray-800 dark:text-white">{t('backup.profiles')}</h2>
          </div>
          <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
            onClick={() => { setEditProfile(null); setShowModal(true) }}
            className="btn-puffy px-4 py-2.5 text-gray-700 font-bold text-sm flex items-center gap-2">
            <Plus size={14} /> {t('backup.create_profile')}
          </motion.button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {profiles.map(p => (
            <div key={p.id} className="card-puffy p-5 flex flex-col">
              <div className="flex items-center justify-between mb-3">
                <h3 className="font-bold text-gray-800 dark:text-white truncate">{p.name}</h3>
                <div className="flex gap-1">
                  <button onClick={() => { setEditProfile(p); setShowModal(true) }} className="p-1.5 text-gray-400 hover:bg-gray-100 rounded-lg"><Settings size={14}/></button>
                  <button onClick={() => handleDeleteProfile(p.id)} className="p-1.5 text-red-400 hover:bg-red-50 rounded-lg"><Trash2 size={14}/></button>
                </div>
              </div>
              <div className="text-xs text-gray-500 space-y-1 mb-4 flex-1">
                <p>Format: {p.format} (Level {p.compression_level})</p>
                <p>Keep: {p.max_keep_count || '∞'} files / {p.max_keep_days || '∞'} days</p>
              </div>
              <button onClick={() => runProfile(p.id)} className="w-full py-2 bg-pastel-blue/20 text-blue-700 font-bold rounded-xl hover:bg-pastel-blue/40 transition-colors flex items-center justify-center gap-2">
                <Play size={14}/> {t('backup.run_now')}
              </button>
            </div>
          ))}
          {profiles.length === 0 && !loading && (
            <div className="col-span-full text-center py-10 text-gray-400 border-2 border-dashed border-gray-200 rounded-3xl">
              {t('backup.no_profiles')}
            </div>
          )}
        </div>

        <div className="flex items-center justify-between mt-8 mb-4 flex-wrap gap-3">
          <h2 className="font-black text-gray-800 dark:text-white">{t('backup.history')}</h2>
          <div className="flex items-center gap-2">
            <div className="relative">
              <Calendar size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
              <input type="date" value={filterDate} onChange={e => setFilterDate(e.target.value)} className="pl-9 pr-3 py-2 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white text-sm focus:outline-none" />
            </div>
            <label className="btn-puffy px-4 py-2 text-gray-700 font-bold text-sm cursor-pointer flex items-center gap-2">
              <Upload size={14} /> {uploading ? t('common.loading') : t('common.add')}
              <input type="file" accept=".zip,.tar.gz,.tgz,.7z" className="hidden" onChange={handleUpload} disabled={uploading} />
            </label>
          </div>
        </div>

        <div className="card-puffy p-4">
          {loading ? (
            <LoadingSpinner className="py-10" />
          ) : filteredBackups.length === 0 ? (
            <div className="text-center py-16">
              <Archive size={48} className="mx-auto mb-3 text-gray-300" />
              <p className="font-semibold text-gray-400">{t('backup.no_backups')}</p>
            </div>
          ) : (
            <div className="space-y-2">
              {filteredBackups.map(b => (
                <div key={b.path} className="flex items-center justify-between p-4 bg-pastel-blue/10 dark:bg-dream-surface rounded-2xl">
                  <div className="flex items-center gap-3 min-w-0">
                    <Archive size={18} className="text-blue-400 flex-shrink-0" />
                    <div className="min-w-0">
                      <p className="font-bold text-gray-700 dark:text-white truncate">{b.name}</p>
                      <p className="text-xs text-gray-400">{formatDate(b.created_at)} · {formatBytes(b.size_bytes)}</p>
                    </div>
                  </div>
                  <div className="flex gap-2 flex-shrink-0">
                    <button onClick={() => setRestoreTarget(b)} className="p-2 rounded-xl hover:bg-blue-100 dark:hover:bg-blue-900/30 text-blue-500" title={t('backup.restore')}>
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

      <AnimatePresence>
        {showModal && <BackupProfileModal profile={editProfile} onSave={handleSaveProfile} onClose={() => setShowModal(false)} />}
        {restoreTarget && <RestoreModal serverId={serverId} backupPath={restoreTarget.path} backupName={restoreTarget.name} onRestore={handleRestore} onClose={() => setRestoreTarget(null)} />}
      </AnimatePresence>
    </AppLayout>
  )
}
