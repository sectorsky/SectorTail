'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Informative guidance card displayed when mods management is requested on unsupported proxies, Vanilla, or Bedrock servers.
 * JA: 非対応プロキシ、公式バニラ、または統合版サーバーで MOD 管理画面が開かれた際に案内を表示する誘導カードコンポーネント。
 */

import Link from 'next/link'
import { FolderOpen } from 'lucide-react'
import EmptyState from '@/components/ui/EmptyState'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  serverId: string
  mode?: 'proxy' | 'vanilla' | 'bedrock'
}

export default function ProxyModsNotice({ serverId, mode = 'proxy' }: Props) {
  const { t } = useI18n()
  const titleKey =
    mode === 'vanilla'
      ? 'servers.mods_not_supported_vanilla_title'
      : mode === 'bedrock'
        ? 'servers.mods_not_supported_bedrock_title'
        : 'servers.mods_not_supported_proxy_title'
  const descKey =
    mode === 'vanilla'
      ? 'servers.mods_not_supported_vanilla_desc'
      : mode === 'bedrock'
        ? 'servers.mods_not_supported_bedrock_desc'
        : 'servers.mods_not_supported_proxy_desc'

  return (
    <EmptyState
      title={t(titleKey)}
      description={t(descKey)}
      actions={
        <Link href={`/servers/${serverId}/files`} className="btn-plain inline-flex min-h-11 items-center gap-2 px-6 text-sm">
          <FolderOpen size={18} aria-hidden="true" />
          {t('servers.go_to_files')}
        </Link>
      }
    />
  )
}
