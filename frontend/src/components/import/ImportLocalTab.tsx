'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Isolated local-directory registration tab supporting orphan servers and admin-only host path imports.
 * JA: 孤立サーバー登録および管理者限定の任意ホストディレクトリ登録に対応したローカル取込タブコンポーネント。
 */
import { useState } from 'react'
import { motion } from 'framer-motion'
import { FolderSearch, HardDriveDownload, Shield } from 'lucide-react'
import toast from 'react-hot-toast'

import { serverApi } from '@/lib/api'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { refreshNotificationsNow } from '@/lib/notificationStore'
import { SUPPORTED_JAVA_LTS_VERSIONS, getRecommendedJava, isProxyServerType } from '@/lib/serverTypes'
import { extractErrorMessage } from '@/lib/utils'
import LoadingSpinner from '@/components/LoadingSpinner'
import ServerCategoryAppSelector from '@/components/server/ServerCategoryAppSelector'
import McVersionSelector from '@/components/server/McVersionSelector'
import LocalServerDirectoryPicker from './LocalServerDirectoryPicker'

const INPUT_CLS =
  'w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue text-sm'

interface Props {
  onClose: () => void
  onImported: () => void
}

export default function ImportLocalTab({ onClose, onImported }: Props) {
  const { t } = useI18n()
  const { user } = useAuth()
  const isAdmin = user?.role === 'admin'

  const [importType, setImportType] = useState<'orphan' | 'directory'>('orphan')
  const [localPath, setLocalPath] = useState('')
  const [name, setName] = useState('')
  const [displayName, setDisplayName] = useState('')
  const [serverType, setServerType] = useState('vanilla')
  const [mcVersion, setMcVersion] = useState('')
  const [javaVersion, setJavaVersion] = useState(() => String(getRecommendedJava('', 'vanilla')))
  const [maxMemory, setMaxMemory] = useState('2G')
  const [minMemory, setMinMemory] = useState('1G')
  const [port, setPort] = useState('')
  const [portSecondary, setPortSecondary] = useState('')
  const [eulaChecked, setEulaChecked] = useState(false)
  const [showSnapshot, setShowSnapshot] = useState(false)
  const [versionsLoading, setVersionsLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)

  const isBedrock = serverType === 'bedrock'
  const isProxy = isProxyServerType(serverType)
  const effectiveMode: 'orphan' | 'directory' = isAdmin ? importType : 'orphan'
  const effectivePath = localPath.trim()
  const recJava = getRecommendedJava(mcVersion, serverType)

  const handleLocalSubmit = async () => {
    if (!effectivePath) return
    setSubmitting(true)
    try {
      await serverApi.importLocalCreate({
        import_type: effectiveMode,
        path: effectivePath,
        target_server_name: name.trim() || undefined,
        display_name: displayName.trim() || undefined,
        server_type: serverType,
        mc_version: mcVersion || undefined,
        java_version: isBedrock ? undefined : javaVersion || undefined,
        assigned_port: port.trim() ? Number(port) : undefined,
        port_secondary: !isProxy && portSecondary.trim() ? Number(portSecondary) : undefined,
        max_memory: isBedrock ? undefined : maxMemory.trim() || undefined,
        min_memory: isBedrock ? undefined : minMemory.trim() || undefined,
        eula_accepted: isProxy || eulaChecked,
      })
      toast.success(t('servers.import_success'))
      refreshNotificationsNow()
      onImported()
      onClose()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('servers.import_error'), t))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="space-y-4">
      <p className="text-xs text-gray-500 dark:text-gray-400">{t('import.local_desc')}</p>

      {isAdmin && (
        <div className="space-y-2">
          <div className="flex gap-2">
            {(['orphan', 'directory'] as const).map((mode) => (
              <button
                key={mode}
                type="button"
                onClick={() => {
                  setImportType(mode)
                  setLocalPath('')
                }}
                className={`flex-1 flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl border-2 text-xs font-bold transition-colors ${
                  effectiveMode === mode
                    ? 'border-pastel-blue bg-pastel-blue/15 text-gray-800 dark:text-white'
                    : 'border-gray-200 dark:border-dream-border text-gray-500 dark:text-gray-400'
                }`}
              >
                {mode === 'directory' ? <Shield size={13} /> : <FolderSearch size={13} />}
                <span>{t(`import.local_mode_${mode}`)}</span>
              </button>
            ))}
          </div>
          {effectiveMode === 'directory' && (
            <p className="text-[11px] font-semibold text-amber-700 dark:text-amber-300 bg-amber-50 dark:bg-amber-900/20 border border-amber-300/60 dark:border-amber-700/40 rounded-xl px-3 py-2">
              {t('import.local_directory_admin_hint')}
            </p>
          )}
        </div>
      )}

      {effectiveMode === 'orphan' && (
        <LocalServerDirectoryPicker
          selectedPath={localPath}
          onSelect={(dir) => {
            setLocalPath(dir.path)
            if (!name.trim() || name === localPath) setName(dir.name)
          }}
        />
      )}

      <div>
        <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
          {effectiveMode === 'directory' ? t('import.local_abs_path') : t('import.local_path')} *
        </label>
        <input
          className={`${INPUT_CLS} font-mono`}
          placeholder={effectiveMode === 'directory' ? '/opt/minecraft/my-server' : 'my-server'}
          value={localPath}
          onChange={(e) => setLocalPath(e.target.value)}
        />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
            {t('servers.server_name')}
          </label>
          <input
            className={INPUT_CLS}
            placeholder="my-server"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </div>
        <div>
          <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
            {t('servers.display_name')}
          </label>
          <input
            className={INPUT_CLS}
            placeholder={t('servers.display_name_placeholder')}
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
          />
        </div>
      </div>

      <ServerCategoryAppSelector
        value={serverType}
        onChange={(nextType) => {
          setServerType(nextType)
          setMcVersion('')
          setJavaVersion(String(getRecommendedJava('', nextType)))
        }}
      />
      <McVersionSelector
        value={mcVersion}
        serverType={serverType}
        onChange={(v) => {
          setMcVersion(v)
          setJavaVersion(String(getRecommendedJava(v, serverType)))
        }}
        showSnapshot={showSnapshot}
        setShowSnapshot={setShowSnapshot}
        onLoadingChange={setVersionsLoading}
      />

      {!isBedrock && (
        <div>
          <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
            {t('server_settings.java_version')}
          </label>
          <select
            value={javaVersion}
            onChange={(e) => setJavaVersion(e.target.value)}
            className={INPUT_CLS}
          >
            {SUPPORTED_JAVA_LTS_VERSIONS.map((ver) => {
              const baseLabel = ver === 25 ? t('java.option_lts_latest', { version: ver }) : t('java.option_lts', { version: ver })
              return (
                <option key={ver} value={String(ver)}>
                  {baseLabel}{ver === recJava ? ` — ${t('servers.java_recommended')}` : ''}
                </option>
              )
            })}
          </select>
        </div>
      )}

      <div className={`grid gap-3 ${isBedrock ? 'grid-cols-1 sm:grid-cols-2' : isProxy ? 'grid-cols-2 sm:grid-cols-3' : 'grid-cols-2 sm:grid-cols-4'}`}>
        {!isBedrock && (
          <>
            <div>
              <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                {t('servers.max_memory')}
              </label>
              <input value={maxMemory} onChange={(e) => setMaxMemory(e.target.value)} placeholder="2G" className={INPUT_CLS} />
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                {t('servers.min_memory')}
              </label>
              <input value={minMemory} onChange={(e) => setMinMemory(e.target.value)} placeholder="1G" className={INPUT_CLS} />
            </div>
          </>
        )}
        <div>
          <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
            {isBedrock ? t('servers.port_ipv4') : t('servers.port')}
          </label>
          <input type="number" value={port} onChange={(e) => setPort(e.target.value)} placeholder={t('servers.port_auto')} className={INPUT_CLS} />
        </div>
        {!isProxy && (
          <div>
            <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
              {isBedrock ? t('servers.port_ipv6') : t('servers.query_port')}
            </label>
            <input type="number" value={portSecondary} onChange={(e) => setPortSecondary(e.target.value)} placeholder={t('servers.port_auto')} className={INPUT_CLS} />
          </div>
        )}
      </div>

      {!isProxy && (
        <label className="flex items-start gap-3 rounded-xl border-2 border-pastel-yellow bg-pastel-yellow/20 dark:border-amber-700/40 dark:bg-amber-900/20 p-3 cursor-pointer">
          <input
            type="checkbox"
            checked={eulaChecked}
            onChange={(e) => setEulaChecked(e.target.checked)}
            className="mt-0.5 w-4 h-4 rounded"
          />
          <span className="text-xs font-semibold text-gray-600 dark:text-gray-300">{t('import.eula_confirm')}</span>
        </label>
      )}
      <motion.button
        type="button"
        whileHover={{ scale: 1.02 }}
        whileTap={{ scale: 0.98 }}
        disabled={!effectivePath || versionsLoading || submitting}
        onClick={() => { void handleLocalSubmit() }}
        className="w-full btn-puffy py-3 font-black text-gray-700 dark:text-white disabled:opacity-50 flex items-center justify-center gap-2"
      >
        {submitting ? <LoadingSpinner size="sm" /> : <HardDriveDownload size={17} />}
        {t('import.commit_button')}
      </motion.button>
    </div>
  )
}
