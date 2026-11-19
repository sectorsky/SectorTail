'use client'

/**
 * EN: Minecraft server instance list page (/servers) displaying server cards, reordering controls, creation, import, and deletion modals.
 * JA: サーバーカード一覧、並べ替え操作、新規作成、インポート、および削除モーダルを提供するMinecraftサーバー一覧画面 (/servers)。
 */

import { useEffect, useState, useCallback, useRef } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import { motion, AnimatePresence } from 'framer-motion'
import AppLayout from '@/components/layout/AppLayout'
import ServerListHeader from '@/components/server/ServerListHeader'
import SortableServerCardItem from '@/components/server/SortableServerCardItem'
import ServerDeleteModal from '@/components/server/ServerDeleteModal'
import CreateServerModal from '@/components/server/CreateServerModal'
import ImportModal from '@/components/import/ImportModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useServerOrder } from '@/hooks/useServerOrder'
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'
import { serverApi, isDocumentHidden, isBackgroundNetworkError } from '@/lib/api'
import { MinecraftServer } from '@/types'
import toast from 'react-hot-toast'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'
import { useI18n } from '@/contexts/I18nContext'

/**
 * EN: Servers list page component supporting card reordering and server lifecycle actions.
 * JA: サーバーカードの並べ替えおよびサーバー作成・インポート・削除操作を提供する一覧ページコンポーネント。
 */
export default function ServersPage() {
  const { t } = useI18n()
  const searchParams = useSearchParams()
  const router = useRouter()
  const { hasPermission, hasServerPermission } = useAuth()
  const canCreate = hasPermission(PERM.SERVER_CREATE)
  const [servers, setServers] = useState<MinecraftServer[]>([])
  const [showCreate, setShowCreate] = useState(false)
  const [showImport, setShowImport] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<MinecraftServer | null>(null)
  const [loading, setLoading] = useState(true)

  const {
    isReordering,
    canReorder,
    displayServers,
    saving: savingOrder,
    draggedId,
    dragOverId,
    startReorder,
    cancelReorder,
    saveOrder,
    movePrev,
    moveNext,
    handleDragStart,
    handleDragOver,
    handleDrop,
    handleDragEnd,
    getItemState,
  } = useServerOrder({
    servers,
    hasServerPermission,
    onSaved: (nextServers) => setServers(nextServers),
    t,
  })

  const tRef = useRef(t)
  useEffect(() => {
    tRef.current = t
  }, [t])
  const isReorderingRef = useRef(isReordering)
  useEffect(() => {
    isReorderingRef.current = isReordering
  }, [isReordering])
  const lastErrorToastRef = useRef(false)
  const isFetchingRef = useRef(false)

  const load = useCallback(async (silent = false) => {
    // EN: Pause background auto-polling while reorder mode is active so draft order is not overwritten.
    // JA: 並べ替え編集中に自動ポーリングで編集中配列が上書きされないようバックグラウンド取得を一時停止する。
    if (silent && (isDocumentHidden() || isReorderingRef.current)) {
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
    let timer = setInterval(() => {
      void load(true)
    }, 8000)

    const handleVisibilityChange = () => {
      if (!isDocumentHidden()) {
        clearInterval(timer)
        void load(true)
        timer = setInterval(() => {
          void load(true)
        }, 8000)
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
        <ServerListHeader
          serverCount={servers.length}
          ghostCount={ghostCount}
          isReordering={isReordering}
          canReorder={canReorder}
          canCreate={canCreate}
          savingOrder={savingOrder}
          onRefresh={() => load(false)}
          onStartReorder={startReorder}
          onCancelReorder={cancelReorder}
          onSaveOrder={() => void saveOrder()}
          onOpenImport={() => setShowImport(true)}
          onOpenCreate={() => setShowCreate(true)}
        />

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
              {displayServers.map((s, idx) => (
                <SortableServerCardItem
                  key={s.id}
                  server={s}
                  index={idx}
                  isReordering={isReordering}
                  itemState={getItemState(s.id)}
                  isDragging={draggedId === s.id}
                  isDragOver={dragOverId === s.id}
                  disabled={savingOrder}
                  onRefresh={() => load(true)}
                  onDelete={() => setDeleteTarget(s)}
                  onMovePrev={movePrev}
                  onMoveNext={moveNext}
                  onDragStart={handleDragStart}
                  onDragOver={handleDragOver}
                  onDrop={handleDrop}
                  onDragEnd={handleDragEnd}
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
          <ServerDeleteModal
            server={deleteTarget}
            onClose={() => setDeleteTarget(null)}
            onDeleted={() => load(false)}
          />
        )}
      </AnimatePresence>
    </AppLayout>
  )
}
