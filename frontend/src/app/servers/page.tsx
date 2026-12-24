'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Minecraft server instance list page (/servers) displaying cards, multi-axis filtering, bulk operations, cloning, and reordering.
 * JA: サーバー一覧、検索・タグ絞り込み、一括電源操作、複製、作成・インポート、および並べ替えを提供する画面 (/servers)。
 */

import { useEffect, useMemo, useState, useCallback, useRef } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import { AnimatePresence } from 'framer-motion'
import toast from 'react-hot-toast'

import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useTaskPoller } from '@/hooks/useTaskPoller'
import CreateServerModal from '@/components/server/CreateServerModal'
import ImportModal from '@/components/import/ImportModal'
import ServerBulkBar, { type BulkAction } from '@/components/server/ServerBulkBar'
import ServerCloneModal from '@/components/server/ServerCloneModal'
import ServerDeleteModal from '@/components/server/ServerDeleteModal'
import ServerFilterBar from '@/components/server/ServerFilterBar'
import ServerListHeader from '@/components/server/ServerListHeader'
import ServerGroupDialog from '@/components/server/groups/ServerGroupDialog'
import ServerUnitGrid from '@/components/server/groups/ServerUnitGrid'
import UngroupDialog from '@/components/server/groups/UngroupDialog'
import EmptyState from '@/components/ui/EmptyState'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useServerFilters } from '@/hooks/useServerFilters'
import { useServerOrder } from '@/hooks/useServerOrder'
import { serverApi, isDocumentHidden, isBackgroundNetworkError } from '@/lib/api'
import { serverGroupApi, type ServerGroup } from '@/lib/api/serverGroups'
import { PERM } from '@/lib/permissions'
import { refreshServerList } from '@/lib/serverListStore'
import { toServerUnits } from '@/lib/serverGroups'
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
  const [groups, setGroups] = useState<ServerGroup[]>([])
  const [editingGroup, setEditingGroup] = useState<ServerGroup | 'new' | null>(null)
  const [ungroupTarget, setUngroupTarget] = useState<ServerGroup | null>(null)
  const [loading, setLoading] = useState(true)

  const filters = useServerFilters(servers)
  const [selecting, setSelecting] = useState(false)
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set())
  const [bulkBusy, setBulkBusy] = useState(false)

  const order = useServerOrder({ servers, hasServerPermission, onSaved: setServers, t })
  const { isReordering, displayUnits } = order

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
      const [res, groupRes] = await Promise.all([serverApi.list(), serverGroupApi.list()])
      setServers(res.data)
      setGroups(groupRes.data)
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

  // EN: Follow a group operation closely; otherwise the list changes slowly.
  // JA: グループの操作中は細かく更新し、それ以外はゆっくり更新する。
  const pollMs = groups.some((group) => group.run?.status === 'running') ? 2000 : 8000

  useEffect(() => { void load(false) }, [load])
  useEffect(() => {
    if (searchParams?.get('openImport') === '1') { setShowImport(true); router.replace('/servers') }
    else if (searchParams?.get('openCreate') === '1') { setShowCreate(true); router.replace('/servers') }
  }, [searchParams, router])

  useEffect(() => {
    void load(true)
    let timer = setInterval(() => { void load(true) }, pollMs)
    const onVis = () => {
      if (!isDocumentHidden()) {
        clearInterval(timer)
        void load(true)
        timer = setInterval(() => { void load(true) }, pollMs)
      }
    }
    document.addEventListener('visibilitychange', onVis)
    return () => { clearInterval(timer); document.removeEventListener('visibilitychange', onVis) }
  }, [load, pollMs])

  const { apply: applyFilters } = filters
  const visibleServers = useMemo(() => applyFilters(servers), [applyFilters, servers])
  const visibleUnits = useMemo(
    () => (isReordering ? displayUnits : toServerUnits(visibleServers)),
    [displayUnits, isReordering, visibleServers],
  )

  const selectedServers = useMemo(
    () => servers.filter((s) => selectedIds.has(s.id)),
    [servers, selectedIds],
  )
  const bulkAllowed = {
    start: selectedServers.some((s) => hasServerPermission(PERM.LIFECYCLE_START, s.id)),
    stop: selectedServers.some((s) => hasServerPermission(PERM.LIFECYCLE_STOP, s.id)),
    restart: selectedServers.some((s) => hasServerPermission(PERM.LIFECYCLE_RESTART, s.id)),
  }

  const toggleSelected = (serverId: string) => {
    setSelectedIds((current) => {
      const next = new Set(current)
      if (!next.delete(serverId)) next.add(serverId)
      return next
    })
  }

  const closeSelection = () => {
    setSelecting(false)
    setSelectedIds(new Set())
  }

  const handleBulkAction = async (action: BulkAction) => {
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

  const groupsChanged = () => {
    void load(false)
    void refreshServerList({ force: true })
  }

  const ghostCount = servers.filter((s) => s.status === 'lost').length

  return (
    <AppLayout requiredPermission="menu.servers.read" title={t('servers.title')} maxWidth="wide">
      <div className="mx-auto w-full max-w-[1440px] space-y-4">
        <ServerListHeader
          serverCount={servers.length}
          ghostCount={ghostCount}
          isReordering={isReordering}
          canReorder={order.canReorder}
          canGroup={servers.some((server) => hasServerPermission(PERM.SERVER_UPDATE, server.id))}
          canCreate={canCreate}
          savingOrder={order.saving}
          onRefresh={() => load(false)}
          onStartReorder={() => { closeSelection(); order.startReorder() }}
          onCancelReorder={order.cancelReorder}
          onSaveOrder={() => void order.saveOrder()}
          onOpenImport={() => setShowImport(true)}
          onOpenCreate={() => setShowCreate(true)}
          onOpenFilters={() => filters.toggle(true)}
          onOpenSelection={() => setSelecting(true)}
          onCreateGroup={() => setEditingGroup('new')}
        />

        {!loading && servers.length > 0 && !isReordering && filters.open && (
          <ServerFilterBar
            values={filters.values}
            tags={filters.allTags}
            active={filters.active}
            onChange={filters.update}
            onReset={filters.reset}
            onClose={() => filters.toggle(false)}
          />
        )}
        {!loading && !isReordering && selecting && (
          <ServerBulkBar
            visibleServers={visibleServers}
            selectedIds={selectedIds}
            allowed={bulkAllowed}
            busy={bulkBusy}
            onSelectAllVisible={() => setSelectedIds(new Set(visibleServers.map((s) => s.id)))}
            onClearSelection={() => setSelectedIds(new Set())}
            onRun={handleBulkAction}
            onClose={closeSelection}
          />
        )}

        {loading ? (
          <LoadingSpinner className="py-20" />
        ) : servers.length === 0 ? (
          <EmptyState
            pose="wave"
            title={t('servers.no_servers')}
            description={t('servers.no_servers_hint')}
            actions={canCreate && (
              <>
                <button type="button" onClick={() => setShowCreate(true)} className="btn-puffy min-h-12 px-6 text-base">{t('servers.create_btn')}</button>
                <button type="button" onClick={() => setShowImport(true)} className="btn-plain min-h-12 px-5 text-sm">{t('servers.import_existing')}</button>
              </>
            )}
          />
        ) : visibleUnits.length === 0 ? (
          <div className="card-puffy p-12 text-center text-sm font-bold text-gray-400">
            {t('servers.filter_no_match')}
          </div>
        ) : (
          <ServerUnitGrid
            units={visibleUnits}
            servers={servers}
            groups={groups}
            order={order}
            tasks={tasks}
            selectedIds={selectedIds}
            onToggleSelect={selecting ? toggleSelected : undefined}
            onTagClick={filters.toggleTag}
            onClone={setCloneTarget}
            onDelete={setDeleteTarget}
            onRefresh={() => load(true)}
            onEditGroup={setEditingGroup}
            onUngroup={setUngroupTarget}
          />
        )}
      </div>

      <AnimatePresence>
        {showCreate && <CreateServerModal onClose={() => setShowCreate(false)} onCreated={() => load(false)} />}
        {showImport && <ImportModal onClose={() => setShowImport(false)} onImported={() => load(false)} />}
        {deleteTarget && <ServerDeleteModal server={deleteTarget} onClose={() => setDeleteTarget(null)} onDeleted={() => load(false)} />}
        {editingGroup && (
          <ServerGroupDialog
            group={editingGroup === 'new' ? null : editingGroup}
            servers={servers}
            onClose={() => setEditingGroup(null)}
            onSaved={groupsChanged}
          />
        )}
        {ungroupTarget && <UngroupDialog group={ungroupTarget} onClose={() => setUngroupTarget(null)} onDone={groupsChanged} />}
        {cloneTarget && <ServerCloneModal sourceServer={cloneTarget} onClose={() => setCloneTarget(null)} />}
      </AnimatePresence>
    </AppLayout>
  )
}
