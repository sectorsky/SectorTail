'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server core and version upgrade modal with downgrade detection, Java compatibility checks, and Folia warnings.
 * JA: ダウングレード検知、推奨 Java 互換性チェック、およびコア切替・Folia 警告を備えたバージョンアップグレードモーダル。
 */

import React, { useCallback, useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { AlertTriangle, ArrowUpCircle, X } from 'lucide-react'
import toast from 'react-hot-toast'

import CreateServerBuildFields from '@/components/server/CreateServerBuildFields'
import CreateServerVersionFields from '@/components/server/CreateServerVersionFields'
import type { DownloadPreviewStatus } from '@/components/server/DownloadUrlPreview'
import ServerUpgradeNotices from '@/components/server/ServerUpgradeNotices'
import { compareMcVersions } from '@/components/server/createServerPresets'
import { useCreateServerVersions } from '@/components/server/useCreateServerVersions'
import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import { getRecommendedJava } from '@/lib/serverTypes'
import { extractErrorMessage } from '@/lib/utils'
import type { JavaRuntime, ServerType } from '@/types'

interface Props {
  isOpen: boolean
  onClose: () => void
  serverId: string | number
  currentVersion: string
  currentServerType: string
  currentJavaVersion?: string | null
  installedJavas?: JavaRuntime[]
  serverStatus?: string
  onUpgraded?: () => void
}

const INPUT_CLS =
  'w-full px-3 py-2 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white text-sm font-semibold'

/**
 * EN: Render version upgrade/migration modal with safety validations and automatic jar backup notice.
 * JA: 安全検証および自動バックアップ案内を備えたサーバーソフトウェア・バージョン更新モーダルを描画する。
 */
export default function ServerVersionUpgradeModal({
  isOpen,
  onClose,
  serverId,
  currentVersion,
  currentServerType,
  currentJavaVersion = null,
  installedJavas = [],
  serverStatus,
  onUpgraded,
}: Props) {
  const { t } = useI18n()
  const [targetCore, setTargetCore] = useState<string>(currentServerType || 'vanilla')
  const [targetVersion, setTargetVersion] = useState<string>('')
  const [acknowledgedRisk, setAcknowledgedRisk] = useState(false)
  const [loading, setLoading] = useState(false)
  const [previewStatus, setPreviewStatus] = useState<DownloadPreviewStatus>({ state: 'idle', preview: null, error: '' })

  const effectiveServerType = (targetCore || currentServerType || 'vanilla') as ServerType
  const setMcVersion = useCallback((nextVer: string) => setTargetVersion(nextVer), [])
  const verState = useCreateServerVersions(effectiveServerType, targetVersion, setMcVersion)
  const isBedrock = effectiveServerType === 'bedrock'
  const isRunning = (serverStatus || '').toLowerCase() === 'running'
  const hasManualBedrockUrl = isBedrock && Boolean(verState.bedrockManualUrl.trim())
  const rawBedrockTarget = isBedrock
    ? (previewStatus.preview?.version || verState.bedrockLatestVersion || '').trim()
    : ''
  const comparableBedrockTarget = /^\d+\.\d+\.\d+\.\d+$/.test(rawBedrockTarget) ? rawBedrockTarget : ''
  const effectiveTargetVersion = isBedrock
    ? comparableBedrockTarget
    : (effectiveServerType === 'neoforge' ? verState.neoforgeMcVersion || targetVersion : targetVersion).trim()

  const prevSyncRef = useRef({ isOpen, currentServerType })
  useEffect(() => {
    const prev = prevSyncRef.current
    prevSyncRef.current = { isOpen, currentServerType }
    if (!isOpen) return
    if (!prev.isOpen || prev.currentServerType !== currentServerType) {
      setTargetCore(currentServerType || 'vanilla')
      setTargetVersion('')
      setAcknowledgedRisk(false)
      setPreviewStatus({ state: 'idle', preview: null, error: '' })
    }
  }, [isOpen, currentServerType])

  const cmp = effectiveTargetVersion && currentVersion ? compareMcVersions(effectiveTargetVersion, currentVersion) : null
  const isDowngrade = cmp !== null && cmp < 0
  const isCoreSwitch = Boolean(targetCore && currentServerType && targetCore !== currentServerType)
  const isAlreadyUpToDate = !isCoreSwitch && !hasManualBedrockUrl && cmp === 0 && Boolean(effectiveTargetVersion)
  const isSwitchingToFolia = isCoreSwitch && effectiveServerType === 'folia'
  const needsRiskAck = isDowngrade || isSwitchingToFolia
  const previewBlocked = previewStatus.state !== 'resolved' || !previewStatus.preview?.download_url

  useEffect(() => { setAcknowledgedRisk(false) }, [targetCore, effectiveTargetVersion])

  const recJava = isBedrock ? null : getRecommendedJava(effectiveTargetVersion, effectiveServerType)
  const pinnedMajorMatch = /^(\d+)/.exec((currentJavaVersion || '').trim())
  const pinnedMajor = pinnedMajorMatch ? Number(pinnedMajorMatch[1]) : null
  const javaPinIncompatible = recJava !== null && pinnedMajor !== null && pinnedMajor < recJava
  const javaMissingRecommended = recJava !== null && installedJavas.length > 0 && !installedJavas.some((j) => Number(j.major) >= recJava)

  const coreOptions = (() => {
    const stype = (currentServerType || '').toLowerCase()
    if (stype === 'vanilla') return ['vanilla', 'paper', 'purpur', 'folia']
    if (['paper', 'purpur', 'folia'].includes(stype)) return ['paper', 'purpur', 'folia']
    return [stype]
  })()

  const handleCoreChange = (nextCore: string) => {
    setTargetCore(nextCore)
    const defaultVer = verState.getDefaultVersionForType(nextCore as ServerType)
    if (defaultVer) setTargetVersion(defaultVer)
  }

  const handleUpgrade = async (e: React.FormEvent) => {
    e.preventDefault()
    if (previewBlocked || (!effectiveTargetVersion && !isBedrock) || (needsRiskAck && !acknowledgedRisk)) return
    setLoading(true)
    try {
      const payload: Record<string, string | undefined> = {
        target_version: isBedrock ? '' : effectiveTargetVersion,
      }
      if (isCoreSwitch) payload.target_type = targetCore
      if (isBedrock) {
        if (verState.bedrockManualUrl.trim()) payload.bedrock_manual_url = verState.bedrockManualUrl.trim()
        else payload.bedrock_channel = verState.bedrockChannel
      }
      const activeBuild =
        effectiveServerType === 'paper' ? verState.paper.selectedBuild
        : effectiveServerType === 'purpur' ? verState.purpur.selectedBuild
        : effectiveServerType === 'folia' ? verState.folia.selectedBuild
        : effectiveServerType === 'velocity' ? verState.proxy.velocity.selectedBuild
        : effectiveServerType === 'geyser_standalone' ? verState.proxy.geyser.selectedBuild
        : undefined
      if (activeBuild) payload.target_build = activeBuild
      if (effectiveServerType === 'fabric') {
        if (verState.fabricLoaderVer) payload.loader_version = verState.fabricLoaderVer
        if (verState.fabricInstallerVer) payload.installer_version = verState.fabricInstallerVer
      } else if (effectiveServerType === 'forge' && verState.forgeVersion) {
        payload.forge_version = verState.forgeVersion
      } else if (effectiveServerType === 'neoforge' && verState.neoforgeVersion) {
        payload.neoforge_version = verState.neoforgeVersion
      }
      const res = await serverApi.upgradeVersion(serverId, payload as { target_version: string })
      toast.success(t('server_upgrade.success', { backup: res.data?.backup_file || '.bak' }))
      onUpgraded?.()
      onClose()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('server_upgrade.failed'), t))
    } finally {
      setLoading(false)
    }
  }

  return (
    <AnimatePresence>
      {isOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm">
          <motion.div
            initial={{ opacity: 0, scale: 0.9, y: 20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.9, y: 20 }}
            transition={{ type: 'spring', damping: 26, stiffness: 310 }}
            className="card-puffy max-w-lg w-full p-6 space-y-4 relative max-h-[90vh] overflow-y-auto custom-scrollbar"
          >
            <button
              type="button"
              onClick={onClose}
              aria-label={t('common.cancel')}
              className="absolute top-4 right-4 p-1.5 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-bg text-gray-400 hover:text-gray-600 dark:hover:text-white"
            >
              <X size={18} />
            </button>

            <div className="flex items-center gap-3">
              <div className="p-2.5 rounded-2xl bg-pastel-blue/15 text-pastel-blue">
                <ArrowUpCircle size={24} />
              </div>
              <div>
                <h3 className="text-lg font-black text-gray-800 dark:text-white">
                  {t('server_upgrade.modal_title')}
                </h3>
                <p className="text-xs text-gray-500 dark:text-gray-400">{t('server_upgrade.subtitle')}</p>
              </div>
            </div>

            {isRunning && (
              <div className="flex items-center gap-2 p-3 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-600 dark:text-amber-400 text-xs font-semibold">
                <AlertTriangle size={16} />
                <span>{t('server_upgrade.running_warn')}</span>
              </div>
            )}

            <div className="p-3.5 rounded-2xl border border-pastel-blue/20 dark:border-dream-border/50 bg-pastel-blue/5 dark:bg-dream-surface/30 flex items-center justify-around text-xs">
              <div><span className="text-gray-400 block mb-0.5">{t('server_upgrade.current_type')}</span><span className="font-bold text-gray-800 dark:text-white uppercase">{currentServerType}</span></div>
              <div className="w-px h-8 bg-pastel-blue/20" />
              <div><span className="text-gray-400 block mb-0.5">{t('server_upgrade.current_version')}</span><span className="font-bold text-gray-800 dark:text-white font-mono">{currentVersion || '-'}</span></div>
            </div>

            <form onSubmit={handleUpgrade} className="space-y-4">
              {coreOptions.length > 1 && (
                <div>
                  <label className="text-xs font-bold text-gray-600 dark:text-gray-300 block mb-1">
                    {t('server_upgrade.target_core')}
                  </label>
                  <select
                    value={targetCore}
                    onChange={(e) => handleCoreChange(e.target.value)}
                    className={INPUT_CLS}
                    disabled={isRunning || loading}
                  >
                    {coreOptions.map((c) => (
                      <option key={c} value={c}>
                        {c.toUpperCase()} {c === currentServerType ? `(${t('server_upgrade.current_badge')})` : ''}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <CreateServerVersionFields
                serverType={effectiveServerType}
                mcVersion={targetVersion}
                onChangeMcVersion={setTargetVersion}
                verState={verState}
                inputClassName={INPUT_CLS}
              />
              <CreateServerBuildFields
                serverType={effectiveServerType}
                mcVersion={targetVersion}
                verState={verState}
                inputClassName={INPUT_CLS}
                onPreviewStatusChange={setPreviewStatus}
              />

              <ServerUpgradeNotices
                isAlreadyUpToDate={isAlreadyUpToDate}
                effectiveTargetVersion={effectiveTargetVersion}
                isDowngrade={isDowngrade}
                javaPinIncompatible={javaPinIncompatible}
                javaMissingRecommended={javaMissingRecommended}
                recJava={recJava}
                pinnedMajor={pinnedMajor}
                isCoreSwitch={isCoreSwitch}
                currentServerType={currentServerType}
                effectiveServerType={effectiveServerType}
                isSwitchingToFolia={isSwitchingToFolia}
                needsRiskAck={needsRiskAck}
                acknowledgedRisk={acknowledgedRisk}
                onChangeAcknowledgedRisk={setAcknowledgedRisk}
              />

              {previewBlocked && !verState.isAnyVersionLoading && (
                <p className="text-xs font-semibold text-amber-600 dark:text-amber-400">
                  {t('server_upgrade.preview_not_ready')}
                </p>
              )}
              <div className="flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={onClose}
                  disabled={loading}
                  className="px-4 py-2 rounded-xl text-xs font-bold text-gray-600 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-dream-bg transition disabled:opacity-50"
                >
                  {t('server_upgrade.cancel')}
                </button>
                <button
                  type="submit"
                  disabled={isRunning || loading || verState.isAnyVersionLoading || previewBlocked || (needsRiskAck && !acknowledgedRisk) || (!isBedrock && !targetVersion.trim() && !verState.neoforgeMcVersion)}
                  className="btn-puffy px-4 py-2 text-xs font-bold text-gray-700 disabled:opacity-50 flex items-center gap-1.5"
                >
                  <ArrowUpCircle size={14} />
                  {loading
                    ? (isAlreadyUpToDate ? t('server_upgrade.reinstalling') : t('server_upgrade.executing'))
                    : (isAlreadyUpToDate ? t('server_upgrade.reinstall_btn') : t('server_upgrade.btn'))}
                </button>
              </div>
            </form>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  )
}
