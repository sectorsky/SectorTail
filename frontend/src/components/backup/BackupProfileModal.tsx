'use client'
import { useEffect, useMemo, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { HardDrive, Save, Settings, Shield, X } from 'lucide-react'
import { v4 as uuidv4 } from 'uuid'

import BackupPathTree from '@/components/backup/BackupPathTree'
import BackupStorageTargetsEditor from '@/components/backup/BackupStorageTargetsEditor'
import BackupTaskEditor from '@/components/backup/BackupTaskEditor'
import { useI18n } from '@/contexts/I18nContext'
import { BackupCompressionPreset, BackupProfile, BackupStorageTarget, BackupTaskItem } from '@/types'

interface Props {
  serverId: string
  profile?: BackupProfile | null
  onSave: (data: any) => void
  onClose: () => void
}

type Tab = 'basic' | 'target' | 'advanced'

const INPUT = 'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-pink/60 dark:border-dream-border dark:bg-dream-bg dark:text-white'
const PRESETS: BackupCompressionPreset[] = ['none', 'low', 'medium', 'high', 'max']

const emptyTarget = (): BackupStorageTarget => ({
  id: uuidv4(),
  name: 'target-1',
  storage_type: 's3',
  remote_path: '',
  priority: 1,
  is_enabled: true,
  credentials_json: '{\n  \n}',
})

const parseJson = <T,>(raw: string | undefined, fallback: T): T => {
  try {
    return raw ? JSON.parse(raw) : fallback
  } catch {
    return fallback
  }
}

const normalizePreset = (preset?: BackupCompressionPreset) => preset === 'store' ? 'none' : (preset || 'medium')

export default function BackupProfileModal({ serverId, profile, onSave, onClose }: Props) {
  const { t } = useI18n()
  const [tab, setTab] = useState<Tab>('basic')
  const [name, setName] = useState('')
  const [includePaths, setIncludePaths] = useState<string[]>([])
  const [excludePaths, setExcludePaths] = useState<string[]>([])
  const [maxKeepCount, setMaxKeepCount] = useState(0)
  const [maxKeepBytes, setMaxKeepBytes] = useState(0)
  const [maxKeepDays, setMaxKeepDays] = useState(0)
  const [format, setFormat] = useState<'zip' | 'tar.gz' | '7z'>('zip')
  const [compressionMode, setCompressionMode] = useState<'preset' | 'custom'>('preset')
  const [compressionPreset, setCompressionPreset] = useState<BackupCompressionPreset>('medium')
  const [compressionLevel, setCompressionLevel] = useState(6)
  const [preTasks, setPreTasks] = useState<BackupTaskItem[]>([])
  const [postTasks, setPostTasks] = useState<BackupTaskItem[]>([])
  const [storagePath, setStoragePath] = useState('')
  const [storageTargets, setStorageTargets] = useState<BackupStorageTarget[]>([emptyTarget()])
  const [retryLimit, setRetryLimit] = useState(2)
  const [encryptionPassword, setEncryptionPassword] = useState('')

  useEffect(() => {
    if (!profile) {
      setName('')
      setIncludePaths([])
      setExcludePaths([])
      setMaxKeepCount(0)
      setMaxKeepBytes(0)
      setMaxKeepDays(0)
      setFormat('zip')
      setCompressionMode('preset')
      setCompressionPreset('medium')
      setCompressionLevel(6)
      setPreTasks([])
      setPostTasks([])
      setStoragePath('')
      setStorageTargets([emptyTarget()])
      setRetryLimit(2)
      setEncryptionPassword('')
      return
    }

    setName(profile.name)
    setIncludePaths(parseJson(profile.target_include, []))
    setExcludePaths(parseJson(profile.target_exclude, []))
    setMaxKeepCount(profile.max_keep_count)
    setMaxKeepBytes(Math.floor(profile.max_keep_bytes / (1024 ** 3)))
    setMaxKeepDays(profile.max_keep_days)
    setFormat(profile.format)
    setCompressionMode(profile.compression_mode || 'preset')
    setCompressionPreset(normalizePreset(profile.compression_preset))
    setCompressionLevel(profile.compression_level)
    setPreTasks(parseJson(profile.pre_tasks, []))
    setPostTasks(parseJson(profile.post_tasks, []))
    setStoragePath(profile.storage_path || '')
    setStorageTargets(parseJson(profile.storage_targets, []).length ? parseJson(profile.storage_targets, []) : [emptyTarget()])
    setRetryLimit(profile.retry_limit ?? 2)
    setEncryptionPassword(profile.encryption_password || '')
  }, [profile])

  const tabs = useMemo(() => ([
    { id: 'basic' as const, label: t('backup.tab_basic'), icon: Settings },
    { id: 'target' as const, label: t('backup.tab_target'), icon: HardDrive },
    { id: 'advanced' as const, label: t('backup.tab_advanced'), icon: Shield },
  ]), [t])

  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    onSave({
      name,
      target_include: JSON.stringify(includePaths),
      target_exclude: JSON.stringify(excludePaths),
      max_keep_count: maxKeepCount,
      max_keep_bytes: maxKeepBytes * 1024 * 1024 * 1024,
      max_keep_days: maxKeepDays,
      format,
      compression_mode: compressionMode,
      compression_preset: compressionPreset,
      compression_level: compressionLevel,
      pre_tasks: JSON.stringify(preTasks),
      post_tasks: JSON.stringify(postTasks),
      storage_path: storagePath,
      storage_targets: JSON.stringify(storageTargets),
      retry_limit: retryLimit,
      encryption_password: encryptionPassword,
    })
  }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm"
      onClick={(event) => event.target === event.currentTarget && onClose()}
    >
      <motion.div
        initial={{ scale: 0.92, y: 20 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.92, y: 20 }}
        className="card-puffy relative flex max-h-[92vh] w-full max-w-5xl flex-col p-6"
      >
        <button onClick={onClose} className="absolute right-4 top-4 rounded-2xl p-2 text-gray-400 transition hover:bg-white/60 dark:hover:bg-dream-surface">
          <X size={18} />
        </button>
        <h2 className="mb-4 text-xl font-black text-gray-800 dark:text-white">{profile ? t('backup.edit_profile') : t('backup.create_profile')}</h2>
        <div className="mb-4 flex flex-wrap gap-2">
          {tabs.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => setTab(id)}
              className={`rounded-2xl px-4 py-2 text-sm font-black transition ${tab === id ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-gray-800 shadow-btn dark:text-white' : 'bg-white/70 text-gray-500 hover:bg-pastel-blue/20 dark:bg-dream-surface dark:text-gray-300'}`}
            >
              <Icon size={14} className="mr-2 inline" />
              {label}
            </button>
          ))}
        </div>
        <form onSubmit={submit} className="flex-1 space-y-4 overflow-y-auto pr-1">
          <AnimatePresence mode="wait">
            {tab === 'basic' && (
              <motion.div key="basic" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} className="space-y-4">
                <label className="block">
                  <span className="mb-1 block text-xs font-bold text-gray-500">{t('backup.profile_name')}</span>
                  <input required value={name} onChange={(event) => setName(event.target.value)} className={INPUT} placeholder={t('backup.profile_name_placeholder')} />
                </label>
                <div className="grid gap-3 md:grid-cols-3">
                  <label className="block">
                    <span className="mb-1 block text-xs font-bold text-gray-500">{t('backup.max_count')}</span>
                    <input type="number" min="0" value={maxKeepCount} onChange={(event) => setMaxKeepCount(Number(event.target.value))} className={INPUT} />
                  </label>
                  <label className="block">
                    <span className="mb-1 block text-xs font-bold text-gray-500">{t('backup.max_gb')}</span>
                    <input type="number" min="0" value={maxKeepBytes} onChange={(event) => setMaxKeepBytes(Number(event.target.value))} className={INPUT} />
                  </label>
                  <label className="block">
                    <span className="mb-1 block text-xs font-bold text-gray-500">{t('backup.max_days')}</span>
                    <input type="number" min="0" value={maxKeepDays} onChange={(event) => setMaxKeepDays(Number(event.target.value))} className={INPUT} />
                  </label>
                </div>
                <p className="rounded-2xl bg-pastel-yellow/40 px-4 py-3 text-xs font-semibold text-gray-600 dark:bg-dream-bg dark:text-gray-300">{t('backup.unlimited_note')}</p>
                <div className="grid gap-3 md:grid-cols-2">
                  <label className="block">
                    <span className="mb-1 block text-xs font-bold text-gray-500">{t('backup.format')}</span>
                    <select value={format} onChange={(event) => setFormat(event.target.value as 'zip' | 'tar.gz' | '7z')} className={INPUT}>
                      <option value="zip">ZIP</option>
                      <option value="tar.gz">TAR.GZ</option>
                      <option value="7z">7Z</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="mb-1 block text-xs font-bold text-gray-500">{t('backup.local_storage_path')}</span>
                    <input value={storagePath} onChange={(event) => setStoragePath(event.target.value)} className={INPUT} placeholder={t('backup.local_storage_path_placeholder')} />
                  </label>
                </div>
                <div className="grid gap-3 md:grid-cols-2">
                  <label className="block">
                    <span className="mb-1 block text-xs font-bold text-gray-500">{t('backup.compression_mode')}</span>
                    <select value={compressionMode} onChange={(event) => setCompressionMode(event.target.value as 'preset' | 'custom')} className={INPUT}>
                      <option value="preset">{t('backup.compression_mode_preset')}</option>
                      <option value="custom">{t('backup.compression_mode_custom')}</option>
                    </select>
                  </label>
                  {compressionMode === 'preset' ? (
                    <label className="block">
                      <span className="mb-1 block text-xs font-bold text-gray-500">{t('backup.compression')}</span>
                      <select value={compressionPreset} onChange={(event) => setCompressionPreset(event.target.value as BackupCompressionPreset)} className={INPUT}>
                        {PRESETS.map((preset) => (
                          <option key={preset} value={preset}>{t(`backup.compression_preset_${preset}`)}</option>
                        ))}
                      </select>
                    </label>
                  ) : (
                    <label className="block">
                      <span className="mb-1 block text-xs font-bold text-gray-500">{t('backup.compression_level')}</span>
                      <div className="space-y-2 rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-3 dark:border-dream-border dark:bg-dream-bg">
                        <input type="range" min="0" max="9" value={compressionLevel} onChange={(event) => setCompressionLevel(Number(event.target.value))} className="w-full accent-pink-500" />
                        <input type="number" min="0" max="9" value={compressionLevel} onChange={(event) => setCompressionLevel(Number(event.target.value))} className={INPUT} />
                      </div>
                    </label>
                  )}
                </div>
              </motion.div>
            )}
            {tab === 'target' && (
              <motion.div key="target" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} className="grid gap-4 xl:grid-cols-2">
                <BackupPathTree serverId={serverId} mode="include" selected={includePaths} onChange={setIncludePaths} />
                <BackupPathTree serverId={serverId} mode="exclude" selected={excludePaths} onChange={setExcludePaths} />
              </motion.div>
            )}
            {tab === 'advanced' && (
              <motion.div key="advanced" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} className="space-y-4">
                <div className="grid gap-4 xl:grid-cols-2">
                  <BackupTaskEditor label={t('backup.pre_tasks')} tasks={preTasks} onChange={setPreTasks} />
                  <BackupTaskEditor label={t('backup.post_tasks')} tasks={postTasks} onChange={setPostTasks} />
                </div>
                <div className="grid gap-3 md:grid-cols-2">
                  <label className="block">
                    <span className="mb-1 block text-xs font-bold text-gray-500">{t('backup.retry_limit')}</span>
                    <input type="number" min="0" max="10" value={retryLimit} onChange={(event) => setRetryLimit(Number(event.target.value))} className={INPUT} />
                  </label>
                  <label className="block">
                    <span className="mb-1 block text-xs font-bold text-gray-500">{t('backup.encryption_pass')}</span>
                    <input type="password" value={encryptionPassword} onChange={(event) => setEncryptionPassword(event.target.value)} className={INPUT} placeholder={t('backup.encryption_placeholder')} />
                  </label>
                </div>
                <BackupStorageTargetsEditor value={storageTargets} onChange={setStorageTargets} />
              </motion.div>
            )}
          </AnimatePresence>
          <div className="flex gap-3 pt-2">
            <button type="button" onClick={onClose} className="flex-1 rounded-2xl border-2 border-gray-200 py-3 font-bold text-gray-500 transition hover:bg-gray-50">
              {t('common.cancel')}
            </button>
            <button type="submit" className="btn-puffy flex-1 py-3 font-bold text-gray-700">
              <Save size={16} className="mr-2 inline" />
              {t('common.save')}
            </button>
          </div>
        </form>
      </motion.div>
    </motion.div>
  )
}
