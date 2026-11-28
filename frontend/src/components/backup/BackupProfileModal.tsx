'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modal dialog for creating and editing backup profiles, compression settings, and destinations.
 * JA: バックアッププロファイル、圧縮設定、保存先ターゲットを作成・編集するモーダルダイアログ。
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

// EN: sessionStorage key for persisting in-progress form state across OAuth full-window redirects.
// JA: OAuth 遷移時に編集中フォーム状態を sessionStorage へ一時退避するためのキー。
const DRAFT_KEY = 'sector-tail:backup-profile-draft'
// EN: Draft expiration lifetime (ms).
// JA: 期限切れドラフトを無視するための保持寿命 (ms)。
const DRAFT_TTL_MS = 30 * 60 * 1000
// EN: Guard duration (ms) suppressing inadvertent backdrop closes immediately after OAuth completion.
// JA: OAuth 完了直後のバックドロップ誤クリックを抑制するための保護ガード時間 (ms)。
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
  const [maxKeepCount, setMaxKeepCount] = useState(7)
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
  const [encryptionPasswordConfirm, setEncryptionPasswordConfirm] = useState('')
  const [remoteRetentionEnabled, setRemoteRetentionEnabled] = useState(true)

  // EN: Per-instance session identifier for scoping sessionStorage drafts to a single create-modal session.
  // JA: 新規作成モーダル 1 回分の sessionStorage ドラフトを識別するための一意セッション ID。
  const createSessionIdRef = useRef<string>('')
  const getCreateSessionId = useCallback(() => {
    if (!createSessionIdRef.current) {
      createSessionIdRef.current =
        typeof crypto !== 'undefined' && crypto.randomUUID
          ? crypto.randomUUID()
          : `${Date.now()}-${Math.random().toString(36).slice(2)}`
    }
    return createSessionIdRef.current
  }, [])
  // OAuth ログイン直後のガード (backdrop クリックの誤発火を防止)
  const oauthGuardUntilRef = useRef<number>(0)

  const profileId = profile?.id || null

  // EN: Persist form fields (excluding raw secrets) to sessionStorage before and immediately after OAuth redirection.
  // JA: 生のシークレット情報を除外した上で、OAuth 遷移前後にフォーム入力内容を sessionStorage へ退避する。
  const persistDraft = useCallback(() => {
    if (typeof window === 'undefined') return
    try {
      const SECRET_KEYS = new Set([
        'password',
        'passphrase',
        'secret_access_key',
        'access_token',
        'refresh_token',
        'client_secret',
        'private_key',
        'host_key',
        'app_secret',
        'app_password',
        'token',
      ])
      const sanitizedTargets = (storageTargets || []).map((tgt) => {
        let creds: Record<string, any> = {}
        if (tgt.credentials && typeof tgt.credentials === 'object') {
          creds = { ...tgt.credentials }
        } else if (typeof tgt.credentials_json === 'string' && tgt.credentials_json) {
          try {
            creds = JSON.parse(tgt.credentials_json)
          } catch {
            creds = {}
          }
        }
        const cleanCreds: Record<string, any> = {}
        for (const [k, v] of Object.entries(creds)) {
          if (!SECRET_KEYS.has(k)) {
            cleanCreds[k] = v
          }
        }
        return {
          ...tgt,
          credentials: cleanCreds,
          credentials_json: JSON.stringify(cleanCreds),
        }
      })
      const draft = {
        ts: Date.now(),
        sessionId: profileId ? null : getCreateSessionId(),
        serverId,
        profileId,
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
        storageTargets: sanitizedTargets,
        retryLimit,
        remoteRetentionEnabled,
      }
      window.sessionStorage.setItem(DRAFT_KEY, JSON.stringify(draft))
    } catch {
      /* noop */
    }
  }, [
    serverId, profileId, getCreateSessionId, tab, name, includePaths, excludePaths, targetMode,
    maxKeepCount, maxKeepBytes, maxKeepDays, format,
    compressionMode, compressionPreset, compressionLevel,
    preTasks, postTasks, storagePath, storageTargets, retryLimit, remoteRetentionEnabled,
  ])

  // ---------------------------------------------------------------------
  // EN: Restore draft from sessionStorage on mount (single execution).
  // JA: モーダル mount 時に 1 回だけ sessionStorage からドラフトを復元し、
  //     再レンダリング時のフィールドリセットを防止する。
  // ---------------------------------------------------------------------
  const initializedRef = useRef(false)
  useEffect(() => {
    if (initializedRef.current) return
    initializedRef.current = true
    const sessionId = getCreateSessionId()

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
          const sameSession = profileId
            ? true
            : draft?.sessionId === sessionId
          const fresh = typeof draft?.ts === 'number' && (Date.now() - draft.ts) < DRAFT_TTL_MS
          if (sameServer && sameProfile && sameSession && fresh) {
            setTab(draft.tab || 'basic')
            setName(draft.name || '')
            setIncludePaths(draft.includePaths || [])
            setExcludePaths(draft.excludePaths || [])
            setTargetMode(draft.targetMode || 'include')
            setMaxKeepCount(draft.maxKeepCount ?? 7)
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
            setEncryptionPasswordConfirm(draft.encryptionPassword || '')
            setRemoteRetentionEnabled(draft.remoteRetentionEnabled ?? true)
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
      setMaxKeepCount(7)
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
      setEncryptionPasswordConfirm('')
      setRemoteRetentionEnabled(true)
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
    setEncryptionPasswordConfirm(profile.encryption_password || '')
    setRemoteRetentionEnabled(profile.remote_retention_enabled ?? true)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // EN: Re-persist form state when OAuth completes to protect against unintended modal close.
  // JA: OAuth 認証完了直後にも誤閉鎖時に備えてフォーム状態を sessionStorage へ再退避する。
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

  // EN: Keep include and exclude path arrays isolated so switching modes reuses the single mounted tree without refetching.
  // JA: 除外・対象配列を分離保持し、単一の固定キー付き BackupPathTree インスタンスで再取得なしに切替表示する。
  const currentSelected = targetMode === 'include' ? includePaths : excludePaths
  const onCurrentChange = useCallback(
    (paths: string[]) => {
      if (targetMode === 'include') setIncludePaths(paths)
      else setExcludePaths(paths)
    },
    [targetMode],
  )

  const isEditingNewPassword =
    encryptionPassword.trim() !== '' && encryptionPassword !== (profile?.encryption_password || '')
  const passwordMismatch = isEditingNewPassword && encryptionPassword !== encryptionPasswordConfirm

  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    if (passwordMismatch) return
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
      remote_retention_enabled: remoteRetentionEnabled,
    })
  }

  const unlimitedHelper = t('backup.unlimited_helper')

  // EN: Verify mouseup originated on the backdrop element itself and outside OAUTH_GUARD_MS to avoid accidental dismissal.
  // JA: onMouseDown と onMouseUp が同じ背景要素上で完結し、かつ OAUTH_GUARD_MS 外の場合のみモーダルを閉じる。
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
                    helper={t('backup.retention_count_helper')}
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
                {/* EN: Mount single shared BackupPathTree and toggle only mode prop to eliminate flicker and extra fetches.
                    JA: 単一の共通 BackupPathTree の mode props のみを切り替え、不要な再フェッチとちらつきを防ぐ。 */}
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
                  <div className="space-y-2">
                    <label className="block">
                      <span className="mb-1 block text-xs font-bold text-gray-500">{t('backup.encryption_pass')}</span>
                      <input type="password" value={encryptionPassword} onChange={(event) => setEncryptionPassword(event.target.value)} className={INPUT} placeholder={t('backup.encryption_placeholder')} />
                      {profile?.has_encryption_password && !isEditingNewPassword && (
                        <span className="mt-1 block text-[11px] font-semibold text-gray-500 dark:text-gray-300">
                          {t('backup.encryption_saved_hint')}
                        </span>
                      )}
                    </label>
                    {isEditingNewPassword && (
                      <label className="block">
                        <span className="mb-1 block text-xs font-bold text-gray-500">{t('backup.encryption_pass_confirm')}</span>
                        <input
                          type="password"
                          value={encryptionPasswordConfirm}
                          onChange={(event) => setEncryptionPasswordConfirm(event.target.value)}
                          className={`${INPUT} ${passwordMismatch ? 'border-red-400 dark:border-red-500' : ''}`}
                          placeholder={t('backup.encryption_pass_confirm_placeholder')}
                        />
                        {passwordMismatch && (
                          <span className="mt-1 block text-[11px] font-bold text-red-600 dark:text-red-400">
                            {t('backup.encryption_pass_mismatch')}
                          </span>
                        )}
                      </label>
                    )}
                    {(encryptionPassword.trim() !== '' || profile?.has_encryption_password) && (
                      <p className="rounded-xl border border-red-300/60 bg-red-50 dark:border-red-700/40 dark:bg-red-900/20 px-3 py-2 text-[11px] font-semibold text-red-700 dark:text-red-300 leading-snug">
                        {t('backup.encryption_irreversible_warning')}
                      </p>
                    )}
                  </div>
                </div>
                <label className="flex cursor-pointer items-start gap-2.5 rounded-2xl border border-pastel-blue/30 bg-pastel-blue/5 p-3 text-xs font-bold text-gray-700 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200">
                  <input
                    type="checkbox"
                    checked={remoteRetentionEnabled}
                    onChange={(event) => setRemoteRetentionEnabled(event.target.checked)}
                    className="mt-0.5 rounded"
                  />
                  <span>
                    <span className="block">{t('backup.remote_retention_label')}</span>
                    <span className="mt-0.5 block text-[11px] font-normal text-gray-400 dark:text-gray-400">
                      {t('backup.remote_retention_hint')}
                    </span>
                  </span>
                </label>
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
            <button type="submit" disabled={passwordMismatch} className="btn-puffy flex-1 py-3 text-sm font-bold text-gray-700 disabled:opacity-50 disabled:cursor-not-allowed">
              <Save size={16} className="mr-2 inline" />
              {t('common.save')}
            </button>
          </div>
        </form>
      </motion.div>
    </motion.div>
  )
}
