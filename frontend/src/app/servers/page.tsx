'use client'

/**
 * EN: Minecraft server instance list page (/servers) displaying server cards, creation, import, and deletion modals.
 * JA: サーバーカード一覧、新規作成、インポート、および削除モーダルを提供するMinecraftサーバー一覧画面 (/servers)。
 */

import { useEffect, useState, useCallback, useRef } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import { motion, AnimatePresence } from 'framer-motion'
import AppLayout from '@/components/layout/AppLayout'
import ServerCard from '@/components/server/ServerCard'
import CreateServerModal from '@/components/server/CreateServerModal'
import ImportModal from '@/components/import/ImportModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'
import { serverApi, isDocumentHidden, isBackgroundNetworkError } from '@/lib/api'
import { MinecraftServer } from '@/types'
import { Plus, RefreshCw, Trash2, AlertTriangle, HardDriveDownload } from 'lucide-react'
import toast from 'react-hot-toast'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'

/**
 * EN: Confirmation modal for deleting a Minecraft server instance.
 * JA: Minecraftサーバーインスタンスの削除確認モーダル。
 */
function DeleteModal({
  server,
  onClose,
  onDeleted,
}: {
  server: MinecraftServer
  onClose: () => void
  onDeleted: () => void
}) {
  const { t } = useI18n()
  const [deleteFiles, setDeleteFiles] = useState(false)
  const [loading, setLoading] = useState(false)

  const handleDelete = async () => {
    setLoading(true)
    try {
      await serverApi.delete(server.id, deleteFiles)
      toast.success(t('servers.delete_success', { name: server.display_name }))
      onDeleted()
      onClose()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('servers.delete_error'), t))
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
        className="card-puffy w-full max-w-md p-8 space-y-5"
      >
        <div className="flex items-center gap-3">
          <div className="p-3 rounded-2xl bg-red-100 dark:bg-red-900/30">
            <Trash2 size={22} className="text-red-500" />
          </div>
          <div>
            <h2 className="text-xl font-black text-gray-800 dark:text-white">
              {t('servers.delete_modal_title')}
            </h2>
            <p className="text-sm text-gray-400">「{server.display_name}」</p>
          </div>
        </div>
        <p className="text-sm text-gray-600 dark:text-gray-300">{t('servers.delete_confirm')}</p>
        <label className="flex items-start gap-3 p-3 rounded-2xl bg-red-50 dark:bg-red-900/20 cursor-pointer border border-red-200 dark:border-red-800">
          <input
            type="checkbox"
            checked={deleteFiles}
            onChange={(e) => setDeleteFiles(e.target.checked)}
            className="mt-0.5 w-4 h-4 rounded accent-red-500"
          />
          <div>
            <span className="text-sm font-bold text-red-600 dark:text-red-400">
              {t('servers.delete_files')}
            </span>
            <p className="text-xs text-red-400 mt-0.5">{t('servers.delete_files_desc')}</p>
          </div>
        </label>
        <div className="flex gap-3">
          <button
            onClick={onClose}
            className="flex-1 py-2.5 rounded-2xl border-2 border-gray-200 dark:border-dream-border font-bold text-gray-500 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-dream-surface transition-colors"
          >
            {t('common.cancel')}
          </button>
          <motion.button
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            onClick={handleDelete}
            disabled={loading}
            className="flex-1 py-2.5 btn-puffy btn-puffy-danger text-white font-bold disabled:opacity-50"
          >
            {loading ? t('common.deleting') : t('servers.delete_btn')}
          </motion.button>
        </div>
      </motion.div>
    </motion.div>
  )
}

/**
 * EN: Servers list page component.
 * JA: サーバー一覧ページコンポーネント。
 */
export default function ServersPage() {
  const { t } = useI18n()
  const searchParams = useSearchParams()
  const router = useRouter()
  const { hasPermission } = useAuth()
  const canCreate = hasPermission(PERM.SERVER_CREATE)
  const [servers, setServers] = useState<MinecraftServer[]>([])
  const [showCreate, setShowCreate] = useState(false)
  const [showImport, setShowImport] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<MinecraftServer | null>(null)
  const [loading, setLoading] = useState(true)

  const tRef = useRef(t)
  useEffect(() => {
    tRef.current = t
  }, [t])
  const lastErrorToastRef = useRef(false)
  const isFetchingRef = useRef(false)

  const load = useCallback(async (silent = false) => {
    if (silent && isDocumentHidden()) {
      return
    }
    if (isFetchingRef.current) return
    isFetchingRef.current = true

    try {
      const res = await serverApi.list()
      setServers(res.data)
      lastErrorToastRef.current = false
    } catch (e: any) {
      if (!isBackgroundNetworkError(e)) {
        if (!silent && !lastErrorToastRef.current) {
          lastErrorToastRef.current = true
          toast.error(tRef.current('servers.load_error'))
        }
      }
    } finally {
      isFetchingRef.current = false
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (searchParams?.get('openImport') === '1') {
      setShowImport(true)
      router.replace('/servers')
    }
  }, [searchParams, router])

  useEffect(() => {
    load(false)
    let timer = setInterval(() => { void load(true) }, 8000)

    const handleVisibilityChange = () => {
      if (!isDocumentHidden()) {
        clearInterval(timer)
        void load(true)
        timer = setInterval(() => { void load(true) }, 8000)
      }
    }

    document.addEventListener('visibilitychange', handleVisibilityChange)

    return () => {
      clearInterval(timer)
      document.removeEventListener('visibilitychange', handleVisibilityChange)
    }
  }, [load])

  const ghostCount = servers.filter((s) => s.status === 'lost').length

  return (
    <AppLayout requiredPermission="menu.servers.read" title={t('servers.title')}>
      <div className="space-y-4">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div className="flex items-center gap-3">
            <p className="text-sm text-gray-500 dark:text-gray-400 font-semibold">
              {servers.length} {t('servers.server_count')}
            </p>
            {ghostCount > 0 && (
              <span className="flex items-center gap-1.5 text-xs font-bold px-3 py-1 rounded-full bg-orange-100 dark:bg-orange-900/30 text-orange-600 dark:text-orange-300">
                <AlertTriangle size={12} /> {ghostCount} {t('servers.ghost_servers')}
              </span>
            )}
          </div>
          <div className="flex gap-2 flex-wrap">
            <motion.button
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onClick={() => load(false)}
              className="p-2.5 rounded-xl bg-white dark:bg-dream-surface border border-pastel-blue/30 dark:border-dream-border shadow-sm"
            >
              <RefreshCw size={16} className="text-gray-500 dark:text-gray-300" />
            </motion.button>
            {canCreate && (
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={() => setShowImport(true)}
                className="flex items-center gap-2 px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border bg-white dark:bg-dream-surface text-gray-600 dark:text-gray-300 font-bold text-sm hover:bg-pastel-blue/10 shadow-sm transition-colors"
              >
                <HardDriveDownload size={15} /> {t('servers.import_server')}
              </motion.button>
            )}
            {canCreate && (
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={() => setShowCreate(true)}
                className="flex items-center gap-2 px-4 py-2.5 btn-puffy text-gray-700 font-bold text-sm"
              >
                <Plus size={16} /> {t('servers.add_server')}
              </motion.button>
            )}
          </div>
        </div>

        {loading ? (
          <LoadingSpinner className="py-20" />
        ) : servers.length === 0 ? (
          <div className="card-puffy p-16 text-center">
            <img src="/images/logo.svg" alt={t('common.logo_alt')} className="mx-auto mb-4 h-16 w-16" />
            <h3 className="text-xl font-black text-gray-700 dark:text-white mb-2">
              {t('servers.no_servers')}
            </h3>
            <p className="text-gray-400 mb-6">{t('servers.no_servers_hint')}</p>
            <div className="flex gap-3 justify-center flex-wrap">
              {canCreate && (
                <>
                  <motion.button
                    whileHover={{ scale: 1.05 }}
                    whileTap={{ scale: 0.95 }}
                    onClick={() => setShowCreate(true)}
                    className="btn-puffy px-8 py-3 font-black text-gray-700"
                  >
                    {t('servers.add_first')}
                  </motion.button>
                  <motion.button
                    whileHover={{ scale: 1.05 }}
                    whileTap={{ scale: 0.95 }}
                    onClick={() => setShowImport(true)}
                    className="inline-flex items-center gap-2 px-8 py-3 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border font-black text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/10 shadow-sm transition-colors"
                  >
                    <YumekawaIcon name="package" tone="blue" size={16} />
                    {t('servers.import_existing')}
                  </motion.button>
                </>
              )}
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-4">
            <AnimatePresence>
              {servers.map((s) => (
                <ServerCard
                  key={s.id}
                  server={s}
                  onRefresh={() => load(true)}
                  onDelete={() => setDeleteTarget(s)}
                />
              ))}
            </AnimatePresence>
          </div>
        )}
      </div>

      <AnimatePresence>
        {showCreate && (
          <CreateServerModal onClose={() => setShowCreate(false)} onCreated={() => load(false)} />
        )}
        {showImport && (
          <ImportModal onClose={() => setShowImport(false)} onImported={() => load(false)} />
        )}
        {deleteTarget && (
          <DeleteModal
            server={deleteTarget}
            onClose={() => setDeleteTarget(null)}
            onDeleted={() => load(false)}
          />
        )}
      </AnimatePresence>
    </AppLayout>
  )
}
