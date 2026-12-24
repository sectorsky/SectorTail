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
import { getRecommendedJava, isProxyServerType } from '@/lib/serverTypes'
import { extractErrorMessage } from '@/lib/utils'
import LoadingSpinner from '@/components/LoadingSpinner'
import SegmentedTabs from '@/components/ui/SegmentedTabs'
import ImportServerFields, { IMPORT_FIELD_CLASS, IMPORT_LABEL_CLASS, type ImportServerValues } from './ImportServerFields'
import LocalServerDirectoryPicker from './LocalServerDirectoryPicker'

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
  const [form, setForm] = useState<ImportServerValues>(() => ({
    name: '',
    display_name: '',
    server_type: 'vanilla',
    mc_version: '',
    java_version: String(getRecommendedJava('', 'vanilla')),
    max_memory: '2G',
    min_memory: '1G',
    port: '',
    port_secondary: '',
  }))
  const [eulaChecked, setEulaChecked] = useState(false)
  const [showSnapshot, setShowSnapshot] = useState(false)
  const [versionsLoading, setVersionsLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)

  const isBedrock = form.server_type === 'bedrock'
  const isProxy = isProxyServerType(form.server_type)
  const effectiveMode: 'orphan' | 'directory' = isAdmin ? importType : 'orphan'
  const effectivePath = localPath.trim()

  const handleLocalSubmit = async () => {
    if (!effectivePath) return
    setSubmitting(true)
    try {
      await serverApi.importLocalCreate({
        import_type: effectiveMode,
        path: effectivePath,
        target_server_name: form.name.trim() || undefined,
        display_name: form.display_name.trim() || undefined,
        server_type: form.server_type,
        mc_version: form.mc_version || undefined,
        java_version: isBedrock ? undefined : form.java_version || undefined,
        assigned_port: form.port.trim() ? Number(form.port) : undefined,
        port_secondary: !isProxy && form.port_secondary.trim() ? Number(form.port_secondary) : undefined,
        max_memory: isBedrock ? undefined : form.max_memory.trim() || undefined,
        min_memory: isBedrock ? undefined : form.min_memory.trim() || undefined,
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
      {isAdmin && (
        <div className="space-y-2">
          <SegmentedTabs
            label={t('import.way_local')}
            value={effectiveMode}
            onChange={(mode) => {
              setImportType(mode)
              setLocalPath('')
            }}
            options={[
              { key: 'orphan', label: t('import.local_mode_orphan'), icon: FolderSearch },
              { key: 'directory', label: t('import.local_mode_directory'), icon: Shield },
            ]}
            className="w-full"
          />
          {effectiveMode === 'directory' && (
            <p className="text-xs font-medium text-amber-700 dark:text-amber-300 bg-amber-50 dark:bg-amber-900/20 border border-amber-300/60 dark:border-amber-700/40 rounded-xl px-3 py-2">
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
            setForm((current) => (!current.name.trim() || current.name === localPath ? { ...current, name: dir.name } : current))
          }}
        />
      )}

      <label className="block">
        <span className={IMPORT_LABEL_CLASS}>{t(effectiveMode === 'directory' ? 'import.local_abs_path' : 'import.local_path')}</span>
        <input
          className={`${IMPORT_FIELD_CLASS} tabular-nums`}
          placeholder={effectiveMode === 'directory' ? '/opt/minecraft/my-server' : 'my-server'}
          value={localPath}
          onChange={(e) => setLocalPath(e.target.value)}
        />
      </label>

      <ImportServerFields
        values={form}
        onChange={(patch) => setForm((current) => ({ ...current, ...patch }))}
        showSnapshot={showSnapshot}
        setShowSnapshot={setShowSnapshot}
        onVersionsLoading={setVersionsLoading}
      />

      {!isProxy && (
        <label className="flex items-start gap-3 rounded-xl border-2 border-pastel-yellow bg-pastel-yellow/20 dark:border-amber-700/40 dark:bg-amber-900/20 p-3 cursor-pointer">
          <input
            type="checkbox"
            checked={eulaChecked}
            onChange={(e) => setEulaChecked(e.target.checked)}
            className="mt-0.5 w-4 h-4 rounded"
          />
          <span className="text-xs font-medium text-gray-600 dark:text-gray-300">{t('import.eula_confirm')}</span>
        </label>
      )}
      <motion.button
        type="button"
        whileHover={{ scale: 1.02 }}
        whileTap={{ scale: 0.98 }}
        disabled={!effectivePath || versionsLoading || submitting}
        onClick={() => { void handleLocalSubmit() }}
        className="w-full btn-puffy py-3 font-extrabold text-gray-700 disabled:opacity-50 flex items-center justify-center gap-2"
      >
        {submitting ? <LoadingSpinner size="sm" /> : <HardDriveDownload size={17} />}
        {t('import.commit_button')}
      </motion.button>
    </div>
  )
}
