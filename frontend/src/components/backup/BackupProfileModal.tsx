import { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import { X, Save, Settings, Shield, HardDrive, Play } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { BackupProfile } from '@/types'

interface Props {
  profile?: BackupProfile | null
  onSave: (data: any) => void
  onClose: () => void
}

export default function BackupProfileModal({ profile, onSave, onClose }: Props) {
  const { t } = useI18n()
  const [tab, setTab] = useState<'basic' | 'target' | 'advanced'>('basic')
  
  const [form, setForm] = useState({
    name: '',
    target_include: '',
    target_exclude: '',
    max_keep_count: 0,
    max_keep_bytes: 0,
    max_keep_days: 0,
    format: 'zip',
    compression_level: 6,
    pre_tasks: '[]',
    post_tasks: '[]',
    encryption_password: ''
  })

  useEffect(() => {
    if (profile) {
      setForm({
        name: profile.name,
        target_include: JSON.parse(profile.target_include || '[]').join('\n'),
        target_exclude: JSON.parse(profile.target_exclude || '[]').join('\n'),
        max_keep_count: profile.max_keep_count,
        max_keep_bytes: profile.max_keep_bytes / (1024 * 1024 * 1024),
        max_keep_days: profile.max_keep_days,
        format: profile.format,
        compression_level: profile.compression_level,
        pre_tasks: profile.pre_tasks,
        post_tasks: profile.post_tasks,
        encryption_password: profile.encryption_password || ''
      })
    }
  }, [profile])

  const submit = (e: React.FormEvent) => {
    e.preventDefault()
    const payload = {
      ...form,
      target_include: JSON.stringify(form.target_include.split('\n').filter(Boolean)),
      target_exclude: JSON.stringify(form.target_exclude.split('\n').filter(Boolean)),
      max_keep_bytes: form.max_keep_bytes * 1024 * 1024 * 1024
    }
    onSave(payload)
  }

  const applyPreset = (type: string) => {
    if (type === 'all') {
      setForm(f => ({ ...f, target_include: '', target_exclude: '' }))
    } else if (type === 'world') {
      setForm(f => ({ ...f, target_include: 'world\nworld_nether\nworld_the_end', target_exclude: '' }))
    }
  }

  const INPUT_CLS = "w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white"

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4" onClick={e => e.target === e.currentTarget && onClose()}>
      <motion.div initial={{ scale: 0.9, y: 20 }} animate={{ scale: 1, y: 0 }} exit={{ scale: 0.9, y: 20 }} className="card-puffy w-full max-w-2xl p-6 relative max-h-[90vh] flex flex-col">
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface"><X size={18} /></button>
        <h2 className="text-xl font-black text-gray-800 dark:text-white mb-4">{profile ? t('backup.edit_profile') : t('backup.create_profile')}</h2>

        <div className="flex gap-2 mb-4 border-b border-pastel-blue/20 pb-2">
          <button onClick={() => setTab('basic')} className={`px-4 py-2 rounded-xl font-bold text-sm ${tab === 'basic' ? 'bg-pastel-blue text-blue-800' : 'text-gray-500 hover:bg-gray-100'}`}><Settings size={14} className="inline mr-1"/> {t('backup.tab_basic')}</button>
          <button onClick={() => setTab('target')} className={`px-4 py-2 rounded-xl font-bold text-sm ${tab === 'target' ? 'bg-pastel-blue text-blue-800' : 'text-gray-500 hover:bg-gray-100'}`}><HardDrive size={14} className="inline mr-1"/> {t('backup.tab_target')}</button>
          <button onClick={() => setTab('advanced')} className={`px-4 py-2 rounded-xl font-bold text-sm ${tab === 'advanced' ? 'bg-pastel-blue text-blue-800' : 'text-gray-500 hover:bg-gray-100'}`}><Shield size={14} className="inline mr-1"/> {t('backup.tab_advanced')}</button>
        </div>

        <form onSubmit={submit} className="flex-1 overflow-y-auto pr-2 space-y-4">
          {tab === 'basic' && (
            <div className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-gray-500 mb-1">{t('backup.profile_name')} *</label>
                <input required value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} className={INPUT_CLS} placeholder="Daily Backup" />
              </div>
              <div className="grid grid-cols-3 gap-3">
                <div><label className="block text-xs font-bold text-gray-500 mb-1">{t('backup.max_count')}</label><input type="number" value={form.max_keep_count} onChange={e => setForm(f => ({ ...f, max_keep_count: Number(e.target.value) }))} className={INPUT_CLS} /></div>
                <div><label className="block text-xs font-bold text-gray-500 mb-1">{t('backup.max_gb')}</label><input type="number" value={form.max_keep_bytes} onChange={e => setForm(f => ({ ...f, max_keep_bytes: Number(e.target.value) }))} className={INPUT_CLS} /></div>
                <div><label className="block text-xs font-bold text-gray-500 mb-1">{t('backup.max_days')}</label><input type="number" value={form.max_keep_days} onChange={e => setForm(f => ({ ...f, max_keep_days: Number(e.target.value) }))} className={INPUT_CLS} /></div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-bold text-gray-500 mb-1">{t('backup.format')}</label>
                  <select value={form.format} onChange={e => setForm(f => ({ ...f, format: e.target.value }))} className={INPUT_CLS}>
                    <option value="zip">ZIP</option>
                    <option value="tar.gz">TAR.GZ</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-bold text-gray-500 mb-1">{t('backup.compression')} (0-9)</label>
                  <input type="number" min="0" max="9" value={form.compression_level} onChange={e => setForm(f => ({ ...f, compression_level: Number(e.target.value) }))} className={INPUT_CLS} />
                </div>
              </div>
            </div>
          )}

          {tab === 'target' && (
            <div className="space-y-4">
              <div className="flex gap-2">
                <button type="button" onClick={() => applyPreset('all')} className="px-3 py-1.5 bg-gray-100 rounded-lg text-xs font-bold">{t('backup.preset_all')}</button>
                <button type="button" onClick={() => applyPreset('world')} className="px-3 py-1.5 bg-gray-100 rounded-lg text-xs font-bold">{t('backup.preset_world')}</button>
              </div>
              <div>
                <label className="block text-xs font-bold text-gray-500 mb-1">{t('backup.include_paths')} (1行1パス)</label>
                <textarea value={form.target_include} onChange={e => setForm(f => ({ ...f, target_include: e.target.value }))} className={`${INPUT_CLS} h-24 font-mono text-sm`} placeholder="world&#10;plugins" />
              </div>
              <div>
                <label className="block text-xs font-bold text-gray-500 mb-1">{t('backup.exclude_paths')} (1行1パス)</label>
                <textarea value={form.target_exclude} onChange={e => setForm(f => ({ ...f, target_exclude: e.target.value }))} className={`${INPUT_CLS} h-24 font-mono text-sm`} placeholder="plugins/dynmap/web" />
              </div>
            </div>
          )}

          {tab === 'advanced' && (
            <div className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-gray-500 mb-1">{t('backup.encryption_pass')}</label>
                <input type="password" value={form.encryption_password} onChange={e => setForm(f => ({ ...f, encryption_password: e.target.value }))} className={INPUT_CLS} placeholder="AES-256 Encryption" />
              </div>
              <div>
                <label className="block text-xs font-bold text-gray-500 mb-1">{t('backup.pre_tasks')}</label>
                <select value={form.pre_tasks} onChange={e => setForm(f => ({ ...f, pre_tasks: e.target.value }))} className={INPUT_CLS}>
                  <option value="[]">{t('common.none')}</option>
                  <option value='["stop_server"]'>{t('backup.task_stop')}</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-bold text-gray-500 mb-1">{t('backup.post_tasks')}</label>
                <select value={form.post_tasks} onChange={e => setForm(f => ({ ...f, post_tasks: e.target.value }))} className={INPUT_CLS}>
                  <option value="[]">{t('common.none')}</option>
                  <option value='["start_server"]'>{t('backup.task_start')}</option>
                </select>
              </div>
            </div>
          )}

          <div className="pt-4 flex gap-3">
            <button type="button" onClick={onClose} className="flex-1 py-3 rounded-2xl border-2 border-gray-200 text-gray-500 font-bold hover:bg-gray-50">{t('common.cancel')}</button>
            <button type="submit" className="flex-1 btn-puffy py-3 text-gray-700 font-bold"><Save size={16} className="inline mr-2"/>{t('common.save')}</button>
          </div>
        </form>
      </motion.div>
    </motion.div>
  )
}
