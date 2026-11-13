'use client'

/**
 * EN: World management card providing dimension resets, seed extraction, and ZIP world archive replacement.
 * JA: ディメンション別リセット、シード値取得、およびワールドZIP差し替えを提供するワールド管理カード。
 */

import React, { useEffect, useState, useCallback, useRef } from 'react'
import { Globe, Copy, Check, RefreshCw, Upload, HardDrive, AlertCircle } from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import DimensionResetConfirmModal from '@/components/server/DimensionResetConfirmModal'

interface DimensionInfo {
  id: string
  name: string
  path: string
  exists: boolean
  size_mb: number
}

interface WorldInfo {
  level_name: string
  level_seed: string | null
  total_size_mb: number
  server_type: string
  is_proxy: boolean
  dimensions: DimensionInfo[]
}

interface Props {
  serverId: string | number
  serverStatus?: string
  isProxy: boolean
}

export default function ServerWorldManagementCard({ serverId, serverStatus, isProxy }: Props) {
  const { t } = useI18n()
  const [worldInfo, setWorldInfo] = useState<WorldInfo | null>(null)
  const [loading, setLoading] = useState(true)
  const [copiedSeed, setCopiedSeed] = useState(false)
  const [targetDim, setTargetDim] = useState<DimensionInfo | null>(null)
  const [resetting, setResetting] = useState(false)
  const [importing, setImporting] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const isRunning = (serverStatus || '').toLowerCase() === 'running'

  const loadWorldInfo = useCallback(async () => {
    if (isProxy) {
      setLoading(false)
      return
    }
    setLoading(true)
    try {
      const res = await serverApi.getWorldInfo(serverId)
      setWorldInfo(res.data)
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error')))
    } finally {
      setLoading(false)
    }
  }, [serverId, isProxy, t])

  useEffect(() => {
    void loadWorldInfo()
  }, [loadWorldInfo])

  const copySeed = () => {
    if (!worldInfo?.level_seed) return
    navigator.clipboard.writeText(worldInfo.level_seed)
    setCopiedSeed(true)
    setTimeout(() => setCopiedSeed(false), 2000)
  }

  const handleExecuteReset = async () => {
    if (!targetDim) return
    setResetting(true)
    try {
      await serverApi.resetDimension(serverId, targetDim.id)
      toast.success(t('world_manager.reset_success', { dimension: targetDim.name }))
      setTargetDim(null)
      void loadWorldInfo()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('world_manager.reset_failed')))
    } finally {
      setResetting(false)
    }
  }

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setImporting(true)
    try {
      await serverApi.importWorld(serverId, file)
      toast.success(t('world_manager.import_success'))
      void loadWorldInfo()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('world_manager.import_failed')))
    } finally {
      setImporting(false)
      if (fileInputRef.current) fileInputRef.current.value = ''
    }
  }

  if (isProxy) {
    return (
      <div className="card-puffy p-6 space-y-4">
        <h2 className="font-black text-gray-800 dark:text-white text-xl flex items-center gap-2">
          <Globe size={20} className="text-pastel-blue" />
          {t('world_manager.title')}
        </h2>
        <p className="text-xs text-gray-500 dark:text-gray-400">
          {t('world_manager.proxy_notice')}
        </p>
      </div>
    )
  }

  return (
    <div className="card-puffy p-6 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
        <div>
          <h2 className="font-black text-gray-800 dark:text-white text-xl flex items-center gap-2">
            <Globe size={20} className="text-pastel-blue" />
            {t('world_manager.title')}
          </h2>
          <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
            {t('world_manager.subtitle')}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <span className="px-3 py-1 rounded-full text-xs font-bold bg-pastel-blue/15 text-gray-700 dark:bg-dream-bg dark:text-gray-300 border border-pastel-blue/30 dark:border-dream-border">
            {t('server_settings.immediate_action_no_save_badge')}
          </span>
          {isRunning && (
            <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-600 dark:text-amber-400 text-xs font-semibold">
              <AlertCircle size={14} />
              <span>{t('world_manager.reset_confirm_running')}</span>
            </div>
          )}
        </div>
      </div>

      {loading ? (
        <div className="py-8 text-center text-sm text-gray-500 dark:text-gray-400">
          {t('common.loading')}
        </div>
      ) : (
        <>
          {/* EN: World metadata overview / JA: ワールド概要メトリクス */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="p-4 rounded-2xl border border-pastel-blue/20 dark:border-dream-border/50 bg-pastel-blue/5 dark:bg-dream-surface/30">
              <span className="text-xs font-bold text-gray-500 dark:text-gray-400 block mb-1">
                {t('world_manager.level_name')}
              </span>
              <span className="text-sm font-black text-gray-800 dark:text-white">
                {worldInfo?.level_name || 'world'}
              </span>
            </div>

            <div className="p-4 rounded-2xl border border-pastel-blue/20 dark:border-dream-border/50 bg-pastel-blue/5 dark:bg-dream-surface/30">
              <span className="text-xs font-bold text-gray-500 dark:text-gray-400 block mb-1">
                {t('world_manager.total_size')}
              </span>
              <span className="text-sm font-black text-gray-800 dark:text-white flex items-center gap-1.5">
                <HardDrive size={16} className="text-pastel-blue" />
                {worldInfo ? `${worldInfo.total_size_mb} MB` : '0 MB'}
              </span>
            </div>

            <div className="p-4 rounded-2xl border border-pastel-blue/20 dark:border-dream-border/50 bg-pastel-blue/5 dark:bg-dream-surface/30">
              <span className="text-xs font-bold text-gray-500 dark:text-gray-400 block mb-1">
                {t('world_manager.level_seed')}
              </span>
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-mono font-bold text-gray-800 dark:text-white truncate">
                  {worldInfo?.level_seed ? worldInfo.level_seed : t('world_manager.seed_unknown')}
                </span>
                {worldInfo?.level_seed && (
                  <button
                    type="button"
                    onClick={copySeed}
                    className="p-1 rounded-lg text-pastel-blue hover:bg-pastel-blue/10 transition"
                    title="Copy Seed"
                  >
                    {copiedSeed ? <Check size={14} /> : <Copy size={14} />}
                  </button>
                )}
              </div>
            </div>
          </div>

          {/* EN: Dimension reset actions / JA: ディメンション別リセット操作 */}
          <div className="space-y-3">
            <h3 className="text-xs font-black uppercase tracking-wider text-gray-500 dark:text-gray-400">
              {t('world_manager.dimensions')}
            </h3>
            <div className="divide-y divide-pastel-blue/10 dark:divide-dream-border/30 rounded-2xl border border-pastel-blue/20 dark:border-dream-border/50 overflow-hidden bg-white dark:bg-dream-surface/20">
              {(worldInfo?.dimensions || []).map((dim) => {
                const dimLabel = t(`world_manager.${dim.id}`) || dim.name
                return (
                  <div
                    key={dim.id}
                    className="p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-pastel-blue/5 transition"
                  >
                    <div className="space-y-0.5">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-bold text-gray-800 dark:text-white">
                          {dimLabel}
                        </span>
                        <span className="text-[11px] font-mono text-gray-400">
                          ({dim.size_mb} MB)
                        </span>
                      </div>
                      <p className="text-[11px] font-mono text-gray-400 dark:text-gray-500 truncate max-w-sm sm:max-w-md">
                        {dim.path}
                      </p>
                    </div>

                    <button
                      type="button"
                      disabled={isRunning || !dim.exists || resetting}
                      onClick={() => setTargetDim(dim)}
                      className="btn-puffy px-3 py-1.5 text-xs font-bold bg-pastel-pink text-white hover:brightness-105 self-start sm:self-auto disabled:opacity-40 flex items-center gap-1.5"
                    >
                      <RefreshCw size={13} />
                      {t('world_manager.reset_btn')}
                    </button>
                  </div>
                )
              })}
            </div>
          </div>

          {/* EN: World replacement from ZIP / JA: ワールドZIP差し替えインポート */}
          <div className="p-4 rounded-2xl border border-pastel-blue/20 dark:border-dream-border/50 bg-pastel-blue/5 dark:bg-dream-surface/30 space-y-3">
            <div className="flex items-center gap-2 text-pastel-blue">
              <Upload size={18} />
              <h3 className="text-sm font-bold text-gray-800 dark:text-white">
                {t('world_manager.import_title')}
              </h3>
            </div>
            <p className="text-xs text-gray-500 dark:text-gray-400 leading-relaxed">
              {t('world_manager.import_desc')}
            </p>

            <input
              ref={fileInputRef}
              type="file"
              accept=".zip"
              className="hidden"
              onChange={handleFileChange}
              disabled={isRunning || importing}
            />

            <button
              type="button"
              disabled={isRunning || importing}
              onClick={() => fileInputRef.current?.click()}
              className="btn-puffy px-4 py-2 text-xs font-bold text-gray-700 dark:text-white flex items-center gap-1.5 disabled:opacity-50"
            >
              <Upload size={14} />
              {importing ? t('world_manager.importing') : t('world_manager.import_btn')}
            </button>
          </div>
        </>
      )}

      <DimensionResetConfirmModal
        isOpen={Boolean(targetDim)}
        dimensionName={targetDim ? (t(`world_manager.${targetDim.id}`) || targetDim.name) : ''}
        dimensionId={targetDim?.id || ''}
        onClose={() => setTargetDim(null)}
        onConfirm={handleExecuteReset}
        loading={resetting}
      />
    </div>
  )
}
