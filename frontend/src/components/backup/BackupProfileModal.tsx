'use client'
/**
 * バックアッププロファイル編集モーダル。
 *
 * 修正 (今回 / 不具合 ⑥ ⑦ ⑧):
 *  ⑥ モバイルで縦に間延び:
 *     - `保持件数 / 最大容量 / 保持日数` を、モバイルでも横並びの 3 カラム維持に変更。
 *       (デスクトップは元から 3 カラム。モバイルでは `grid-cols-3` 固定にする)
 *     - `フォーマット / 保存先パス` `圧縮モード / プリセット`
 *       なども、関連する短い項目だけ 2 カラム並びを維持。
 *     - `事前タスク / 事後タスク` も `lg:grid-cols-2` で早めに横並びにする。
 *  ⑦ "0 = 無制限" の説明:
 *     - 単独の警告風 paragraph ではなく、各数値項目のラベル部に小さな注釈
 *       (`backup.unlimited_helper`) を表示し、項目との対応を明確にする。
 *  ⑧ 数値入力で 0 が強制復元される:
 *     - フォーカス中の空文字を許容する `<NumberField>` ローカルコンポーネントを導入。
 *     - `onChange` では state を文字列で保持し、`onBlur` で空のとき初期値に戻す。
 *     - `submit` 時は `Number(...)` で正規化してサーバーに送る。
 *
 * 既存修正 (前回):
 *  - 対象/除外モード単一選択
 *  - destination 自動初期化なし
 *  - 圧縮プリセット翻訳キー
 */
import { useEffect, useMemo, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { HardDrive, Save, Settings, Shield, X } from 'lucide-react'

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

/**
 * 修正 (今回 / 不具合 ⑧):
 *   `<input type="number">` を controlled component で扱うとき、
 *   `value={number}` + `onChange = setState(Number(value))` の組合せだと、
 *   ユーザーが数字を全部消した瞬間 `Number('')` = 0 になり、再描画で `value="0"` に戻る。
 *   結果として「0 を消したくても消せない」体験になる。
 *
 *   このコンポーネントは:
 *     - 内部状態を string で持ち、入力中は空文字を許容する。
 *     - blur 時に空文字なら `defaultValue` (基本は 0) に戻して number に正規化する。
 *     - 親には `onChange(numericValue)` で常に **number を通知** する。
 *       (空文字編集中は親には変化を通知しない。blur 時に最終値を渡す。)
 *
 *   こうすることで、入力中は自由に編集でき、最終的に確定値だけが state に乗る。
 */
function NumberField({
  value,
  onCommit,
  defaultValue = 0,
  min,
  max,
  className = INPUT,
  helper,
  label,
  inputMode = 'numeric',
}: {
  value: number
  onCommit: (next: number) => void
  defaultValue?: number
  min?: number
  max?: number
  className?: string
  helper?: string
  label?: string
  inputMode?: 'numeric' | 'decimal'
}) {
  const [text, setText] = useState<string>(String(value))

  // 親側から value が変わったら同期する (プロファイル編集モード切替時など)。
  useEffect(() => {
    setText(String(value))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value])

  const handleChange = (raw: string) => {
    // 空文字 / 数字 (+小数点) のみ許容。マイナスは min 設定で抑止する。
    if (raw === '' || /^-?\d*\.?\d*$/.test(raw)) {
      setText(raw)
      const n = Number(raw)
      if (raw !== '' && !Number.isNaN(n)) {
        onCommit(n)
      }
    }
  }

  const handleBlur = () => {
    if (text === '' || text === '-' || text === '.') {
      // 空 (または不完全な数字) のままフォーカスアウトしたら既定値に戻す
      const fallback = defaultValue
      setText(String(fallback))
      onCommit(fallback)
      return
    }
    const n = Number(text)
    if (Number.isNaN(n)) {
      setText(String(defaultValue))
      onCommit(defaultValue)
      return
    }
    let final = n
    if (typeof min === 'number' && final < min) final = min
    if (typeof max === 'number' && final > max) final = max
    setText(String(final))
    onCommit(final)
  }

  return (
    <label className="block">
      {label && (
        <span className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">{label}</span>
      )}
      <input
        type="text"
        inputMode={inputMode}
        value={text}
        onChange={(event) => handleChange(event.target.value)}
        onBlur={handleBlur}
        className={className}
      />
      {helper && (
        <p className="mt-1 text-[11px] text-gray-400">{helper}</p>
      )}
    </label>
  )
}

export default function BackupProfileModal({ serverId, profile, onSave, onClose }: Props) {
  const { t } = useI18n()
  const [tab, setTab] = useState<Tab>('basic')
  const [name, setName] = useState('')
  const [includePaths, setIncludePaths] = useState<string[]>([])
  const [excludePaths, setExcludePaths] = useState<string[]>([])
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
      setStorageTargets([])
      setRetryLimit(2)
      setEncryptionPassword('')
      return
    }

    setName(profile.name)
    const includes = parseJson<string[]>(profile.target_include, [])
    const excludes = parseJson<string[]>(profile.target_exclude, [])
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
    setStorageTargets(parseJson<BackupStorageTarget[]>(profile.storage_targets, []))
    setRetryLimit(profile.retry_limit ?? 2)
    setEncryptionPassword(profile.encryption_password || '')
  }, [profile])

  const tabs = useMemo(() => ([
    { id: 'basic' as const, label: t('backup.tab_basic'), icon: Settings },
    { id: 'target' as const, label: t('backup.tab_target'), icon: HardDrive },
    { id: 'advanced' as const, label: t('backup.tab_advanced'), icon: Shield },
  ]), [t])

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

  // 修正 (⑦): "0 = 無制限" を各 input の helper text として再利用するための翻訳キー。
  const unlimitedHelper = t('backup.unlimited_helper')

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-2 sm:p-4 backdrop-blur-sm"
      onClick={(event) => event.target === event.currentTarget && onClose()}
    >
      <motion.div
        initial={{ scale: 0.92, y: 20 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.92, y: 20 }}
        className="card-puffy relative flex max-h-[94vh] w-full max-w-5xl flex-col p-4 sm:p-6"
      >
        <button onClick={onClose} className="absolute right-3 top-3 sm:right-4 sm:top-4 rounded-2xl p-2 text-gray-400 transition hover:bg-white/60 dark:hover:bg-dream-surface">
          <X size={18} />
        </button>
        <h2 className="mb-3 sm:mb-4 text-lg sm:text-xl font-black text-gray-800 dark:text-white">{profile ? t('backup.edit_profile') : t('backup.create_profile')}</h2>
        <div className="mb-3 sm:mb-4 flex flex-wrap gap-2">
          {tabs.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => setTab(id)}
              className={`rounded-2xl px-3 sm:px-4 py-2 text-xs sm:text-sm font-black transition ${tab === id ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-gray-800 shadow-btn dark:text-white' : 'bg-white/70 text-gray-500 hover:bg-pastel-blue/20 dark:bg-dream-surface dark:text-gray-300'}`}
            >
              <Icon size={14} className="mr-1 sm:mr-2 inline" />
              {label}
            </button>
          ))}
        </div>
        <form onSubmit={submit} className="flex-1 space-y-3 sm:space-y-4 overflow-y-auto pr-1">
          <AnimatePresence mode="wait">
            {tab === 'basic' && (
              <motion.div key="basic" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} className="space-y-3 sm:space-y-4">
                <label className="block">
                  <span className="mb-1 block text-xs font-bold text-gray-500">{t('backup.profile_name')}</span>
                  <input required value={name} onChange={(event) => setName(event.target.value)} className={INPUT} placeholder={t('backup.profile_name_placeholder')} />
                </label>
                {/* 修正 (⑥): モバイルでも 3 カラム維持し、縦に間延びさせない。
                    修正 (⑦): "0 = 無制限" を helper text として各 input の下に出す。
                    修正 (⑧): NumberField で空文字編集を許容。 */}
                <div className="grid grid-cols-3 gap-2 sm:gap-3">
                  <NumberField
                    label={t('backup.max_count')}
                    value={maxKeepCount}
                    onCommit={setMaxKeepCount}
                    min={0}
                    helper={unlimitedHelper}
                  />
                  <NumberField
                    label={t('backup.max_gb')}
                    value={maxKeepBytes}
                    onCommit={setMaxKeepBytes}
                    min={0}
                    helper={unlimitedHelper}
                  />
                  <NumberField
                    label={t('backup.max_days')}
                    value={maxKeepDays}
                    onCommit={setMaxKeepDays}
                    min={0}
                    helper={unlimitedHelper}
                  />
                </div>
                {/* 修正 (⑦): 単独の "0 = 無制限" 注釈は廃止。各項目の helper に統合済み。 */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 sm:gap-3">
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
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 sm:gap-3">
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
                        {/* 修正 (⑧): カスタム圧縮レベルも NumberField で空文字編集可能 */}
                        <NumberField
                          value={compressionLevel}
                          onCommit={setCompressionLevel}
                          min={0}
                          max={9}
                          defaultValue={6}
                        />
                      </div>
                    </label>
                  )}
                </div>
              </motion.div>
            )}
            {tab === 'target' && (
              <motion.div key="target" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} className="space-y-3 sm:space-y-4">
                <div className="flex flex-wrap items-center gap-2 sm:gap-3 rounded-[28px] border border-pastel-blue/30 bg-white/60 px-3 sm:px-4 py-3 dark:border-dream-border dark:bg-dream-surface/70">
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
                  <span className="w-full text-[11px] text-gray-400 sm:ml-auto sm:w-auto">{t('backup.target_mode_hint')}</span>
                </div>
                <div className="grid gap-3 sm:gap-4 xl:grid-cols-2">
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
              <motion.div key="advanced" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} className="space-y-3 sm:space-y-4">
                {/* 修正 (⑥): 事前/事後タスクは lg 以上で 2 カラム並びにし、モバイルは縦並び */}
                <div className="grid gap-3 sm:gap-4 lg:grid-cols-2">
                  <BackupTaskEditor label={t('backup.pre_tasks')} tasks={preTasks} onChange={setPreTasks} />
                  <BackupTaskEditor label={t('backup.post_tasks')} tasks={postTasks} onChange={setPostTasks} />
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 sm:gap-3">
                  {/* 修正 (⑧): 再試行回数も NumberField で空文字編集可能。 */}
                  <NumberField
                    label={t('backup.retry_limit')}
                    value={retryLimit}
                    onCommit={setRetryLimit}
                    min={0}
                    max={10}
                    defaultValue={2}
                  />
                  <label className="block">
                    <span className="mb-1 block text-xs font-bold text-gray-500">{t('backup.encryption_pass')}</span>
                    <input type="password" value={encryptionPassword} onChange={(event) => setEncryptionPassword(event.target.value)} className={INPUT} placeholder={t('backup.encryption_placeholder')} />
                  </label>
                </div>
                <BackupStorageTargetsEditor value={storageTargets} onChange={setStorageTargets} />
              </motion.div>
            )}
          </AnimatePresence>
          <div className="flex gap-2 sm:gap-3 pt-2">
            <button type="button" onClick={onClose} className="flex-1 rounded-2xl border-2 border-gray-200 py-3 text-sm font-bold text-gray-500 transition hover:bg-gray-50">
              {t('common.cancel')}
            </button>
            <button type="submit" className="btn-puffy flex-1 py-3 text-sm font-bold text-gray-700">
              <Save size={16} className="mr-2 inline" />
              {t('common.save')}
            </button>
          </div>
        </form>
      </motion.div>
    </motion.div>
  )
}
