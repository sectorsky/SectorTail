'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Minecraft server instance list page (/servers) displaying cards, multi-axis filtering, bulk operations, cloning, and reordering.
 * JA: サーバー一覧、検索・タグ絞り込み、一括電源操作、複製、作成・インポート、および並べ替えを提供する画面 (/servers)。
 */

import { useEffect, useMemo, useState, useCallback, useRef } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import { motion, AnimatePresence } from 'framer-motion'
import toast from 'react-hot-toast'

import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useTaskPoller } from '@/hooks/useTaskPoller'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'
import CreateServerModal from '@/components/server/CreateServerModal'
import ImportModal from '@/components/import/ImportModal'
import ServerCloneModal from '@/components/server/ServerCloneModal'
import ServerDeleteModal from '@/components/server/ServerDeleteModal'
import ServerFilterBulkBar from '@/components/server/ServerFilterBulkBar'
import ServerListHeader from '@/components/server/ServerListHeader'
import SortableServerCardItem from '@/components/server/SortableServerCardItem'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useServerOrder } from '@/hooks/useServerOrder'
import { serverApi, isDocumentHidden, isBackgroundNetworkError } from '@/lib/api'
import { PERM } from '@/lib/permissions'
import { getCategoryByServerType } from '@/lib/serverTypes'
import { MinecraftServer } from '@/types'

/**
 * EN: Servers list page component supporting filtering, bulk power actions, cloning, and card reordering.
 * JA: フィルタリング、一括電源操作、複製、および並べ替えに対応したサーバー一覧ページコンポーネント。
 */
export default function ServersPage() {
  const { t } = useI18n()
  const searchParams = useSearchParams()
  const router = useRouter()
  const { hasPermission, hasServerPermission } = useAuth()
  const canCreate = hasPermission(PERM.SERVER_CREATE)
  const { tasks } = useTaskPoller()
  const [servers, setServers] = useState<MinecraftServer[]>([])
  const [showCreate, setShowCreate] = useState(false)
  const [showImport, setShowImport] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<MinecraftServer | null>(null)
  const [cloneTarget, setCloneTarget] = useState<MinecraftServer | null>(null)
  const [loading, setLoading] = useState(true)

  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [categoryFilter, setCategoryFilter] = useState('')
  const [tagFilter, setTagFilter] = useState('')
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set())
  const [bulkBusy, setBulkBusy] = useState(false)

  const {
    isReordering, canReorder, displayServers, saving: savingOrder, draggedId, dragOverId,
    startReorder, cancelReorder, saveOrder, movePrev, moveNext,
    handleDragStart, handleDragOver, handleDrop, handleDragEnd, getItemState,
  } = useServerOrder({
    servers,
    hasServerPermission,
    onSaved: (nextServers) => setServers(nextServers),
    t,
  })

  const tRef = useRef(t)
  useEffect(() => { tRef.current = t }, [t])
  const isReorderingRef = useRef(isReordering)
  useEffect(() => { isReorderingRef.current = isReordering }, [isReordering])
  const lastErrorToastRef = useRef(false)
  const isFetchingRef = useRef(false)

  const load = useCallback(async (silent = false) => {
    if (silent && (isDocumentHidden() || isReorderingRef.current)) return
    if (isFetchingRef.current) return
    isFetchingRef.current = true
    try {
      const res = await serverApi.list()
      setServers(res.data)
      lastErrorToastRef.current = false
    } catch (e: any) {
      if (!isBackgroundNetworkError(e) && !silent && !lastErrorToastRef.current) {
        lastErrorToastRef.current = true
        toast.error(tRef.current('servers.load_error'))
      }
    } finally {
      isFetchingRef.current = false
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (searchParams?.get('openImport') === '1') { setShowImport(true); router.replace('/servers') }
    else if (searchParams?.get('openCreate') === '1') { setShowCreate(true); router.replace('/servers') }
  }, [searchParams, router])

  useEffect(() => {
    void load(false)
    let timer = setInterval(() => { void load(true) }, 8000)
    const onVis = () => {
      if (!isDocumentHidden()) {
        clearInterval(timer)
        void load(true)
        timer = setInterval(() => { void load(true) }, 8000)
      }
    }
    document.addEventListener('visibilitychange', onVis)
    return () => { clearInterval(timer); document.removeEventListener('visibilitychange', onVis) }
  }, [load])

  const allTags = useMemo(() => {
    const s = new Set<string>()
    servers.forEach((srv) => (srv.tags || []).forEach((tg) => s.add(tg)))
    return Array.from(s).sort()
  }, [servers])

  const visibleServers = useMemo(() => {
    if (isReordering) return displayServers
    const q = search.trim().toLowerCase()
    return displayServers.filter((srv) => {
      if (statusFilter && srv.status !== statusFilter) return false
      const cat = srv.category || getCategoryByServerType(srv.server_type)
      if (categoryFilter && cat !== categoryFilter) return false
      if (tagFilter && !(srv.tags || []).includes(tagFilter)) return false
      if (q) {
        const hay = [srv.name, srv.display_name, srv.mc_version, srv.server_type, ...(srv.tags || [])]
          .filter(Boolean)
          .join(' ')
          .toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })
  }, [displayServers, isReordering, search, statusFilter, categoryFilter, tagFilter])

  const selectedServers = useMemo(
    () => servers.filter((s) => selectedIds.has(s.id)),
    [servers, selectedIds],
  )
  const canBulkStart = selectedServers.some((s) => hasServerPermission(PERM.LIFECYCLE_START, s.id))
  const canBulkStop = selectedServers.some((s) => hasServerPermission(PERM.LIFECYCLE_STOP, s.id))
  const canBulkRestart = selectedServers.some((s) => hasServerPermission(PERM.LIFECYCLE_RESTART, s.id))

  const handleBulkAction = async (action: 'start' | 'stop' | 'restart') => {
    const permKey = action === 'start' ? PERM.LIFECYCLE_START : action === 'stop' ? PERM.LIFECYCLE_STOP : PERM.LIFECYCLE_RESTART
    const targets = selectedServers.filter((s) => hasServerPermission(permKey, s.id))
    if (targets.length === 0) return
    setBulkBusy(true)
    const results = await Promise.allSettled(targets.map((s) => serverApi[action](s.id)))
    const succeeded = results.filter((r) => r.status === 'fulfilled').length
    const failed = results.length - succeeded
    if (succeeded > 0) toast.success(t('servers.bulk_done', { succeeded, total: results.length }))
    if (failed > 0) toast.error(t('servers.bulk_partial_fail', { failed }))
    setBulkBusy(false)
    setSelectedIds(new Set())
    setTimeout(() => void load(false), 1200)
  }

  const ghostCount = servers.filter((s) => s.status === 'lost').length

  return (
    <AppLayout requiredPermission="menu.servers.read" title={t('servers.title')} maxWidth="wide">
      <div className="mx-auto w-full max-w-[1440px] space-y-4">
        <ServerListHeader
          serverCount={servers.length}
          ghostCount={ghostCount}
          isReordering={isReordering}
          canReorder={canReorder}
          canCreate={canCreate}
          savingOrder={savingOrder}
          onRefresh={() => load(false)}
          onStartReorder={() => { setSelectedIds(new Set()); startReorder() }}
          onCancelReorder={cancelReorder}
          onSaveOrder={() => void saveOrder()}
          onOpenImport={() => setShowImport(true)}
          onOpenCreate={() => setShowCreate(true)}
        />

        {!loading && servers.length > 0 && !isReordering && (
          <ServerFilterBulkBar
            search={search}
            onSearchChange={setSearch}
            statusFilter={statusFilter}
            onStatusFilterChange={setStatusFilter}
            categoryFilter={categoryFilter}
            onCategoryFilterChange={setCategoryFilter}
            tagFilter={tagFilter}
            onTagFilterChange={setTagFilter}
            allTags={allTags}
            visibleServers={visibleServers}
            selectedIds={selectedIds}
            onSelectAllVisible={() => setSelectedIds(new Set(visibleServers.map((s) => s.id)))}
            onClearSelection={() => setSelectedIds(new Set())}
            onBulkAction={handleBulkAction}
            bulkBusy={bulkBusy}
            canBulkStart={canBulkStart}
            canBulkStop={canBulkStop}
            canBulkRestart={canBulkRestart}
          />
        )}

        {loading ? (
          <LoadingSpinner className="py-20" />
        ) : servers.length === 0 ? (
          <div className="card-puffy p-16 text-center">
            <img src="/images/logo.svg" alt={t('common.logo_alt')} className="mx-auto mb-4 h-16 w-16" />
            <h3 className="mb-2 text-xl font-black text-gray-700 dark:text-white">{t('servers.no_servers')}</h3>
            <p className="mb-6 text-gray-400">{t('servers.no_servers_hint')}</p>
            <div className="flex flex-wrap justify-center gap-3">
              {canCreate && (
                <>
                  <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} onClick={() => setShowCreate(true)} className="btn-puffy px-8 py-3 font-black text-gray-700">
                    {t('servers.add_first')}
                  </motion.button>
                  <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} onClick={() => setShowImport(true)} className="inline-flex items-center gap-2 rounded-2xl border-2 border-pastel-blue/40 px-8 py-3 font-black text-gray-600 shadow-sm transition-colors hover:bg-pastel-blue/10 dark:border-dream-border dark:text-gray-300">
                    <YumekawaIcon name="package" tone="blue" size={16} />
                    {t('servers.import_existing')}
                  </motion.button>
                </>
              )}
            </div>
          </div>
        ) : visibleServers.length === 0 ? (
          <div className="card-puffy p-12 text-center text-sm font-bold text-gray-400">
            {t('servers.filter_no_match')}
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 2xl:grid-cols-3">
            <AnimatePresence>
              {visibleServers.map((s, idx) => (
                <SortableServerCardItem
                  key={s.id}
                  server={s}
                  index={idx}
                  tasks={tasks.filter((task) => task.server_id === s.id)}
                  isReordering={isReordering}
                  itemState={getItemState(s.id)}
                  isDragging={draggedId === s.id}
                  isDragOver={dragOverId === s.id}
                  disabled={savingOrder}
                  selected={selectedIds.has(s.id)}
                  onToggleSelect={(sid) =>
                    setSelectedIds((cur) => {
                      const next = new Set(cur)
                      if (next.has(sid)) next.delete(sid)
                      else next.add(sid)
                      return next
                    })
                  }
                  onTagClick={(tg) => setTagFilter((cur) => (cur === tg ? '' : tg))}
                  onClone={() => setCloneTarget(s)}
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
        {showCreate && <CreateServerModal onClose={() => setShowCreate(false)} onCreated={() => load(false)} />}
        {showImport && <ImportModal onClose={() => setShowImport(false)} onImported={() => load(false)} />}
        {deleteTarget && <ServerDeleteModal server={deleteTarget} onClose={() => setDeleteTarget(null)} onDeleted={() => load(false)} />}
        {cloneTarget && <ServerCloneModal sourceServer={cloneTarget} onClose={() => setCloneTarget(null)} />}
      </AnimatePresence>
    </AppLayout>
  )
}
