'use client'
import { useEffect, useState, useCallback } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import { schedulerApi, backupApi, serverApi } from '@/lib/api'
import { Calendar, Plus, Trash2, Settings, ToggleLeft, ToggleRight } from 'lucide-react'
import { formatDate, extractErrorMessage } from '@/lib/utils'
import toast from 'react-hot-toast'
import { motion, AnimatePresence } from 'framer-motion'
import { useI18n } from '@/contexts/I18nContext'
import SchedulerProfileModal from '@/components/scheduler/SchedulerProfileModal'

export default function AdminSchedulerPage() {
  const { t } = useI18n()
  const [profiles, setProfiles] = useState<any[]>([])
  const [servers, setServers] = useState<any[]>([])
  const [backupProfiles, setBackupProfiles] = useState<any[]>([])
  const [loading,  setLoading]  = useState(true)
  const[showModal, setShowModal] = useState(false)
  const [editProfile, setEditProfile] = useState<any | null>(null)

  const load = useCallback(async () => {
    try {
      const[pRes, sRes] = await Promise.all([
        schedulerApi.listProfiles(),
        serverApi.list()
      ])
      setProfiles(pRes.data)
      setServers(sRes.data)
      
      const bpPromises = sRes.data.map((s: any) => backupApi.listProfiles(s.id))
      const bpResults = await Promise.all(bpPromises)
      const allBps = bpResults.flatMap(r => r.data)
      setBackupProfiles(allBps)
    } catch {} finally { setLoading(false) }
  }, [])

  useEffect(() => { load() }, [load])

  const handleSaveProfile = async (data: any) => {
    try {
      if (editProfile) {
        await schedulerApi.updateProfile(editProfile.id, data)
        toast.success(t('common.success'))
      } else {
        await schedulerApi.createProfile(data)
        toast.success(t('common.success'))
      }
      setShowModal(false)
      load()
    } catch (e: any) { toast.error(extractErrorMessage(e, t('common.error'))) }
  }

  const handleDeleteProfile = async (id: string) => {
    if (!confirm(t('common.confirm'))) return
    try {
      await schedulerApi.deleteProfile(id)
      toast.success(t('common.success'))
      load()
    } catch { toast.error(t('common.error')) }
  }

  const toggleProfile = async (id: string) => {
    try {
      await schedulerApi.toggleProfile(id)
      load()
    } catch { toast.error(t('common.error')) }
  }

  return (
    <AppLayout title={t('scheduler.title')}>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Calendar size={20} className="text-yellow-500" />
            <h2 className="font-black text-gray-800 dark:text-white">{t('scheduler.title')} (Global)</h2>
          </div>
          <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
            onClick={() => { setEditProfile(null); setShowModal(true) }}
            className="btn-puffy px-4 py-2.5 text-gray-700 font-bold text-sm flex items-center gap-2">
            <Plus size={14} /> {t('scheduler.create_profile')}
          </motion.button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {profiles.map(p => {
            let triggerStr = ''
            try {
              const cfg = JSON.parse(p.trigger_config)
              triggerStr = p.trigger_type === 'cron' ? `CRON: ${cfg.cron}` : `Resource: ${cfg.metric} >= ${cfg.threshold}`
            } catch {}
            const taskCount = JSON.parse(p.tasks || '[]').length

            return (
              <div key={p.id} className={`card-puffy p-5 flex flex-col ${!p.is_enabled ? 'opacity-60' : ''}`}>
                <div className="flex items-center justify-between mb-3">
                  <h3 className="font-bold text-gray-800 dark:text-white truncate">{p.name}</h3>
                  <div className="flex gap-1">
                    <button onClick={() => toggleProfile(p.id)} className="p-1.5 text-gray-400 hover:bg-gray-100 rounded-lg">
                      {p.is_enabled ? <ToggleRight size={18} className="text-green-500"/> : <ToggleLeft size={18}/>}
                    </button>
                    <button onClick={() => { setEditProfile(p); setShowModal(true) }} className="p-1.5 text-gray-400 hover:bg-gray-100 rounded-lg"><Settings size={14}/></button>
                    <button onClick={() => handleDeleteProfile(p.id)} className="p-1.5 text-red-400 hover:bg-red-50 rounded-lg"><Trash2 size={14}/></button>
                  </div>
                </div>
                <div className="text-xs text-gray-500 space-y-1 mb-4 flex-1">
                  <p className="font-mono bg-gray-100 dark:bg-dream-bg px-2 py-1 rounded inline-block">{triggerStr}</p>
                  <p>{taskCount} tasks configured</p>
                  <p>Last run: {p.last_run ? formatDate(p.last_run) : 'Never'}</p>
                </div>
              </div>
            )
          })}
          {profiles.length === 0 && !loading && (
            <div className="col-span-full text-center py-10 text-gray-400 border-2 border-dashed border-gray-200 rounded-3xl">
              {t('scheduler.no_profiles')}
            </div>
          )}
        </div>
      </div>

      <AnimatePresence>
        {showModal && <SchedulerProfileModal profile={editProfile} servers={servers} backupProfiles={backupProfiles} onSave={handleSaveProfile} onClose={() => setShowModal(false)} />}
      </AnimatePresence>
    </AppLayout>
  )
}
