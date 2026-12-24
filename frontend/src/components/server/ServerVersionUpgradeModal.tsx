'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server core and version upgrade modal with downgrade detection, Java compatibility checks, and Folia warnings.
 * JA: ダウングレード検知、推奨 Java 互換性チェック、およびコア切替・Folia 警告を備えたバージョンアップグレードモーダル。
 */

import React, { useCallback, useEffect, useId, useState } from 'react'
import { AlertTriangle, ArrowUpCircle } from 'lucide-react'
import toast from 'react-hot-toast'

import CreateServerBuildFields from '@/components/server/CreateServerBuildFields'
import CreateServerVersionFields from '@/components/server/CreateServerVersionFields'
import type { DownloadPreviewStatus } from '@/components/server/DownloadUrlPreview'
import ServerUpgradeNotices from '@/components/server/ServerUpgradeNotices'
import { compareMcVersions } from '@/components/server/createServerPresets'
import { useCreateServerVersions } from '@/components/server/useCreateServerVersions'
import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import { getRecommendedJava } from '@/lib/serverTypes'
import { extractErrorMessage } from '@/lib/utils'
import type { JavaRuntime, ServerType } from '@/types'

interface Props {
  onClose: () => void
  serverId: string | number
  currentVersion: string
  currentServerType: string
  currentJavaVersion?: string | null
  installedJavas?: JavaRuntime[]
  serverStatus?: string
  onUpgraded?: () => void
}

/**
 * EN: Render version upgrade/migration modal with safety validations and automatic jar backup notice.
 * JA: 安全検証および自動バックアップ案内を備えたサーバーソフトウェア・バージョン更新モーダルを描画する。
 */
export default function ServerVersionUpgradeModal({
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
  const formId = useId()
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

  const blocked = isRunning || loading || verState.isAnyVersionLoading || previewBlocked || (needsRiskAck && !acknowledgedRisk) || (!isBedrock && !targetVersion.trim() && !verState.neoforgeMcVersion)
  const submitLabel = isAlreadyUpToDate
    ? (loading ? 'server_upgrade.reinstalling' : 'server_upgrade.reinstall_btn')
    : (loading ? 'server_upgrade.executing' : 'server_upgrade.btn')

  return (
    <Dialog
      open
      onClose={() => { if (!loading) onClose() }}
      closeOnBackdrop={false}
      title={t('server_upgrade.modal_title')}
      description={`${t('server_upgrade.current_version')}: ${t(`server.type.${currentServerType}`)} ${currentVersion || '-'}`}
      footer={(
        <>
          <button type="button" onClick={onClose} disabled={loading} className="btn-plain min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('common.cancel')}</button>
          <button type="submit" form={formId} disabled={blocked} className="btn-puffy inline-flex min-h-12 flex-1 items-center justify-center gap-2 px-5 text-base disabled:opacity-50">
            <ArrowUpCircle size={18} aria-hidden="true" /> {t(submitLabel)}
          </button>
        </>
      )}
    >
    <form id={formId} onSubmit={handleUpgrade} className="space-y-4">
      {isRunning && (
        <p role="alert" className="flex items-start gap-2.5 rounded-2xl bg-amber-50 px-4 py-3 text-sm font-semibold text-amber-800 dark:bg-amber-500/10 dark:text-amber-200">
          <AlertTriangle size={18} aria-hidden="true" className="mt-0.5 shrink-0" /> {t('server_upgrade.running_warn')}
        </p>
      )}
      {coreOptions.length > 1 && (
        <Field label={t('server_upgrade.target_core')}>
          <select
            value={targetCore}
            onChange={(e) => handleCoreChange(e.target.value)}
            className={INPUT_CLASS}
            disabled={isRunning || loading}
          >
            {coreOptions.map((c) => (
              <option key={c} value={c}>
                {t(`server.type.${c}`)} {c === currentServerType ? t('server_upgrade.current_badge') : ''}
              </option>
            ))}
          </select>
        </Field>
      )}

      <CreateServerVersionFields
        serverType={effectiveServerType}
        mcVersion={targetVersion}
        onChangeMcVersion={setTargetVersion}
        verState={verState}
        inputClassName={INPUT_CLASS}
      />
      <CreateServerBuildFields
        serverType={effectiveServerType}
        mcVersion={targetVersion}
        verState={verState}
        inputClassName={INPUT_CLASS}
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

      {previewBlocked && !verState.isAnyVersionLoading && <p className="text-sm font-semibold text-amber-800 dark:text-amber-200">{t('server_upgrade.preview_not_ready')}</p>}
    </form>
    </Dialog>
  )
}
