'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Lays out the server list: servers on their own as cards, and server groups as frames around their cards.
 * JA: サーバー一覧の配置。単独のサーバーはカードで、サーバーグループは枠で囲んで並べる。
 */
import { AnimatePresence } from 'framer-motion'
import { Boxes } from 'lucide-react'
import ServerCard from '@/components/server/ServerCard'
import SortableServerCardItem from '@/components/server/SortableServerCardItem'
import ServerGroupSection from '@/components/server/groups/ServerGroupSection'
import type { useServerOrder } from '@/hooks/useServerOrder'
import type { BgTask } from '@/hooks/useTaskPoller'
import type { ServerGroup } from '@/lib/api/serverGroups'
import type { ServerUnit } from '@/lib/serverGroups'
import type { MinecraftServer } from '@/types'

interface ServerUnitGridProps {
  units: ServerUnit<MinecraftServer>[]
  /** EN: Every server, so that a filtered group still reports its real totals. JA: 絞り込み中もグループ全体の数を示すための全サーバー。 */
  servers: MinecraftServer[]
  groups: ServerGroup[]
  order: ReturnType<typeof useServerOrder>
  tasks: BgTask[]
  selectedIds: Set<string>
  onToggleSelect?: (serverId: string) => void
  onTagClick: (tag: string) => void
  onClone: (server: MinecraftServer) => void
  onDelete: (server: MinecraftServer) => void
  onRefresh: () => void
  onEditGroup: (group: ServerGroup) => void
  onUngroup: (group: ServerGroup) => void
}

export default function ServerUnitGrid({
  units, servers, groups, order, tasks, selectedIds, onToggleSelect, onTagClick, onClone, onDelete, onRefresh, onEditGroup, onUngroup,
}: ServerUnitGridProps) {
  const card = (server: MinecraftServer) => (
    <ServerCard
      key={server.id}
      server={server}
      tasks={tasks.filter((task) => task.server_id === server.id)}
      selected={selectedIds.has(server.id)}
      onToggleSelect={onToggleSelect && (() => onToggleSelect(server.id))}
      onTagClick={onTagClick}
      onClone={() => onClone(server)}
      onDelete={() => onDelete(server)}
      onRefresh={onRefresh}
    />
  )

  const movable = (unit: ServerUnit<MinecraftServer>, index: number) => (
    <SortableServerCardItem
      key={unit.key}
      itemKey={unit.key}
      index={index}
      itemState={order.getItemState(unit.key)}
      isDragging={order.draggedId === unit.key}
      isDragOver={order.dragOverId === unit.key}
      disabled={order.saving}
      onMovePrev={order.movePrev}
      onMoveNext={order.moveNext}
      onDragStart={order.handleDragStart}
      onDragOver={order.handleDragOver}
      onDrop={order.handleDrop}
      onDragEnd={order.handleDragEnd}
    >
      {unit.group ? (
        <div className="card-puffy h-full space-y-3 p-5">
          <p className="flex items-center gap-2.5 text-lg font-extrabold text-gray-800 dark:text-white">
            <Boxes size={22} aria-hidden="true" className="shrink-0 text-blue-600 dark:text-dream-neon-blue" />
            <span className="min-w-0 break-words">{unit.group.name}</span>
          </p>
          <ol className="list-inside list-decimal space-y-1 text-sm font-medium text-gray-700 dark:text-gray-200">
            {unit.servers.map((server) => <li key={server.id} className="break-words">{server.display_name || server.name}</li>)}
          </ol>
        </div>
      ) : card(unit.servers[0])}
    </SortableServerCardItem>
  )

  const section = (unit: ServerUnit<MinecraftServer>, info: { id: string; name: string }) => {
    const group = groups.find((item) => item.id === info.id)
    return (
      <ServerGroupSection
        key={unit.key}
        name={info.name}
        servers={servers.filter((server) => server.group_id === info.id)}
        group={group}
        onChanged={onRefresh}
        onEdit={() => group && onEditGroup(group)}
        onUngroup={() => group && onUngroup(group)}
      >
        {unit.servers.map(card)}
      </ServerGroupSection>
    )
  }

  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2 2xl:grid-cols-3">
      <AnimatePresence>
        {units.map((unit, index) => (
          order.isReordering ? movable(unit, index) : unit.group ? section(unit, unit.group) : card(unit.servers[0])
        ))}
      </AnimatePresence>
    </div>
  )
}
