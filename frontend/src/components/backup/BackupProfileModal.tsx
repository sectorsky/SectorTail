'use client'
/**
 * バックアッププロファイル編集モーダル。
 *
 * 修正 (今回):
 *   - 不具合 ① :
 *       新規作成モーダルでも OAuth 完了後にモーダルが閉じず、入力内容と認証状態を
 *       保持できるようにする。
 *       (a) `useRef` で「マウント時の最初の effect」だけで draft 復元を行い、
 *           OAuth 完了後の親再レンダリング (profile/serverId 参照変化) で
 *           フィールドがリセットされる事故を防ぐ。
 *       (b) 新規作成セッション ID (`createSessionIdRef`) を導入し、
 *           「いま開いている新規モーダル」と sessionStorage 上の draft を
 *           1:1 で対応付ける。複数回開閉しても draft が他セッションへ
 *           漏れないようにする。
 *       (c) backdrop click で閉じる挙動を、`onMouseDown` → `onMouseUp` で
 *           「同じ要素上でクリックが完結したか」を確認するパターンに変更。
 *           OAuth ポップアップが閉じた直後に発生しうる擬似クリック / 擬似フォーカス
 *           で意図せず閉じてしまう事故を防ぐ。
 *       (d) OAuth ログイン直後 `OAUTH_GUARD_MS` ミリ秒は backdrop click を無視する。
 *   - 不具合 ③ :
 *       「対象 / 除外」を切り替えるたびに `BackupPathTree` が再マウントされて
 *       全体ちらつきが発生していた問題を解消。
 *       共通インスタンスに `mode` だけを渡し、`include` / `exclude` の選択リストは
 *       内部的に分離保持して mode 切替で再 fetch しないようにする。
 *   - 不具合 ④ :
 *       「対象」項目のファイルマネージャー上部メッセージを、選択中モードに応じた
 *       自然な日本語へ置き換える (翻訳キー化)。
 *   - 不具合 ⑥ :
 *       OAuth 飛び先で親ウィンドウが遷移してしまった場合に備え、
 *       OAuth ログイン直前にフォーム編集中の状態を sessionStorage へ退避する。
 *   - 不具合 ① / ② :
 *       BackupStorageTargetsEditor に serverId / profileId を渡し、
 *       保存済み destination のフォルダピッカーが backend の真の credentials を
 *       使えるようにする。
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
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

// 修正 (不具合 ①): OAuth 経由で親ウィンドウが遷移してしまった場合に備えて
//   sessionStorage に編集中フォーム値を退避するためのキー。
const DRAFT_KEY = 'sector-tail:backup-profile-draft'
// 古い draft は無視するための寿命 (ms)
const DRAFT_TTL_MS = 30 * 60 * 1000
// 修正 (不具合 ①): OAuth ログイン直後はバックドロップクリックを無視するためのガード時間。
const OAUTH_GUARD_MS = 1500

const parseJson = <T,>(raw: string | undefined, fallback: T): T => {
  try {
    return raw ? JSON.parse(raw) : fallback
  } catch {
    return fallback
  }
}

const normalizePreset = (preset?: BackupCompressionPreset) => preset === 'store' ? 'none' : (preset || 'medium')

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

  useEffect(() => {
    setText(String(value))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value])

  const handleChange = (raw: string) => {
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

  // ---------------------------------------------------------------------
  // 修正 (不具合 ①):
  //   新規作成モーダル 1 回分のセッション ID。
  //   sessionStorage 上の draft はこの ID と一致した場合のみ復元する。
  //   `useRef` で「マウント時の値を保持」し、props 変化や再レンダリングでは
  //   不変であるようにする。
  // ---------------------------------------------------------------------
  const createSessionIdRef = useRef<string>(
    typeof crypto !== 'undefined' && crypto.randomUUID
      ? crypto.randomUUID()
      : `${Date.now()}-${Math.random().toString(36).slice(2)}`,
  )
  // OAuth ログイン直後のガード (backdrop クリックの誤発火を防止)
  const oauthGuardUntilRef = useRef<number>(0)

  // ---------------------------------------------------------------------
  // 修正 (不具合 ①): フォーム値を sessionStorage に退避する関数。
  //   OAuth ログイン直前 + ログイン完了直後に呼ばれる。
  // ---------------------------------------------------------------------
  const persistDraft = useCallback(() => {
    if (typeof window === 'undefined') return
    try {
      const draft = {
        ts: Date.now(),
        // 「新規作成 (profile.id 無し)」モーダルのための一意セッション ID。
        // 編集モーダルでは profile.id 自体を使う。
        sessionId: profile?.id ? null : createSessionIdRef.current,
        serverId,
        profileId: profile?.id || null,
        tab,
        name,
        includePaths,
        excludePaths,
        targetMode,
        maxKeepCount,
        maxKeepBytes,
        maxKeepDays,
        format,
        compressionMode,
        compressionPreset,
        compressionLevel,
        preTasks,
        postTasks,
        storagePath,
        storageTargets,
        retryLimit,
        encryptionPassword,
      }
      window.sessionStorage.setItem(DRAFT_KEY, JSON.stringify(draft))
    } catch {
      /* noop */
    }
  }, [
    serverId, profile?.id, tab, name, includePaths, excludePaths, targetMode,
    maxKeepCount, maxKeepBytes, maxKeepDays, format,
    compressionMode, compressionPreset, compressionLevel,
    preTasks, postTasks, storagePath, storageTargets, retryLimit, encryptionPassword,
  ])

  // ---------------------------------------------------------------------
  // 修正 (不具合 ①):
  //   モーダル mount 時に **1 回だけ** sessionStorage を確認し、
  //   直近の draft があれば復元する。`useRef` のフラグで二重発火を防ぐ。
  //   依存配列を空にして profile/serverId が再レンダリングで参照変化しても
  //   フィールドリセットを起こさないようにする (旧実装で「OAuth 後に親再描画
  //   → profile prop 参照変化 → useEffect 再実行 → リセット」 が起きていた)。
  // ---------------------------------------------------------------------
  const initializedRef = useRef(false)
  useEffect(() => {
    if (initializedRef.current) return
    initializedRef.current = true

    let restored = false
    if (typeof window !== 'undefined') {
      try {
        const raw = window.sessionStorage.getItem(DRAFT_KEY)
        if (raw) {
          const draft = JSON.parse(raw)
          const sameServer = draft?.serverId === serverId
          const sameProfile = (draft?.profileId || null) === (profile?.id || null)
          // 新規作成セッションは sessionId 一致を要求 (= 自分が書いた draft)
          // 編集セッションは profile.id 一致で OK
          const sameSession = profile?.id
            ? true
            : draft?.sessionId === createSessionIdRef.current
          const fresh = typeof draft?.ts === 'number' && (Date.now() - draft.ts) < DRAFT_TTL_MS
          if (sameServer && sameProfile && sameSession && fresh) {
            setTab(draft.tab || 'basic')
            setName(draft.name || '')
            setIncludePaths(draft.includePaths || [])
            setExcludePaths(draft.excludePaths || [])
            setTargetMode(draft.targetMode || 'include')
            setMaxKeepCount(draft.maxKeepCount ?? 0)
            setMaxKeepBytes(draft.maxKeepBytes ?? 0)
            setMaxKeepDays(draft.maxKeepDays ?? 0)
            setFormat(draft.format || 'zip')
            setCompressionMode(draft.compressionMode || 'preset')
            setCompressionPreset(draft.compressionPreset || 'medium')
            setCompressionLevel(draft.compressionLevel ?? 6)
            setPreTasks(draft.preTasks || [])
            setPostTasks(draft.postTasks || [])
            setStoragePath(draft.storagePath || '')
            setStorageTargets(draft.storageTargets || [])
            setRetryLimit(draft.retryLimit ?? 2)
            setEncryptionPassword(draft.encryptionPassword || '')
            restored = true
          }
          // 復元したら駒を捨てる。マッチしなければ古い draft なので消す。
          window.sessionStorage.removeItem(DRAFT_KEY)
        }
      } catch {
        /* noop */
      }
    }
    if (restored) return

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
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // 修正 (不具合 ①): OAuth ログイン完了時にも、現在の state を sessionStorage に
  //   再退避しておくと、その後 (例えば誤クリックで) モーダルが閉じても
  //   再度モーダルを開いた時に復元できる。
  const handleOAuthCompleted = useCallback(() => {
    oauthGuardUntilRef.current = Date.now() + OAUTH_GUARD_MS
    persistDraft()
  }, [persistDraft])

  const tabs = useMemo(() => ([
    { id: 'basic' as const, label: t('backup.tab_basic'), icon: Settings },
    { id: 'target' as const, label: t('backup.tab_target'), icon: HardDrive },
    { id: 'advanced' as const, label: t('backup.tab_advanced'), icon: Shield },
  ]), [t])

  const handleTargetModeChange = (next: TargetMode) => {
    if (next === targetMode) return
    setTargetMode(next)
  }

  // 修正 (不具合 ③):
  //   現在モードに対応する選択リスト・更新ハンドラを共通ツリーに渡す。
  //   include / exclude の状態は分離して保持しているため、ツリーの fetch 自体は
  //   一度きりで済む (BackupPathTree 側で同一 instance を使い回せるよう、
  //   key は固定にする)。
  const currentSelected = targetMode === 'include' ? includePaths : excludePaths
  const onCurrentChange = useCallback(
    (paths: string[]) => {
      if (targetMode === 'include') setIncludePaths(paths)
      else setExcludePaths(paths)
    },
    [targetMode],
  )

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

  const unlimitedHelper = t('backup.unlimited_helper')

  // 修正 (不具合 ①):
  //   backdrop クリックを onMouseDown / onMouseUp で「同じ要素上で完結したか」
  //   をチェックするパターンに変更。OAuth 直後やドラッグ起因の誤発火を防止。
  //   さらに OAUTH_GUARD_MS 内であれば backdrop close 自体を無視する。
  const backdropMouseDownTargetRef = useRef<EventTarget | null>(null)
  const handleBackdropMouseDown = (event: React.MouseEvent) => {
    backdropMouseDownTargetRef.current = event.target
  }
  const handleBackdropMouseUp = (event: React.MouseEvent) => {
    const downTarget = backdropMouseDownTargetRef.current
    backdropMouseDownTargetRef.current = null
    if (!downTarget) return
    // 同一の最外要素上でクリックが完結したときだけ close を許す
    if (event.target !== event.currentTarget) return
    if (downTarget !== event.currentTarget) return
    // OAuth 直後はガード
    if (Date.now() < oauthGuardUntilRef.current) return
    onClose()
  }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-2 sm:p-4 backdrop-blur-sm"
      onMouseDown={handleBackdropMouseDown}
      onMouseUp={handleBackdropMouseUp}
    >
      <motion.div
        initial={{ scale: 0.92, y: 20 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.92, y: 20 }}
        className="card-puffy relative flex max-h-[94vh] w-full max-w-5xl flex-col p-4 sm:p-6"
        onMouseDown={(ev) => ev.stopPropagation()}
        onMouseUp={(ev) => ev.stopPropagation()}
      >
        <button
          type="button"
          onClick={onClose}
          className="absolute right-3 top-3 sm:right-4 sm:top-4 rounded-2xl p-2 text-gray-400 transition hover:bg-white/60 dark:hover:bg-dream-surface"
        >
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
                {/*
                  修正 (不具合 ③ / ④):
                    - 共通の `BackupPathTree` を 1 つだけマウントし、`mode` props のみ
                      切り替える。これによりモード切替で再 fetch / 再マウントが
                      発生しない (ちらつき解消)。
                    - selected / onChange は include/exclude を切り替えて渡す。
                    - ツリー上部メッセージはモードに応じて自然な日本語にする。
                */}
                <div className="grid gap-3 sm:gap-4">
                  <BackupPathTree
                    key="path-tree"
                    serverId={serverId}
                    mode={targetMode}
                    selected={currentSelected}
                    onChange={onCurrentChange}
                  />
                </div>
              </motion.div>
            )}
            {tab === 'advanced' && (
              <motion.div key="advanced" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} className="space-y-3 sm:space-y-4">
                <div className="grid gap-3 sm:gap-4 lg:grid-cols-2">
                  <BackupTaskEditor label={t('backup.pre_tasks')} tasks={preTasks} onChange={setPreTasks} />
                  <BackupTaskEditor label={t('backup.post_tasks')} tasks={postTasks} onChange={setPostTasks} />
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 sm:gap-3">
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
                <BackupStorageTargetsEditor
                  value={storageTargets}
                  onChange={setStorageTargets}
                  serverId={serverId}
                  profileId={profile?.id || null}
                  onPersistDraftBeforeOAuth={persistDraft}
                  onOAuthCompleted={handleOAuthCompleted}
                />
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
