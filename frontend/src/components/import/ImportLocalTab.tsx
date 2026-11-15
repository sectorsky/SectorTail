'use client'

/**
 * EN: Isolated local-directory registration tab for registering existing server folders without cross-tab state sharing.
 * JA: アップロードタブとフォーム状態を完全に分離した既存ローカルディレクトリ登録タブコンポーネント。
 */
import { useState } from 'react'
import { motion } from 'framer-motion'
import { HardDriveDownload, Loader2 } from 'lucide-react'
import toast from 'react-hot-toast'

import { serverApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { refreshNotificationsNow } from '@/lib/notificationStore'
import { isProxyServerType } from '@/lib/serverTypes'
import { extractErrorMessage } from '@/lib/utils'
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
  const [localPath, setLocalPath] = useState('')
  const [name, setName] = useState('')
  const [serverType, setServerType] = useState('vanilla')
  const [mcVersion, setMcVersion] = useState('')
  const [maxMemory] = useState('2G')
  const [minMemory] = useState('1G')
  const [eulaChecked, setEulaChecked] = useState(false)
  const [showSnapshot, setShowSnapshot] = useState(false)
  const [versionsLoading, setVersionsLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)

  const isBedrock = serverType === 'bedrock'
  const isProxy = isProxyServerType(serverType)
  const effectivePath = localPath.trim() || name.trim()

  const handleLocalSubmit = async () => {
    if (!effectivePath) return
    setSubmitting(true)
    try {
      await serverApi.importLocalCreate({
        import_type: 'orphan',
        path: effectivePath,
        target_server_name: name.trim() || undefined,
        server_type: serverType,
        mc_version: mcVersion || undefined,
        max_memory: isBedrock ? undefined : maxMemory,
        min_memory: isBedrock ? undefined : minMemory,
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
      <p className="text-xs text-gray-400">{t('import.local_desc')}</p>
      <LocalServerDirectoryPicker
        selectedPath={localPath}
        onSelect={(dir) => {
          setName(dir.name)
          setLocalPath(dir.path)
        }}
      />
      <div>
        <label className="text-xs font-bold text-gray-500 mb-1 block">{t('import.local_path')} *</label>
        <input
          className={INPUT_CLS}
          placeholder="my-server"
          value={localPath || name}
          onChange={(e) => {
            setName(e.target.value)
            setLocalPath(e.target.value)
          }}
        />
      </div>
      <ServerCategoryAppSelector
        value={serverType}
        onChange={(nextType) => {
          setServerType(nextType)
          setMcVersion('')
        }}
      />
      <McVersionSelector
        value={mcVersion}
        serverType={serverType}
        onChange={(v) => setMcVersion(v)}
        showSnapshot={showSnapshot}
        setShowSnapshot={setShowSnapshot}
        onLoadingChange={setVersionsLoading}
      />
      {!isProxy && (
        <label className="flex items-start gap-3 rounded-xl border-2 border-pastel-yellow bg-pastel-yellow/20 p-3 cursor-pointer">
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
        {submitting ? <Loader2 size={17} className="animate-spin" /> : <HardDriveDownload size={17} />}
        {t('import.commit_button')}
      </motion.button>
    </div>
  )
}
