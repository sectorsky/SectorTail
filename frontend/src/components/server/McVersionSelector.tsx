'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Minecraft version selector fetching available versions and builds based on selected server type.
 * JA: 選択中のサーバーアプリケーション種別に応じて利用可能なバージョンやビルド一覧を取得・選択するセレクター。
 */

import { useEffect, useMemo, useState } from 'react'
import { RefreshCw } from 'lucide-react'
import { serverApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'

interface McVersionItem {
  id: string
  type: 'release' | 'snapshot' | string
}

interface Props {
  value: string
  onChange: (version: string) => void
  serverType?: string
  allowEmpty?: boolean
  emptyLabel?: string
  selectClassName?: string
  label?: string
  disabled?: boolean
  showSnapshot?: boolean
  setShowSnapshot?: (next: boolean) => void
  onLoadingChange?: (loading: boolean) => void
}

const DEFAULT_SELECT_CLS =
  'w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border bg-white dark:bg-dream-surface text-gray-800 dark:text-white font-semibold focus:outline-none focus:border-pastel-blue text-sm shadow-sm disabled:opacity-50'

const SNAPSHOT_SUPPORTED_TYPES = new Set(['vanilla', 'fabric'])

export default function McVersionSelector({
  value,
  onChange,
  serverType = 'vanilla',
  allowEmpty = false,
  emptyLabel,
  selectClassName = DEFAULT_SELECT_CLS,
  label,
  disabled = false,
  showSnapshot,
  setShowSnapshot,
  onLoadingChange,
}: Props) {
  const { t } = useI18n()
  const normalizedType = (serverType || 'vanilla').trim().toLowerCase()
  const [internalSnapshots, setInternalSnapshots] = useState(false)
  const [versions, setVersions] = useState<McVersionItem[]>([])
  const [loading, setLoading] = useState(false)
  const [failed, setFailed] = useState(false)

  const includeSnapshots = showSnapshot ?? internalSnapshots
  const updateSnapshots = (next: boolean) => {
    setInternalSnapshots(next)
    setShowSnapshot?.(next)
  }

  const canSnapshot = SNAPSHOT_SUPPORTED_TYPES.has(normalizedType)
  const effectiveSnapshots = canSnapshot && includeSnapshots

  useEffect(() => {
    onLoadingChange?.(loading)
  }, [loading, onLoadingChange])

  useEffect(() => {
    if (!canSnapshot && includeSnapshots) {
      updateSnapshots(false)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [canSnapshot, includeSnapshots])

  useEffect(() => {
    if (normalizedType === 'bedrock') {
      setVersions([])
      setLoading(false)
      setFailed(false)
      return
    }

    let cancelled = false
    setLoading(true)
    setFailed(false)

    const loadVersions = async () => {
      try {
        let items: McVersionItem[] = []
        if (normalizedType === 'paper') {
          const res = await serverApi.getPaperVersions()
          items = (res.data?.versions || []).map((id: string) => ({ id, type: 'release' }))
        } else if (normalizedType === 'purpur') {
          const res = await serverApi.getPurpurVersions()
          items = (res.data?.versions || []).map((id: string) => ({ id, type: 'release' }))
        } else if (normalizedType === 'folia') {
          const res = await serverApi.getFoliaVersions()
          items = (res.data?.versions || []).map((id: string) => ({ id, type: 'release' }))
        } else if (normalizedType === 'velocity') {
          const res = await serverApi.getVelocityVersions()
          items = (res.data?.versions || []).map((id: string) => ({ id, type: 'release' }))
        } else if (normalizedType === 'bungeecord') {
          const res = await serverApi.getBungeeCordVersions()
          items = (res.data?.versions || []).map((id: string) => ({ id, type: 'release' }))
        } else if (normalizedType === 'geyser_standalone') {
          const res = await serverApi.getGeyserVersions()
          items = (res.data?.versions || []).map((id: string) => ({ id, type: 'release' }))
        } else if (normalizedType === 'bedrock_connect') {
          const res = await serverApi.getBedrockConnectVersions()
          items = (res.data?.versions || []).map((id: string) => ({ id, type: 'release' }))
        } else if (normalizedType === 'mc_xbox_broadcast') {
          const res = await serverApi.getMcXboxBroadcastVersions()
          items = (res.data?.versions || []).map((id: string) => ({ id, type: 'release' }))
        } else if (normalizedType === 'waterdogpe') {
          const res = await serverApi.getWaterdogpeVersions()
          items = (res.data?.versions || []).map((id: string) => ({ id, type: 'release' }))
        } else if (normalizedType === 'viaproxy') {
          const res = await serverApi.getViaproxyVersions()
          items = (res.data?.versions || []).map((id: string) => ({ id, type: 'release' }))
        } else if (normalizedType === 'youer') {
          const res = await serverApi.getYouerVersions()
          items = (res.data?.versions || []).map((id: string) => ({ id, type: 'release' }))
        } else if (normalizedType === 'neoforge') {
          const res = await serverApi.getNeoForgeVersions()
          items = (res.data?.mc_versions || []).map((id: string) => ({ id, type: 'release' }))
        } else {
          const res = await serverApi.getMcVersions(effectiveSnapshots)
          items = res.data?.versions || []
        }

        if (cancelled) return
        setVersions(items)
        if (!allowEmpty && !value && items.length > 0) {
          onChange(items[0].id)
        }
      } catch {
        if (!cancelled) setFailed(true)
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    void loadVersions()
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [normalizedType, effectiveSnapshots])

  const displayOptions = useMemo(() => {
    if (!value || versions.some((v) => v.id === value)) {
      return versions
    }
    return [{ id: value, type: 'release' }, ...versions]
  }, [versions, value])

  const resolvedLabel =
    label ||
    (normalizedType === 'velocity'
      ? t('servers.velocity_version')
      : normalizedType === 'bungeecord'
        ? t('servers.bungeecord_build')
        : normalizedType === 'geyser_standalone'
          ? t('servers.geyser_version')
          : normalizedType === 'bedrock_connect'
            ? t('servers.bedrock_connect_version')
            : normalizedType === 'mc_xbox_broadcast'
              ? t('servers.mc_xbox_broadcast_version')
              : normalizedType === 'waterdogpe'
                ? t('servers.waterdogpe_version')
                : normalizedType === 'viaproxy'
                  ? t('servers.viaproxy_version')
                  : t('servers.mc_version'))

  if (normalizedType === 'bedrock') {
    return (
      <div>
        <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
          {resolvedLabel}
        </label>
        <input
          type="text"
          value={value}
          disabled={disabled}
          onChange={(e) => onChange(e.target.value)}
          placeholder={emptyLabel || t('servers.bedrock_auto')}
          className={selectClassName}
        />
      </div>
    )
  }

  return (
    <div>
      <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 flex items-center gap-1">
        {resolvedLabel}
        {loading && <RefreshCw size={11} className="animate-spin text-pastel-blue" />}
      </label>
      {failed && displayOptions.length === 0 ? (
        <input
          type="text"
          value={value}
          disabled={disabled}
          onChange={(e) => onChange(e.target.value)}
          placeholder="1.21.4"
          className={selectClassName}
        />
      ) : (
        <select
          value={value}
          disabled={disabled || (loading && displayOptions.length === 0)}
          onChange={(e) => onChange(e.target.value)}
          className={selectClassName}
        >
          {allowEmpty && <option value="">{emptyLabel ?? t('import.optional')}</option>}
          {displayOptions.map((v) => (
            <option key={v.id} value={v.id}>
              {normalizedType === 'bungeecord'
                ? v.id === 'latest'
                  ? t('servers.bungeecord_latest')
                  : `#${v.id}`
                : `${v.id}${v.type === 'snapshot' ? ' [snapshot]' : ''}`}
            </option>
          ))}
        </select>
      )}
      {canSnapshot && (
        <label className="flex items-center gap-1.5 mt-1 cursor-pointer select-none">
          <input
            type="checkbox"
            checked={includeSnapshots}
            disabled={disabled}
            onChange={(e) => updateSnapshots(e.target.checked)}
            className="w-3.5 h-3.5 accent-blue-400"
          />
          <span className="text-[11px] font-semibold text-gray-500 dark:text-gray-400">
            {t('servers.show_snapshot')}
          </span>
        </label>
      )}
    </div>
  )
}
