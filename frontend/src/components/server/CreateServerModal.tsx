'use client'

/**
 * EN: Modal dialog for creating new Minecraft servers with category selection, version resolution, and config.
 * JA: サーバー種別選択、バージョン解決、および初期設定を行うサーバー新規作成モーダルダイアログ。
 */

import { useCallback, useEffect, useMemo, useState } from 'react'
import { motion } from 'framer-motion'
import { X } from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import { refreshNotificationsNow } from '@/lib/notificationStore'
import { getRecommendedJava, isProxyServerType } from '@/lib/serverTypes'
import { buildCreateServerPayload, type CreateServerFormState } from '@/lib/createServerPayload'
import type { MinecraftServer, ServerType } from '@/types'
import ServerCategoryAppSelector from '@/components/server/ServerCategoryAppSelector'
import CreateServerVersionFields from '@/components/server/CreateServerVersionFields'
import CreateServerResourceFields from '@/components/server/CreateServerResourceFields'
import { useCreateServerVersions } from '@/components/server/useCreateServerVersions'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'

const INPUT_CLS =
  'w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border bg-white dark:bg-dream-surface text-gray-800 dark:text-white font-semibold focus:outline-none focus:border-pastel-blue text-sm shadow-sm'

interface CreateServerModalProps {
  onClose: () => void
  onCreated: () => void
}

export default function CreateServerModal({ onClose, onCreated }: CreateServerModalProps) {
  const { t } = useI18n()
  const [form, setForm] = useState<CreateServerFormState>(() => ({
    name: '',
    display_name: '',
    server_type: 'vanilla',
    mc_version: '',
    java_version: String(getRecommendedJava('', 'vanilla')),
    max_memory: '2G',
    min_memory: '1G',
    port: '',
    port_secondary: '',
    motd: t('servers.default_motd'),
    auto_start_on_boot: false,
    auto_restart_on_crash: false,
    auto_restart: false,
    level_seed: '',
  }))
  const [javaManuallySelected, setJavaManuallySelected] = useState(false)
  const [loading, setLoading] = useState(false)
  const [systemInfo, setSystemInfo] = useState<{ os?: string; is_termux?: boolean } | null>(null)
  const [existingServers, setExistingServers] = useState<MinecraftServer[]>([])
  const setMcVersion = useCallback((nextVer: string) => setForm((f) => ({ ...f, mc_version: nextVer })), [])
  const verState = useCreateServerVersions(form.server_type, form.mc_version, setMcVersion)
  const isTermux = systemInfo?.is_termux === true || systemInfo?.os === 'termux'
  const isBedrock = form.server_type === 'bedrock'
  const isProxy = isProxyServerType(form.server_type)

  // EN: Compute recommended Java LTS version based on selected server type and Minecraft version.
  // JA: 選択中のサーバー種別とMinecraftバージョンから推奨Java LTSバージョンを算出する。
  const effectiveMcVersion =
    form.server_type === 'neoforge' ? verState.neoforgeMcVersion || form.mc_version : form.mc_version
  const recommendedJava = useMemo(
    () => getRecommendedJava(effectiveMcVersion, form.server_type),
    [effectiveMcVersion, form.server_type],
  )

  // EN: Automatically synchronize Java version selection to the recommended LTS unless manually locked by the user.
  // JA: ユーザーが手動でJavaバージョンを固定していない限り、サーバー種別やバージョンの変更に合わせて推奨Javaへ自動追従する。
  useEffect(() => {
    if (isBedrock || javaManuallySelected) return
    const nextJava = String(recommendedJava)
    setForm((curr) => (curr.java_version === nextJava ? curr : { ...curr, java_version: nextJava }))
  }, [isBedrock, javaManuallySelected, recommendedJava])

  useEffect(() => {
    let cancelled = false
    serverApi.systemInfo()
      .then((res) => { if (!cancelled) setSystemInfo(res.data) })
      .catch(() => { if (!cancelled) setSystemInfo(null) })
    serverApi.list()
      .then((res) => { if (!cancelled) setExistingServers(Array.isArray(res.data) ? res.data : []) })
      .catch(() => { if (!cancelled) setExistingServers([]) })
    return () => { cancelled = true }
  }, [])

  useEffect(() => {
    if (isTermux && form.server_type === 'bedrock') {
      setForm((curr) => ({ ...curr, server_type: 'vanilla' }))
      toast.error(t('servers.bedrock_not_on_termux'))
    }
  }, [isTermux, form.server_type, t])

  const handleServerTypeChange = (nextType: ServerType) => {
    if (nextType === 'bedrock' && isTermux) {
      toast.error(t('servers.bedrock_not_on_termux'))
      return
    }
    const defaultVer = verState.getDefaultVersionForType(nextType)
    const nextRecJava = String(getRecommendedJava(defaultVer, nextType))
    setForm((f) => ({
      ...f,
      server_type: nextType,
      mc_version: defaultVer,
      java_version: javaManuallySelected ? f.java_version : nextRecJava,
    }))
  }

  const handleJavaVersionChange = (nextJava: string) => {
    setJavaManuallySelected(true)
    setForm((f) => ({ ...f, java_version: nextJava }))
  }

  const handleResetJavaAuto = () => {
    setJavaManuallySelected(false)
    setForm((f) => ({ ...f, java_version: String(recommendedJava) }))
  }

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    try {
      if (isTermux && form.server_type === 'bedrock') {
        toast.error(t('servers.bedrock_not_on_termux'))
        return
      }
      if (form.server_type === 'neoforge' && !verState.neoforgeVersion) {
        toast.error(t('servers.neoforge_version_required'))
        return
      }
      const payload = buildCreateServerPayload(form, verState)
      await serverApi.create(payload)
      toast.success(t('servers.create_success'))
      window.dispatchEvent(new CustomEvent('task-started'))
      refreshNotificationsNow()
      onCreated()
      onClose()
    } catch (err: any) {
      const detail = extractErrorMessage(err, t('common.error'), t)
      toast.error(detail)
      if (isBedrock && !verState.bedrockManualUrl.trim()) {
        const lower = detail.toLowerCase()
        if (lower.includes('bedrock') || lower.includes('could not') || lower.includes('version')) {
          verState.setBedrockFetchFailed(true)
          verState.setShowBedrockManual(true)
        }
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.9, y: 20 }}
        transition={{ type: 'spring', damping: 26, stiffness: 310 }}
        className="card-puffy w-full max-w-lg p-8 relative max-h-[90vh] overflow-y-auto"
      >
        <button
          type="button"
          onClick={onClose}
          className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface text-gray-500 dark:text-gray-400"
        >
          <X size={18} />
        </button>
        <h2 className="flex items-center gap-2 text-2xl font-black text-gray-800 dark:text-white mb-6">
          <YumekawaIcon name="plus" tone="blue" size={22} />
          {t('servers.create_modal_title')}
        </h2>

        <form onSubmit={submit} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                {t('servers.server_name')} *
              </label>
              <input
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder={t('servers.server_name_placeholder')}
                className={INPUT_CLS}
              />
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                {t('servers.display_name')}
              </label>
              <input
                value={form.display_name}
                onChange={(e) => setForm({ ...form, display_name: e.target.value })}
                placeholder={t('servers.display_name_placeholder')}
                className={INPUT_CLS}
              />
            </div>
          </div>

          {isTermux && (
            <div className="flex items-start gap-2 rounded-2xl border border-amber-300/60 bg-amber-50 px-3 py-3 text-xs font-semibold text-amber-700 dark:border-amber-700/40 dark:bg-amber-900/20 dark:text-amber-300">
              <span>!</span>
              <span>{t('servers.bedrock_not_on_termux_hint')}</span>
            </div>
          )}

          <ServerCategoryAppSelector
            value={form.server_type}
            onChange={handleServerTypeChange}
            isTermux={isTermux}
          />

          <CreateServerVersionFields
            serverType={form.server_type}
            mcVersion={form.mc_version}
            onChangeMcVersion={setMcVersion}
            verState={verState}
            inputClassName={INPUT_CLS}
          />

          <CreateServerResourceFields
            form={form}
            setForm={setForm}
            isBedrock={isBedrock}
            isProxy={isProxy}
            inputClassName={INPUT_CLS}
            existingServers={existingServers}
            recommendedJava={recommendedJava}
            javaManuallySelected={javaManuallySelected}
            onChangeJavaVersion={handleJavaVersionChange}
            onResetJavaAuto={handleResetJavaAuto}
          />

          <motion.button
            type="submit"
            disabled={loading || verState.isAnyVersionLoading}
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            className="w-full btn-puffy py-3 font-black text-gray-700 disabled:opacity-50 inline-flex items-center justify-center gap-2"
          >
            {loading ? t('common.creating') : (
              <>
                <YumekawaIcon name="rocket" tone="pink" size={16} />
                {t('servers.create_btn')}
              </>
            )}
          </motion.button>
        </form>
      </motion.div>
    </motion.div>
  )
}
