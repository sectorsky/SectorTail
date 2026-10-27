'use client'
/**
 * CreateServerModal.tsx
 *
 * サーバー新規作成モーダル。
 * - Step 1: サーバー種別 (`ServerCategory`) ➔ Step 2: サーバーアプリケーション (`ServerType`) の2段階選択
 * - 全 11 種類のサーバーアプリケーションのバージョン・ビルド選択とダウンロード URL プレビュー
 */
import { useCallback, useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { X } from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import { refreshNotificationsNow } from '@/lib/notificationStore'
import { isProxyServerType } from '@/lib/serverTypes'
import { buildCreateServerPayload, type CreateServerFormState } from '@/lib/createServerPayload'
import type { ServerType } from '@/types'
import ServerCategoryAppSelector from '@/components/server/ServerCategoryAppSelector'
import CreateServerVersionFields from '@/components/server/CreateServerVersionFields'
import { useCreateServerVersions } from '@/components/server/useCreateServerVersions'

const INPUT_CLS =
  'w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border bg-white dark:bg-dream-surface text-gray-800 dark:text-white font-semibold focus:outline-none focus:border-pastel-blue text-sm shadow-sm'

interface CreateServerModalProps {
  onClose: () => void
  onCreated: () => void
}

export default function CreateServerModal({ onClose, onCreated }: CreateServerModalProps) {
  const { t } = useI18n()
  const [form, setForm] = useState<CreateServerFormState>(() => ({
    name: '', display_name: '', server_type: 'vanilla', mc_version: '',
    max_memory: '2G', min_memory: '1G', port: '', port_secondary: '',
    motd: t('servers.default_motd'), auto_restart: false,
  }))
  const [loading, setLoading] = useState(false)
  const [systemInfo, setSystemInfo] = useState<{ os?: string; is_termux?: boolean } | null>(null)
  const setMcVersion = useCallback((nextVer: string) => setForm((f) => ({ ...f, mc_version: nextVer })), [])
  const verState = useCreateServerVersions(form.server_type, form.mc_version, setMcVersion)
  const isTermux = systemInfo?.is_termux === true || systemInfo?.os === 'termux'
  const isBedrock = form.server_type === 'bedrock'
  const isProxy = isProxyServerType(form.server_type)

  useEffect(() => {
    let cancelled = false
    serverApi.systemInfo()
      .then((res) => { if (!cancelled) setSystemInfo(res.data) })
      .catch(() => { if (!cancelled) setSystemInfo(null) })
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
    setForm((f) => ({ ...f, server_type: nextType, mc_version: defaultVer }))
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
        <h2 className="text-2xl font-black text-gray-800 dark:text-white mb-6">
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

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            {!isBedrock && (
              <>
                <div>
                  <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                    {t('servers.max_memory')}
                  </label>
                  <input
                    value={form.max_memory}
                    onChange={(e) => setForm({ ...form, max_memory: e.target.value })}
                    placeholder="2G"
                    className={INPUT_CLS}
                  />
                </div>
                <div>
                  <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                    {t('servers.min_memory')}
                  </label>
                  <input
                    value={form.min_memory}
                    onChange={(e) => setForm({ ...form, min_memory: e.target.value })}
                    placeholder="1G"
                    className={INPUT_CLS}
                  />
                </div>
              </>
            )}
            <div>
              <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                {isBedrock ? t('servers.port_ipv4') : t('servers.port')}{' '}
                {isBedrock ? t('servers.port_default_bedrock') : t('servers.port_default_java')}
              </label>
              <input
                type="number"
                value={form.port}
                onChange={(e) => setForm({ ...form, port: e.target.value })}
                placeholder={t('servers.port_auto')}
                className={INPUT_CLS}
              />
            </div>
            {isBedrock && (
              <div>
                <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                  {t('servers.port_ipv6')} {t('servers.port_default_bedrock_v6')}
                </label>
                <input
                  type="number"
                  value={form.port_secondary}
                  onChange={(e) => setForm({ ...form, port_secondary: e.target.value })}
                  placeholder={t('servers.port_auto')}
                  className={INPUT_CLS}
                />
              </div>
            )}
          </div>

          {!isBedrock && !isProxy && (
            <div>
              <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                {t('servers.query_port')}
              </label>
              <input
                type="number"
                value={form.port_secondary}
                onChange={(e) => setForm({ ...form, port_secondary: e.target.value })}
                placeholder={t('servers.query_port_auto')}
                className={INPUT_CLS}
              />
              <p className="text-xs text-gray-400 dark:text-gray-500 mt-1">
                {t('servers.query_port_hint')}
              </p>
            </div>
          )}

          {!isBedrock && (
            <div className="flex items-center gap-3">
              <input
                type="checkbox"
                id="auto_restart"
                checked={form.auto_restart}
                onChange={(e) => setForm({ ...form, auto_restart: e.target.checked })}
                className="w-4 h-4 rounded accent-pastel-blue"
              />
              <label
                htmlFor="auto_restart"
                className="text-sm font-semibold text-gray-600 dark:text-gray-300"
              >
                {t('servers.auto_restart')}
              </label>
            </div>
          )}

          <motion.button
            type="submit"
            disabled={loading || verState.isAnyVersionLoading}
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            className="w-full btn-puffy py-3 font-black text-gray-700 disabled:opacity-50"
          >
            {loading ? t('common.creating') : t('servers.create_btn')}
          </motion.button>
        </form>
      </motion.div>
    </motion.div>
  )
}
