'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server binary download URL preview component verifying download URLs and target filenames.
 * JA: 解決されたサーバーバイナリのダウンロード URL および保存ファイル名を表示・確認するプレビューコンポーネント。
 */

import { useEffect, useRef, useState } from 'react'
import axios from 'axios'
import { AlertCircle, Link2 } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import type { DownloadPreview, ServerType } from '@/types'

export interface DownloadPreviewStatus {
  state: 'idle' | 'loading' | 'resolved' | 'error'
  preview: DownloadPreview | null
  error: string
}

export interface DownloadUrlPreviewProps {
  serverType: ServerType | string
  /**
   * EN: Target Minecraft version (or proxy version/build).
   * JA: 対象 Minecraft バージョン（プロキシの場合はプロキシバージョンまたはビルド番号）。
   */
  version?: string
  /**
   * EN: Build number or identifier for Paper, Purpur, Folia, Velocity, or BungeeCord.
   * JA: Paper、Purpur、Folia、Velocity、BungeeCord 等のビルド番号または識別子。
   */
  build?: string | number
  /**
   * EN: Specific Forge version identifier.
   * JA: Forge 選択時の Forge バージョン識別子。
   */
  forgeVersion?: string
  /**
   * EN: Specific NeoForge version identifier.
   * JA: NeoForge 選択時の NeoForge バージョン識別子。
   */
  neoforgeVersion?: string
  /**
   * EN: Fabric loader version identifier.
   * JA: Fabric 選択時の Fabric Loader バージョン識別子。
   */
  fabricLoaderVersion?: string
  /**
   * EN: Fabric installer version identifier.
   * JA: Fabric 選択時の Fabric Installer バージョン識別子。
   */
  fabricInstallerVersion?: string
  /**
   * EN: Manual download URL for Bedrock server archives.
   * JA: 統合版（Bedrock）手動入力モード時のアーカイブダウンロード URL。
   */
  bedrockManualUrl?: string
  /**
   * EN: Bedrock release channel ('stable' or 'preview').
   * JA: 統合版（Bedrock）のリリースチャンネル（stable / preview）。
   */
  bedrockChannel?: 'stable' | 'preview'
  /**
   * EN: Whether parent component is currently fetching version candidates.
   * JA: 親コンポーネント側でバージョン一覧を取得中であるかを示す待機フラグ。
   */
  parentLoading?: boolean
  /**
   * EN: Optional callback notifying parent forms about preview resolution state.
   * JA: プレビュー解決状態を親フォームへ通知するための任意コールバック。
   */
  onStatusChange?: (status: DownloadPreviewStatus) => void
}

const BEDROCK_FOUR_SEG_RE = /^\d+\.\d+\.\d+\.\d+$/

/**
 * EN: Evaluates whether prerequisite parameters are present to query download URL preview.
 * JA: ダウンロード URL プレビュー API を呼び出すための必須入力条件を満たしているかを判定する。
 */
function canRequestPreview(props: DownloadUrlPreviewProps): boolean {
  const st = (props.serverType || '').trim().toLowerCase()
  if (!st) return false
  if (st === 'bedrock') return true
  if (st === 'bungeecord') return true
  if (st === 'neoforge') return Boolean(props.neoforgeVersion)
  if (st === 'forge') return Boolean(props.version && props.forgeVersion)
  if (st === 'fabric') {
    return Boolean(props.version && props.fabricLoaderVersion && props.fabricInstallerVersion)
  }
  if (st === 'paper' || st === 'purpur' || st === 'folia' || st === 'velocity') {
    return Boolean(props.version)
  }
  return Boolean(props.version)
}

export default function DownloadUrlPreview(props: DownloadUrlPreviewProps) {
  const {
    serverType,
    version,
    build,
    forgeVersion,
    neoforgeVersion,
    fabricLoaderVersion,
    fabricInstallerVersion,
    bedrockManualUrl,
    bedrockChannel = 'stable',
    parentLoading = false,
    onStatusChange,
  } = props

  const { t } = useI18n()
  const [preview, setPreview] = useState<DownloadPreview | null>(null)
  const [loading, setLoading] = useState(false)
  const [errorMsg, setErrorMsg] = useState('')
  const onStatusChangeRef = useRef(onStatusChange)
  const tRef = useRef(t)

  useEffect(() => {
    onStatusChangeRef.current = onStatusChange
  }, [onStatusChange])

  useEffect(() => {
    tRef.current = t
  }, [t])

  const ready = !parentLoading && canRequestPreview(props)

  useEffect(() => {
    if (!ready) {
      setPreview(null)
      setErrorMsg('')
      setLoading(false)
      onStatusChangeRef.current?.({
        state: parentLoading ? 'loading' : 'idle',
        preview: null,
        error: '',
      })
      return
    }

    const controller = new AbortController()
    setLoading(true)
    setErrorMsg('')
    onStatusChangeRef.current?.({ state: 'loading', preview: null, error: '' })

    const timer = setTimeout(async () => {
      try {
        const st = (serverType || '').trim().toLowerCase()
        const params: Record<string, string | number | undefined> = {
          server_type: st,
        }
        if (st === 'bedrock') {
          if (bedrockManualUrl?.trim()) {
            params.bedrock_manual_url = bedrockManualUrl.trim()
          } else {
            params.bedrock_channel = bedrockChannel
            if (version && BEDROCK_FOUR_SEG_RE.test(version.trim())) {
              params.version = version.trim()
            }
          }
        } else if (version) {
          params.version = version
          params.mc_version = version
        }
        if (st !== 'bedrock' && build !== undefined && String(build).trim() !== '') {
          params.build = String(build).trim()
        }
        if (st === 'forge' && forgeVersion) {
          params.forge_version = forgeVersion
        }
        if (st === 'neoforge' && neoforgeVersion) {
          params.neoforge_version = neoforgeVersion
        }
        if (st === 'fabric') {
          if (fabricLoaderVersion) params.fabric_loader_version = fabricLoaderVersion
          if (fabricInstallerVersion) params.fabric_installer_version = fabricInstallerVersion
        }

        const res = await serverApi.getDownloadPreview(params, controller.signal)
        if (!controller.signal.aborted) {
          const data = res.data as DownloadPreview
          setPreview(data)
          setErrorMsg('')
          onStatusChangeRef.current?.({ state: 'resolved', preview: data, error: '' })
        }
      } catch (err) {
        if (controller.signal.aborted || axios.isCancel(err)) return
        const msg = extractErrorMessage(err, tRef.current('servers.download_preview_error'), tRef.current)
        setPreview(null)
        setErrorMsg(msg)
        onStatusChangeRef.current?.({ state: 'error', preview: null, error: msg })
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      }
    }, 220)

    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [
    ready,
    parentLoading,
    serverType,
    version,
    build,
    forgeVersion,
    neoforgeVersion,
    fabricLoaderVersion,
    fabricInstallerVersion,
    bedrockManualUrl,
    bedrockChannel,
  ])

  if (!ready && !parentLoading) {
    return null
  }

  const showLoading = loading || parentLoading || (!errorMsg && !preview?.download_url)

  return (
    <div className="px-3.5 py-2.5 rounded-2xl bg-gradient-to-br from-gray-50 to-pastel-blue/10 dark:from-dream-bg dark:to-dream-surface border border-pastel-blue/30 dark:border-dream-border shadow-sm space-y-1">
      <div className="flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 text-[11px] font-bold text-gray-500 dark:text-gray-300">
          <Link2 size={12} className="text-pastel-blue shrink-0" />
          {t('servers.download_preview_label')}
        </span>
        {preview?.filename && !showLoading && !errorMsg && (
          <span className="text-[11px] font-mono text-gray-400 dark:text-gray-400 truncate max-w-[55%]">
            {t('servers.download_preview_filename', { filename: preview.filename })}
          </span>
        )}
      </div>

      {showLoading ? (
        <div className="flex items-center gap-2 py-0.5 text-xs text-gray-400 dark:text-gray-400">
          <span className="inline-flex items-center gap-1">
            <span className="loading-dot" />
            <span className="loading-dot" />
            <span className="loading-dot" />
          </span>
          <span>{t('servers.download_preview_loading')}</span>
        </div>
      ) : errorMsg ? (
        <div className="flex items-start gap-1.5 text-xs text-red-500 dark:text-red-400 font-semibold">
          <AlertCircle size={14} className="shrink-0 mt-0.5" />
          <span className="break-words">{errorMsg}</span>
        </div>
      ) : (
        <div className="text-[11px] font-mono text-gray-600 dark:text-gray-300 break-all select-all leading-relaxed">
          {preview?.download_url}
        </div>
      )}
    </div>
  )
}
