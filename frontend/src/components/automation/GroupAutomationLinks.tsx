'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Points from the automations of a server, or of SectorTail as a whole, to those of server groups. They are kept
 *     apart, so only their number is shown here.
 * JA: サーバーや SectorTail 全体のオートメーションの画面から、サーバーグループのオートメーションへ案内する。
 *     一覧には混ぜないため、ここには件数だけを表示する。
 */
import { useEffect, useState } from 'react'
import Link from 'next/link'
import { Boxes } from 'lucide-react'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { serverGroupApi, type ServerGroup } from '@/lib/api/serverGroups'

/** EN: Only the group of this server when given. JA: 指定した場合は、このサーバーが属するグループだけを示す。 */
export default function GroupAutomationLinks({ serverId }: { serverId?: string }) {
  const { t } = useI18n()
  const [groups, setGroups] = useState<ServerGroup[]>([])

  useEffect(() => {
    let active = true
    serverGroupApi.list().then((res) => { if (active) setGroups(res.data) }).catch(() => undefined)
    return () => { active = false }
  }, [])

  const shown = groups.filter((group) => group.automations && (!serverId || group.server_ids.includes(serverId)))
  if (shown.length === 0) return null
  return (
    <SectionCard title={t('automation.per_group_title')} icon={Boxes} description={t(serverId ? 'automation.per_group_hint_server' : 'automation.per_group_hint')}>
      <ul className="flex flex-wrap gap-2.5">
        {shown.map((group) => (
          <li key={group.id} className="min-w-0">
            <Link href={`/server-groups/${group.id}/automation`} className="btn-plain inline-flex min-h-11 max-w-full items-center gap-2 px-4 text-sm">
              <span className="truncate">{group.name}</span>
              <span className="shrink-0 text-gray-600 dark:text-gray-300">{t('automation.count', { count: group.automations!.total })}</span>
            </Link>
          </li>
        ))}
      </ul>
    </SectionCard>
  )
}
