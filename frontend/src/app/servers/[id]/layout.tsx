'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Layout wrapping every page under /servers/[id], except the full-screen editor.
 * JA: /servers/[id] 配下の画面を包むレイアウト。全画面表示のエディターは対象外とする。
 */
import type { ReactNode } from 'react'
import { useParams, useSelectedLayoutSegment } from 'next/navigation'
import ServerWorkspaceLayout from '@/components/server/workspace/ServerWorkspaceLayout'

export default function ServerLayout({ children }: { children: ReactNode }) {
  const { id } = useParams<{ id: string }>()
  const segment = useSelectedLayoutSegment()
  if (segment === 'edit') return children
  return <ServerWorkspaceLayout serverId={id}>{children}</ServerWorkspaceLayout>
}
