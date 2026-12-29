// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: State for picking where a backup is restored from and for reading what the archive contains.
 * JA: どの保存先から元に戻すかの選択と、バックアップの中身の読み込みを管理するフック。
 */
import { useCallback, useEffect, useMemo, useState } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import { backupApi } from '@/lib/api'
import { logger } from '@/lib/logger'
import { useFetchedBackup } from '@/hooks/useFetchedBackup'
import { previewErrorKey, sourceBody, sourcesOf } from '@/lib/restoreSource'
import { buildTree, type ArchiveItem } from '@/lib/restoreTree'
import { extractErrorMessage } from '@/lib/utils'
import type { Backup, RestorePlan, RestoreSource } from '@/types'

const sameSource = (a: RestoreSource, b: RestoreSource) => a.kind === b.kind && a.destination_id === b.destination_id

export function useRestoreArchive(serverId: string, backup: Backup) {
  const { t } = useI18n()
  const [sources, setSources] = useState<RestoreSource[]>(() => sourcesOf(backup))
  const [checking, setChecking] = useState(false)
  const [source, setSource] = useState<RestoreSource | null>(null)
  const [password, setPassword] = useState<string>()
  const [items, setItems] = useState<ArchiveItem[]>([])
  const [totals, setTotals] = useState({ files: 0, dirs: 0 })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<{ key: string; message: string } | null>(null)
  const [needsFetch, setNeedsFetch] = useState(false)
  const [fetchedRevision, setFetchedRevision] = useState(0)
  const [plan, setPlan] = useState<RestorePlan | null>(null)
  const { progress, fetchBackup } = useFetchedBackup(serverId)

  const checkSources = useCallback(async (all: boolean) => {
    const targets = sources
      .map((item, index) => ({ item, index }))
      .filter(({ item }) => all || (item.available == null && !item.unavailable_reason))
    if (targets.length === 0) return
    setChecking(true)
    const results = await Promise.all(targets.map(async ({ item, index }) => {
      try {
        const { data } = await backupApi.checkSource(serverId, sourceBody(backup, item))
        return { index, data }
      } catch {
        return { index, data: { available: null, unavailable_reason: 'network_error' as const, size_bytes: null } }
      }
    }))
    setSources((current) => current.map((item, index) => {
      const found = results.find((result) => result.index === index)
      if (!found) return item
      return {
        ...item,
        available: found.data.available ?? null,
        unavailable_reason: found.data.unavailable_reason ?? null,
        size_bytes: typeof found.data.size_bytes === 'number' ? found.data.size_bytes : item.size_bytes,
      }
    }))
    setChecking(false)
  }, [backup, serverId, sources])

  // EN: Checked once on opening; afterwards only when the user asks again. JA: 開いたときに 1 度だけ確認し、以降は利用者の操作で確認し直す。
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { void checkSources(false) }, [])

  useEffect(() => {
    if (source || sources.length !== 1) return
    const [only] = sources
    if (only.available === true || (only.kind === 'local' && only.available !== false)) setSource(only)
  }, [source, sources])

  useEffect(() => {
    if (!source) return
    let active = true
    setLoading(true)
    setError(null)
    backupApi.preview(serverId, { ...sourceBody(backup, source), password: password || undefined })
      .then(({ data }) => {
        if (!active) return
        setNeedsFetch(Boolean(data.needs_fetch))
        const list: ArchiveItem[] = data.items || []
        setItems(list)
        setTotals({
          files: data.total_files ?? list.filter((item) => !item.is_dir).length,
          dirs: data.total_dirs ?? list.filter((item) => item.is_dir).length,
        })
      })
      .catch((err) => {
        if (!active) return
        const key = previewErrorKey(err)
        setItems([])
        const localized = String(err?.response?.data?.detail ?? '').startsWith('i18n:')
        setError({ key, message: localized ? extractErrorMessage(err, t('backup.preview_source_error'), t) : t(key) })
        const verdict = key === 'backup.preview_source_missing'
          ? { available: false, unavailable_reason: 'missing' as const }
          : key === 'backup.preview_source_unauthorized'
            ? { available: null, unavailable_reason: 'unauthorized' as const }
            : null
        if (verdict) setSources((current) => current.map((item) => (sameSource(item, source) ? { ...item, ...verdict } : item)))
      })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [backup, fetchedRevision, password, serverId, source, t])

  useEffect(() => {
    if (!source) return
    let active = true
    backupApi.restorePlan(serverId, sourceBody(backup, source))
      .then(({ data }) => { if (active) setPlan(data) })
      .catch((err) => logger.warn('[backup] restore plan unavailable', err))
    return () => { active = false }
  }, [backup, fetchedRevision, serverId, source])

  const fetchContents = async () => {
    if (!source) return
    try {
      if (await fetchBackup(backup, source)) setFetchedRevision((current) => current + 1)
    } catch (err) {
      setError({ key: 'backup.preview_source_error', message: extractErrorMessage(err, t('backup.preview_source_error'), t) })
    }
  }

  const chooseSource = useCallback((next: RestoreSource | null) => {
    setPassword(undefined)
    setError(null)
    setItems([])
    setNeedsFetch(false)
    setPlan(null)
    setSource(next)
  }, [])

  const tree = useMemo(() => buildTree(items), [items])
  return { sources, checking, recheck: () => void checkSources(true), source, chooseSource, password, unlock: setPassword, tree, totals, loading, error, needsFetch, fetchContents, fetchPercent: progress?.percent ?? null, plan }
}
