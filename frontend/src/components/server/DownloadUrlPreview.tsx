'use client'
/**
 * DownloadUrlPreview.tsx
 *
 * 全 11 種類のサーバーアプリケーション (`vanilla`, `bedrock`, `forge`, `neoforge`,
 * `fabric`, `paper`, `purpur`, `folia`, `velocity`, `bungeecord`, `youer`) 共通の
 * ダウンロード URL プレビュー表示コンポーネント。
 *
 * フェーズ1で整備した `GET /api/servers/download-preview` をデバウンス + AbortController
 * 付きで呼び出し、解決された最終ダウンロード URL と保存ファイル名を表示する。
 */
import { useEffect, useState } from 'react'
import axios from 'axios'
import { AlertCircle, Link2 } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import type { DownloadPreview, ServerType } from '@/types'

export interface DownloadUrlPreviewProps {
  serverType: ServerType | string
  /** MC バージョン（Velocity の場合は Velocity バージョン、BungeeCord の場合はビルド） */
  version?: string
  /** Paper / Purpur / Folia / Velocity / BungeeCord 等のビルド指定 */
  build?: string | number
  /** Forge バージョン (`forge` 選択時) */
  forgeVersion?: string
  /** NeoForge バージョン (`neoforge` 選択時) */
  neoforgeVersion?: string
  /** Fabric Loader バージョン (`fabric` 選択時) */
  fabricLoaderVersion?: string
  /** Fabric Installer バージョン (`fabric` 選択時) */
  fabricInstallerVersion?: string
  /** Bedrock 手動 URL (`bedrock` で手動入力モード時) */
  bedrockManualUrl?: string
  /** 親側でバージョン一覧取得中の場合は待機させる */
  parentLoading?: boolean
}

/** プレビュー API を呼び出すために必要な最低条件を満たしているか判定する */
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
    parentLoading = false,
  } = props

  const { t } = useI18n()
  const [preview, setPreview] = useState<DownloadPreview | null>(null)
  const [loading, setLoading] = useState(false)
  const [errorMsg, setErrorMsg] = useState('')

  const ready = !parentLoading && canRequestPreview(props)

  useEffect(() => {
    if (!ready) {
      setPreview(null)
      setErrorMsg('')
      setLoading(false)
      return
    }

    const controller = new AbortController()
    setLoading(true)
    setErrorMsg('')

    const timer = setTimeout(async () => {
      try {
        const st = (serverType || '').trim().toLowerCase()
        const params: Record<string, string | number | undefined> = {
          server_type: st,
        }
        if (version) {
          params.version = version
          params.mc_version = version
        }
        if (build !== undefined && String(build).trim() !== '') {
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
        if (st === 'bedrock' && bedrockManualUrl?.trim()) {
          params.bedrock_manual_url = bedrockManualUrl.trim()
        }

        const res = await serverApi.getDownloadPreview(params, controller.signal)
        if (!controller.signal.aborted) {
          setPreview(res.data as DownloadPreview)
          setErrorMsg('')
        }
      } catch (err) {
        if (controller.signal.aborted || axios.isCancel(err)) return
        setPreview(null)
        setErrorMsg(extractErrorMessage(err, t('servers.download_preview_error'), t))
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
    serverType,
    version,
    build,
    forgeVersion,
    neoforgeVersion,
    fabricLoaderVersion,
    fabricInstallerVersion,
    bedrockManualUrl,
    t,
  ])

  if (!ready && !parentLoading) {
    return null
  }

  return (
    <div className="px-3.5 py-2.5 rounded-2xl bg-gradient-to-br from-gray-50 to-pastel-blue/10 dark:from-dream-bg dark:to-dream-surface border border-pastel-blue/30 dark:border-dream-border shadow-sm space-y-1">
      <div className="flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 text-[11px] font-bold text-gray-500 dark:text-gray-300">
          <Link2 size={12} className="text-pastel-blue shrink-0" />
          {t('servers.download_preview_label')}
        </span>
        {preview?.filename && !loading && !errorMsg && (
          <span className="text-[11px] font-mono text-gray-400 dark:text-gray-400 truncate max-w-[55%]">
            {t('servers.download_preview_filename', { filename: preview.filename })}
          </span>
        )}
      </div>

      {loading || parentLoading ? (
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
      ) : preview?.download_url ? (
        <div className="text-[11px] font-mono text-gray-600 dark:text-gray-300 break-all select-all leading-relaxed">
          {preview.download_url}
        </div>
      ) : null}
    </div>
  )
}
