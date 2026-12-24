'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One server group (/server-groups/[groupId]): its servers in starting order, and everything done to all of them.
 * JA: サーバーグループの画面 (/server-groups/[groupId])。起動する順のサーバーと、まとめて行う操作を表示する。
 */
import { useState } from 'react'
import { useRouter } from 'next/navigation'
import ServerCard from '@/components/server/ServerCard'
import ServerGroupDialog from '@/components/server/groups/ServerGroupDialog'
import ServerGroupPage from '@/components/server/groups/ServerGroupPage'
import ServerGroupSection from '@/components/server/groups/ServerGroupSection'
import UngroupDialog from '@/components/server/groups/UngroupDialog'
import { useTaskPoller } from '@/hooks/useTaskPoller'
import { refreshServerList } from '@/lib/serverListStore'

export default function ServerGroupMembersPage() {
  const router = useRouter()
  const { tasks } = useTaskPoller()
  const [dialog, setDialog] = useState<'edit' | 'ungroup' | null>(null)

  return (
    <ServerGroupPage tab="members">
      {({ group, servers, everyServer, reload }) => {
        const changed = () => {
          void reload()
          void refreshServerList({ force: true })
        }
        return (
          <>
            <ServerGroupSection name={group.name} servers={servers} group={group} onChanged={changed} onEdit={() => setDialog('edit')} onUngroup={() => setDialog('ungroup')}>
              {servers.map((server) => (
                <ServerCard key={server.id} server={server} tasks={tasks.filter((task) => task.server_id === server.id)} onRefresh={changed} />
              ))}
            </ServerGroupSection>
            {dialog === 'edit' && <ServerGroupDialog group={group} servers={everyServer} onClose={() => setDialog(null)} onSaved={changed} />}
            {dialog === 'ungroup' && (
              <UngroupDialog
                group={group}
                onClose={() => setDialog(null)}
                onDone={() => {
                  void refreshServerList({ force: true })
                  router.replace('/servers')
                }}
              />
            )}
          </>
        )
      }}
    </ServerGroupPage>
  )
}
