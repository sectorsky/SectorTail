// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing BackupProfileModal form state, OAuth sessionStorage drafts, and submit payload construction.
 * JA: BackupProfileModal のフォーム状態、OAuth 遷移時の sessionStorage ドラフト退避・復元、および保存ペイロード構築フック。
 */

import { useCallback, useEffect, useRef, useState } from 'react'

import { useDirectWriteTypes } from '@/hooks/useDestinationTypes'
import { directPlacesFirst, locationOf, locationProblems, parseTargets, placesFor, placesToSave, type BackupLocation } from '@/lib/backupLocation'
import type { BackupCompressionPreset, BackupProfile, BackupStorageTarget, BackupTaskItem, BackupWriteMode } from '@/types'

export type BackupModalTab = 'basic' | 'target' | 'storage' | 'advanced'
export type BackupTargetMode = 'include' | 'exclude'

const DRAFT_KEY = 'sector-tail:backup-profile-draft'
const DRAFT_TTL_MS = 30 * 60 * 1000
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

const parseJson = <T,>(raw: string | undefined, fallback: T): T => {
  try {
    return raw ? JSON.parse(raw) : fallback
  } catch {
    return fallback
  }
}

const normalizePreset = (preset?: BackupCompressionPreset) =>
  preset === 'store' ? 'none' : preset || 'medium'

export function useBackupProfileForm({
  serverId,
  profile,
  isBedrock,
  onSave,
}: {
  serverId: string
  profile?: BackupProfile | null
  /** EN: Bedrock servers cannot pause world saving. JA: 統合版サーバーは、ワールドの保存を止められない。 */
  isBedrock: boolean
  onSave: (data: any, forgetConnections: string[]) => void
}) {
  const [tab, setTab] = useState<BackupModalTab>('basic')
  const [name, setName] = useState('')
  const [includePaths, setIncludePaths] = useState<string[]>([])
  const [excludePaths, setExcludePaths] = useState<string[]>([])
  const [targetMode, setTargetMode] = useState<BackupTargetMode>('include')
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
  const [location, setLocationState] = useState<BackupLocation>('local')
  const [writeMode, setWriteModeState] = useState<BackupWriteMode>('staged')
  const [directServerMode, setDirectServerMode] = useState<'live' | 'stop'>('live')
  const [freezeLimit, setFreezeLimit] = useState(15)
  const [verifyReadback, setVerifyReadback] = useState(false)
  const [forgetConnections, setForgetConnections] = useState<string[]>([])
  // EN: Counts attempts to save settings that cannot work, so every attempt points at the reason again.
  // JA: 成り立たない設定を保存しようとした回数。押すたびに理由を示し直すために数える。
  const [problemRequests, setProblemRequests] = useState(0)
  const directTypes = useDirectWriteTypes()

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

  const profileId = profile?.id || null

  const persistDraft = useCallback(() => {
    if (typeof window === 'undefined') return
    try {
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
          if (!SECRET_KEYS.has(k)) cleanCreds[k] = v
        }
        return { ...tgt, credentials: cleanCreds, credentials_json: JSON.stringify(cleanCreds) }
      })
      window.sessionStorage.setItem(
        DRAFT_KEY,
        JSON.stringify({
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
          location,
          writeMode,
          directServerMode,
          freezeLimit,
          verifyReadback,
        }),
      )
    } catch {
      /* noop */
    }
  }, [
    serverId, profileId, getCreateSessionId, tab, name, includePaths, excludePaths, targetMode,
    maxKeepCount, maxKeepBytes, maxKeepDays, format, compressionMode, compressionPreset,
    compressionLevel, preTasks, postTasks, storagePath, storageTargets, retryLimit, remoteRetentionEnabled,
    location, writeMode, directServerMode, freezeLimit, verifyReadback,
  ])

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
          const sameSession = profileId ? true : draft?.sessionId === sessionId
          const fresh = typeof draft?.ts === 'number' && Date.now() - draft.ts < DRAFT_TTL_MS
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
            setLocationState(draft.location || 'local')
            setWriteModeState(draft.writeMode || 'staged')
            setDirectServerMode(draft.directServerMode || 'live')
            setFreezeLimit(draft.freezeLimit ?? 15)
            setVerifyReadback(draft.verifyReadback ?? false)
            restored = true
          }
          window.sessionStorage.removeItem(DRAFT_KEY)
        }
      } catch {
        /* noop */
      }
    }
    if (restored || !profile) return

    setName(profile.name)
    const includes = parseJson<string[]>(profile.target_include, [])
    const excludes = parseJson<string[]>(profile.target_exclude, [])
    if (includes.length > 0 && excludes.length > 0) {
      setIncludePaths(includes); setExcludePaths([]); setTargetMode('include')
    } else if (excludes.length > 0) {
      setIncludePaths([]); setExcludePaths(excludes); setTargetMode('exclude')
    } else {
      setIncludePaths(includes); setExcludePaths(excludes); setTargetMode('include')
    }
    setMaxKeepCount(profile.max_keep_count)
    setMaxKeepBytes(Math.floor(profile.max_keep_bytes / 1024 ** 3))
    setMaxKeepDays(profile.max_keep_days)
    setFormat(profile.format)
    setCompressionMode(profile.compression_mode || 'preset')
    setCompressionPreset(normalizePreset(profile.compression_preset))
    setCompressionLevel(profile.compression_level)
    setPreTasks(parseJson(profile.pre_tasks, []))
    setPostTasks(parseJson(profile.post_tasks, []))
    setStoragePath(profile.storage_path || '')
    const targets = parseTargets(profile.storage_targets)
    setStorageTargets(targets)
    setLocationState(locationOf(profile, targets))
    setWriteModeState(profile.write_mode || 'staged')
    setDirectServerMode(profile.direct_server_mode || 'live')
    setFreezeLimit(profile.freeze_limit_minutes ?? 15)
    setVerifyReadback(profile.verify_readback ?? false)
    setRetryLimit(profile.retry_limit ?? 2)
    setEncryptionPassword(profile.encryption_password || '')
    setEncryptionPasswordConfirm(profile.encryption_password || '')
    setRemoteRetentionEnabled(profile.remote_retention_enabled ?? true)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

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

  const setLocation = (next: BackupLocation) => {
    setLocationState(next)
    setStorageTargets((current) => placesFor(next, current))
  }
  const fixOrder = () => setStorageTargets((current) => directPlacesFirst(current, directTypes))
  const setWriteMode = (next: BackupWriteMode) => {
    setWriteModeState(next)
    if (next === 'direct') fixOrder()
  }
  const problems = locationProblems({ location, writeMode, format, targets: storageTargets, directTypes })

  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    // EN: Submits from dialogs opened inside this form bubble up here and must not save the profile.
    // JA: この入力欄の中から開いたダイアログの送信も伝わってくるため、設定の保存として扱わない。
    if (event.target !== event.currentTarget || passwordMismatch) return
    if (problems.length > 0) {
      setProblemRequests((count) => count + 1)
      setTab('storage')
      return
    }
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
      storage_targets: JSON.stringify(placesToSave(location, storageTargets)),
      retry_limit: retryLimit,
      encryption_password: encryptionPassword,
      remote_retention_enabled: remoteRetentionEnabled,
      keep_local: location !== 'external',
      write_mode: location === 'external' ? writeMode : 'staged',
      direct_server_mode: isBedrock ? 'stop' : directServerMode,
      freeze_limit_minutes: freezeLimit,
      verify_readback: verifyReadback,
    }, forgetConnections)
  }

  return {
    tab, setTab, name, setName, targetMode, setTargetMode,
    maxKeepCount, setMaxKeepCount, maxKeepBytes, setMaxKeepBytes, maxKeepDays, setMaxKeepDays,
    format, setFormat, compressionMode, setCompressionMode,
    compressionPreset, setCompressionPreset, compressionLevel, setCompressionLevel,
    preTasks, setPreTasks, postTasks, setPostTasks, storagePath, setStoragePath,
    storageTargets, setStorageTargets, retryLimit, setRetryLimit,
    encryptionPassword, setEncryptionPassword, encryptionPasswordConfirm, setEncryptionPasswordConfirm,
    remoteRetentionEnabled, setRemoteRetentionEnabled,
    location, setLocation, writeMode, setWriteMode, fixOrder, directTypes, isBedrock,
    directServerMode, setDirectServerMode, freezeLimit, setFreezeLimit, verifyReadback, setVerifyReadback,
    forgetConnection: (id: string) => setForgetConnections((current) => [...current, id]),
    problems, problemRequests,
    persistDraft,
    currentSelected, onCurrentChange, isEditingNewPassword, passwordMismatch, submit,
  }
}

export type BackupProfileForm = ReturnType<typeof useBackupProfileForm>
