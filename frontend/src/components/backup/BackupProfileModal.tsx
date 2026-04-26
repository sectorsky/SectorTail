'use client'
/**
 * バックアッププロファイル編集モーダル。
 *
 * 修正 (今回):
 *  1. 「対象」タブで `include` か `exclude` の **どちらか一方** だけを編集できるようにする。
 *     UI 上にモード選択 (`backup.target_mode_label`) を出し、選ばれていない側のツリーは disabled。
 *     既存データで両方設定済みの場合は include を優先し、exclude は表示上クリアする
 *     (DB 上の値はユーザーが保存するまで変わらない)。
 *  2. 高度タブで destination が **自動追加されない** ようにする。
 *     新規プロファイル時の初期 storageTargets を `[]` にする。
 *     既存プロファイルでも `parseJson(...)` の結果が空配列ならそのまま空配列として扱う。
 *  3. (子コンポーネント `BackupStorageTargetsEditor` 側で対応)
 *     新規 destination の既定種別は `google_drive`、Local Disk は種別選択肢から除外。
 *  4. 圧縮プリセットの翻訳キー (`backup.compression_preset_*`) は i18n に追加済み。
 *  5. すべての文言は i18n キー (`t(...)`) 経由。
 */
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
type TargetMode = 'include' | 'exclude'

const INPUT = 'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-pink/60 dark:border-dream-border dark:bg-dream-bg dark:text-white'
const PRESETS: BackupCompressionPreset[] = ['none', 'low', 'medium', 'high', 'max']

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
  // 修正: 対象モード (include / exclude) の単一選択
  const [targetMode, setTargetMode] = useState<TargetMode>('include')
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
  // 修正: 自動初期 destination を作らない (`[]`)
  const [storageTargets, setStorageTargets] = useState<BackupStorageTarget[]>([])
  const [retryLimit, setRetryLimit] = useState(2)
  const [encryptionPassword, setEncryptionPassword] = useState('')

  useEffect(() => {
    if (!profile) {
      setName('')
      setIncludePaths([])
      setExcludePaths([])
      setTargetMode('include')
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
      // 修正: 新規作成時に空の destination 行を 1 件作らない
      setStorageTargets([])
      setRetryLimit(2)
      setEncryptionPassword('')
      return
    }

    setName(profile.name)
    const includes = parseJson<string[]>(profile.target_include, [])
    const excludes = parseJson<string[]>(profile.target_exclude, [])
    // 修正: 既存データで両方設定済みなら include を優先し、exclude を画面上クリア。
    //       (保存ボタンを押すまで DB 側は変更されない)
    if (includes.length > 0 && excludes.length > 0) {
      setIncludePaths(includes)
      setExcludePaths([])
      setTargetMode('include')
    } else if (excludes.length > 0) {
      setIncludePaths([])
      setExcludePaths(excludes)
      setTargetMode('exclude')
    } else {
      setIncludePaths(includes)
      setExcludePaths(excludes)
      setTargetMode('include')
    }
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
    // 修正: 既存値が空配列なら空のまま (auto add しない)
    setStorageTargets(parseJson<BackupStorageTarget[]>(profile.storage_targets, []))
    setRetryLimit(profile.retry_limit ?? 2)
    setEncryptionPassword(profile.encryption_password || '')
  }, [profile])

  const tabs = useMemo(() => ([
    { id: 'basic' as const, label: t('backup.tab_basic'), icon: Settings },
    { id: 'target' as const, label: t('backup.tab_target'), icon: HardDrive },
    { id: 'advanced' as const, label: t('backup.tab_advanced'), icon: Shield },
  ]), [t])

  // 修正: モードが切り替わったタイミングで反対側を自動でクリアする。
  const handleTargetModeChange = (next: TargetMode) => {
    if (next === targetMode) return
    if (next === 'include') {
      setExcludePaths([])
    } else {
      setIncludePaths([])
    }
    setTargetMode(next)
  }

  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    onSave({
      name,
      // 修正: 選択中モード以外の側は空配列で送信し、データ上もどちらか一方のみになるようにする
      target_include: JSON.stringify(targetMode === 'include' ? includePaths : []),
      target_exclude: JSON.stringify(targetMode === 'exclude' ? excludePaths : []),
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
              <motion.div key="target" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} className="space-y-4">
                {/* 修正: include / exclude のモード選択 (single select) */}
                <div className="flex flex-wrap items-center gap-3 rounded-[28px] border border-pastel-blue/30 bg-white/60 px-4 py-3 dark:border-dream-border dark:bg-dream-surface/70">
                  <span className="text-xs font-black text-gray-500 dark:text-gray-300">{t('backup.target_mode_label')}:</span>
                  <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-200">
                    <input
                      type="radio"
                      name="target-mode"
                      value="include"
                      checked={targetMode === 'include'}
                      onChange={() => handleTargetModeChange('include')}
                      className="h-4 w-4 accent-pink-500"
                    />
                    {t('backup.target_mode_include')}
                  </label>
                  <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-200">
                    <input
                      type="radio"
                      name="target-mode"
                      value="exclude"
                      checked={targetMode === 'exclude'}
                      onChange={() => handleTargetModeChange('exclude')}
                      className="h-4 w-4 accent-pink-500"
                    />
                    {t('backup.target_mode_exclude')}
                  </label>
                  <span className="ml-auto text-[11px] text-gray-400">{t('backup.target_mode_hint')}</span>
                </div>
                <div className="grid gap-4 xl:grid-cols-2">
                  <BackupPathTree
                    serverId={serverId}
                    mode="include"
                    selected={includePaths}
                    onChange={setIncludePaths}
                    disabled={targetMode !== 'include'}
                  />
                  <BackupPathTree
                    serverId={serverId}
                    mode="exclude"
                    selected={excludePaths}
                    onChange={setExcludePaths}
                    disabled={targetMode !== 'exclude'}
                  />
                </div>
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
