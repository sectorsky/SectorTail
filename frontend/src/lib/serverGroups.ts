// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Puts servers of one group next to each other, at the place of the first of them, in starting order.
 * JA: 同じグループのサーバーを、先頭のサーバーの位置に、起動する順でまとめる。
 */
import { getCategoryByServerType } from '@/lib/serverTypes'
import type { ServerType } from '@/types'

export interface GroupableServer {
  id: string
  group_id?: string | null
  group_name?: string
  group_position?: number
}

/** EN: One server on its own, or a group of servers. JA: 単独のサーバー、またはサーバーグループ。 */
export interface ServerUnit<S extends GroupableServer> {
  key: string
  group: { id: string; name: string } | null
  servers: S[]
}

export function toServerUnits<S extends GroupableServer>(servers: readonly S[]): ServerUnit<S>[] {
  const units = new Map<string, ServerUnit<S>>()
  for (const server of servers) {
    const key = server.group_id ? `group:${server.group_id}` : server.id
    const unit = units.get(key)
    if (unit) unit.servers.push(server)
    else units.set(key, { key, group: server.group_id ? { id: server.group_id, name: server.group_name ?? '' } : null, servers: [server] })
  }
  for (const unit of units.values()) unit.servers.sort((a, b) => (a.group_position ?? 0) - (b.group_position ?? 0))
  return [...units.values()]
}

/** EN: Companions that only make sense once a server is there to connect to. JA: 接続先のサーバーがあって初めて役に立つ補助。 */
const startRank = (type: ServerType): number => {
  const category = getCategoryByServerType(type)
  return category === 'crossplay' ? 2 : category === 'proxy' ? 1 : 0
}

/** EN: Suggested starting order: game servers, then proxies, then companions. JA: 起動順の提案。ゲームサーバー、プロキシ、補助の順。 */
export function suggestStartOrder<S extends { server_type: ServerType }>(servers: readonly S[]): S[] {
  return [...servers].sort((a, b) => startRank(a.server_type) - startRank(b.server_type))
}
