'use client'

/**
 * EN: Server core and version upgrade modal dialog with automated file backups and safety validations.
 * JA: 既存起動ファイルの自動バックアップと安全検証を備えたサーバーコア・バージョン更新モーダルダイアログ。
 */

import React, { useState, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { ArrowUpCircle, X, AlertTriangle, ShieldCheck } from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import type { ServerType } from '@/types'
import { useCreateServerVersions } from '@/components/server/useCreateServerVersions'
import CreateServerVersionFields from '@/components/server/CreateServerVersionFields'

interface Props {
  isOpen: boolean
  onClose: () => void
  serverId: string | number
  currentVersion: string
  currentServerType: string
  serverStatus?: string
  onUpgraded?: () => void
}

const INPUT_CLS =
  'w-full px-3 py-2 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white text-sm font-semibold'

export default function ServerVersionUpgradeModal({
  isOpen,
  onClose,
  serverId,
  currentVersion,
  currentServerType,
  serverStatus,
  onUpgraded,
}: Props) {
  const { t } = useI18n()
  const [targetCore, setTargetCore] = useState<string>(currentServerType || 'vanilla')
  const [targetVersion, setTargetVersion] = useState<string>('')
  const [loading, setLoading] = useState(false)

  const effectiveServerType = (targetCore || currentServerType || 'vanilla') as ServerType
  const setMcVersion = useCallback((nextVer: string) => setTargetVersion(nextVer), [])
  const verState = useCreateServerVersions(effectiveServerType, targetVersion, setMcVersion)

  const isRunning = (serverStatus || '').toLowerCase() === 'running'

  // EN: Compatible core switcher options depending on current server type family.
  // JA: 現在のサーバータイプ系統に応じた互換コア選択肢。
  const coreOptions = (() => {
    const stype = (currentServerType || '').toLowerCase()
    if (stype === 'vanilla') {
      return ['vanilla', 'paper', 'purpur', 'folia']
    }
    if (['paper', 'purpur', 'folia'].includes(stype)) {
      return ['paper', 'purpur', 'folia']
    }
    if (['forge', 'neoforge'].includes(stype)) {
      return ['forge', 'neoforge']
    }
    if (['fabric'].includes(stype)) {
      return ['fabric']
    }
    if (['velocity', 'bungeecord'].includes(stype)) {
      return ['velocity', 'bungeecord']
    }
    return [stype]
  })()

  const handleCoreChange = (nextCore: string) => {
    setTargetCore(nextCore)
    const nextType = nextCore as ServerType
    const defaultVer = verState.getDefaultVersionForType(nextType)
    if (defaultVer) {
      setTargetVersion(defaultVer)
    }
  }

  const handleUpgrade = async (e: React.FormEvent) => {
    e.preventDefault()
    const finalVersion = (
      effectiveServerType === 'neoforge'
        ? verState.neoforgeMcVersion || targetVersion
        : targetVersion
    ).trim()

    // EN: Bedrock allows empty version for automatic latest release resolution.
    // JA: Bedrock は空文字バージョン指定で最新リリース自動解決を許容。
    if (!finalVersion && effectiveServerType !== 'bedrock') return

    setLoading(true)
    try {
      const payload: {
        target_version: string
        target_type?: string
        target_build?: string
        loader_version?: string
        installer_version?: string
        forge_version?: string
        neoforge_version?: string
      } = {
        target_version: finalVersion,
      }

      if (targetCore && targetCore !== currentServerType) {
        payload.target_type = targetCore
      }

      const activeBuild = (() => {
        if (effectiveServerType === 'paper') return verState.paper.selectedBuild
        if (effectiveServerType === 'purpur') return verState.purpur.selectedBuild
        if (effectiveServerType === 'folia') return verState.folia.selectedBuild
        if (effectiveServerType === 'velocity') return verState.proxy.velocity.selectedBuild
        if (effectiveServerType === 'geyser_standalone') return verState.proxy.geyser.selectedBuild
        return undefined
      })()
      if (activeBuild) {
        payload.target_build = activeBuild
      }

      if (effectiveServerType === 'fabric') {
        if (verState.fabricLoaderVer) payload.loader_version = verState.fabricLoaderVer
        if (verState.fabricInstallerVer) payload.installer_version = verState.fabricInstallerVer
      } else if (effectiveServerType === 'forge') {
        if (verState.forgeVersion) payload.forge_version = verState.forgeVersion
      } else if (effectiveServerType === 'neoforge') {
        if (verState.neoforgeVersion) payload.neoforge_version = verState.neoforgeVersion
      }

      const res = await serverApi.upgradeVersion(serverId, payload)
      const backupPath = res.data?.backup_file || '.bak'
      toast.success(t('server_upgrade.success', { backup: backupPath }))
      if (onUpgraded) onUpgraded()
      onClose()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('server_upgrade.failed')))
    } finally {
      setLoading(false)
    }
  }

  if (!isOpen) return null

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm">
        <motion.div
          initial={{ opacity: 0, scale: 0.95, y: 15 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.95, y: 15 }}
          transition={{ type: 'spring', damping: 26, stiffness: 310 }}
          className="card-puffy max-w-lg w-full p-6 space-y-5 relative bg-white dark:bg-dream-surface border-2 border-pastel-blue/40 shadow-xl max-h-[90vh] overflow-y-auto"
        >
          <button
            type="button"
            onClick={onClose}
            className="absolute top-4 right-4 p-1.5 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface text-gray-400 hover:text-gray-600 dark:hover:text-white"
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
              <p className="text-xs text-gray-500 dark:text-gray-400">
                {t('server_upgrade.subtitle')}
              </p>
            </div>
          </div>

          {isRunning && (
            <div className="flex items-center gap-2 p-3 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-600 dark:text-amber-400 text-xs font-semibold">
              <AlertTriangle size={16} />
              <span>{t('server_upgrade.running_warn')}</span>
            </div>
          )}

          {/* EN: Current server status preview banner. JA: 現行サーバー情報表示バナー。 */}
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
            {/* EN: Target core switcher for cross-compatible core migrations. JA: 互換コア切り替え用のターゲットコア選択肢。 */}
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
                      {c.toUpperCase()} {c === currentServerType ? `(Current)` : ''}
                    </option>
                  ))}
                </select>
              </div>
            )}

            {/* EN: Version, loader, and build pull-down selector fields synchronized with server creation.
                JA: サーバー新規追加と同様にサーバー種別ごとにバージョン・ローダー・ビルド一覧を取得するプルダウン選択群。 */}
            <CreateServerVersionFields
              serverType={effectiveServerType}
              mcVersion={targetVersion}
              onChangeMcVersion={setTargetVersion}
              verState={verState}
              inputClassName={INPUT_CLS}
            />

            {/* EN: Safety backup guarantee notice. JA: 自動退避バックアップ保証の案内表示。 */}
            <div className="flex items-start gap-2 p-3 rounded-xl bg-pastel-blue/10 border border-pastel-blue/20 text-[11px] text-gray-600 dark:text-gray-300 leading-relaxed">
              <ShieldCheck size={16} className="text-pastel-blue shrink-0 mt-0.5" />
              <span>{t('server_upgrade.backup_notice')}</span>
            </div>

            <div className="flex items-center justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={onClose}
                disabled={loading}
                className="px-4 py-2 rounded-xl text-xs font-bold text-gray-600 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-dream-surface transition"
              >
                {t('server_upgrade.cancel')}
              </button>
              <button
                type="submit"
                disabled={
                  isRunning ||
                  loading ||
                  verState.isAnyVersionLoading ||
                  (effectiveServerType !== 'bedrock' && !targetVersion.trim() && !verState.neoforgeMcVersion)
                }
                className="btn-puffy px-4 py-2 text-xs font-bold text-gray-700 dark:text-white disabled:opacity-50 flex items-center gap-1.5"
              >
                <ArrowUpCircle size={14} />
                {loading ? t('server_upgrade.executing') : t('server_upgrade.btn')}
              </button>
            </div>
          </form>
        </motion.div>
      </div>
    </AnimatePresence>
  )
}
