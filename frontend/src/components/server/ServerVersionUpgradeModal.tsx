'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server core and version upgrade modal with downgrade detection, Java compatibility checks, and Folia warnings.
 * JA: ダウングレード検知、推奨 Java 互換性チェック、およびコア切替・Folia 警告を備えたバージョンアップグレードモーダル。
 */

import React, { useCallback, useEffect, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { AlertTriangle, ArrowUpCircle, Info, ShieldCheck, X } from 'lucide-react'
import toast from 'react-hot-toast'

import CreateServerVersionFields from '@/components/server/CreateServerVersionFields'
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

  const effectiveServerType = (targetCore || currentServerType || 'vanilla') as ServerType
  const setMcVersion = useCallback((nextVer: string) => setTargetVersion(nextVer), [])
  const verState = useCreateServerVersions(effectiveServerType, targetVersion, setMcVersion)

  const isRunning = (serverStatus || '').toLowerCase() === 'running'
  const effectiveTargetVersion = (
    effectiveServerType === 'neoforge' ? verState.neoforgeMcVersion || targetVersion : targetVersion
  ).trim()

  const cmp = effectiveTargetVersion && currentVersion ? compareMcVersions(effectiveTargetVersion, currentVersion) : null
  const isDowngrade = cmp !== null && cmp < 0
  const isCoreSwitch = Boolean(targetCore && currentServerType && targetCore !== currentServerType)
  const isSwitchingToFolia = isCoreSwitch && effectiveServerType === 'folia'
  const needsRiskAck = isDowngrade || isSwitchingToFolia

  useEffect(() => {
    setAcknowledgedRisk(false)
  }, [targetCore, effectiveTargetVersion])

  const recJava = effectiveServerType === 'bedrock' ? null : getRecommendedJava(effectiveTargetVersion, effectiveServerType)
  const pinnedMajorMatch = /^(\d+)/.exec((currentJavaVersion || '').trim())
  const pinnedMajor = pinnedMajorMatch ? Number(pinnedMajorMatch[1]) : null
  const javaPinIncompatible = recJava !== null && pinnedMajor !== null && pinnedMajor < recJava
  const javaMissingRecommended =
    recJava !== null &&
    installedJavas.length > 0 &&
    !installedJavas.some((j) => Number(j.major) >= recJava)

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
    if (!effectiveTargetVersion && effectiveServerType !== 'bedrock') return
    if (needsRiskAck && !acknowledgedRisk) return

    setLoading(true)
    try {
      const payload: Record<string, string | undefined> = { target_version: effectiveTargetVersion }
      if (isCoreSwitch) payload.target_type = targetCore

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
              <div>
                <span className="text-gray-400 block mb-0.5">{t('server_upgrade.current_type')}</span>
                <span className="font-bold text-gray-800 dark:text-white uppercase">{currentServerType}</span>
              </div>
              <div className="w-px h-8 bg-pastel-blue/20" />
              <div>
                <span className="text-gray-400 block mb-0.5">{t('server_upgrade.current_version')}</span>
                <span className="font-bold text-gray-800 dark:text-white font-mono">{currentVersion || '-'}</span>
              </div>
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

              {isDowngrade && (
                <div className="flex items-start gap-2 p-3 rounded-2xl border-2 border-red-300/70 bg-red-50 dark:border-red-700/50 dark:bg-red-900/25 text-xs font-semibold text-red-700 dark:text-red-300">
                  <AlertTriangle size={16} className="shrink-0 mt-0.5" />
                  <span>{t('server_upgrade.downgrade_warning')}</span>
                </div>
              )}

              {(javaPinIncompatible || javaMissingRecommended) && recJava !== null && (
                <div className="flex items-start gap-2 p-3 rounded-2xl border border-amber-300/60 bg-amber-50 dark:border-amber-700/50 dark:bg-amber-900/25 text-xs font-semibold text-amber-700 dark:text-amber-300">
                  <AlertTriangle size={16} className="shrink-0 mt-0.5" />
                  <span>
                    {javaPinIncompatible
                      ? t('server_upgrade.java_pin_incompatible_warning', { pinned: pinnedMajor ?? '', recommended: recJava })
                      : t('server_upgrade.java_missing_warning', { recommended: recJava })}
                  </span>
                </div>
              )}

              {isCoreSwitch && (
                <div className="flex items-start gap-2 p-3 rounded-2xl border border-pastel-blue/40 bg-pastel-blue/10 dark:border-dream-border dark:bg-dream-bg/60 text-xs text-gray-700 dark:text-gray-200">
                  <Info size={16} className="text-pastel-blue shrink-0 mt-0.5" />
                  <span>
                    {t('server_upgrade.core_switch_notice', {
                      from: currentServerType.toUpperCase(),
                      to: effectiveServerType.toUpperCase(),
                    })}
                  </span>
                </div>
              )}

              {isSwitchingToFolia && (
                <div className="flex items-start gap-2 p-3 rounded-2xl border border-amber-300/60 bg-amber-50 dark:border-amber-700/50 dark:bg-amber-900/25 text-xs font-semibold text-amber-700 dark:text-amber-300">
                  <AlertTriangle size={16} className="shrink-0 mt-0.5" />
                  <span>{t('server_upgrade.folia_plugin_warning')}</span>
                </div>
              )}

              {needsRiskAck && (
                <label className="flex items-start gap-2.5 p-3 rounded-2xl border border-red-200/70 dark:border-red-700/40 bg-red-50/60 dark:bg-red-900/15 cursor-pointer text-xs font-bold text-gray-700 dark:text-gray-200">
                  <input
                    type="checkbox"
                    checked={acknowledgedRisk}
                    onChange={(e) => setAcknowledgedRisk(e.target.checked)}
                    className="w-4 h-4 mt-0.5 rounded cursor-pointer shrink-0"
                  />
                  <span>{t('server_upgrade.risk_ack_checkbox')}</span>
                </label>
              )}

              <div className="flex items-start gap-2 p-3 rounded-xl bg-pastel-blue/10 border border-pastel-blue/20 text-[11px] text-gray-600 dark:text-gray-300 leading-relaxed">
                <ShieldCheck size={16} className="text-pastel-blue shrink-0 mt-0.5" />
                <span>{t('server_upgrade.backup_notice')}</span>
              </div>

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
                disabled={isRunning || loading || verState.isAnyVersionLoading || (needsRiskAck && !acknowledgedRisk) || (effectiveServerType !== 'bedrock' && !targetVersion.trim() && !verState.neoforgeMcVersion)}
                className="btn-puffy px-4 py-2 text-xs font-bold text-gray-700 dark:text-white disabled:opacity-50 flex items-center gap-1.5"
              >
                  <ArrowUpCircle size={14} />
                  {loading ? t('server_upgrade.executing') : t('server_upgrade.btn')}
                </button>
              </div>
            </form>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  )
}
