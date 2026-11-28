'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Informative guidance card displayed when mods management is requested on unsupported proxies, Vanilla, or Bedrock servers.
 * JA: 非対応プロキシ、公式バニラ、または統合版サーバーで MOD 管理画面が開かれた際に案内を表示する誘導カードコンポーネント。
 */

import Link from 'next/link'
import { FolderOpen, Package } from 'lucide-react'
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
    <div className="card-puffy space-y-4 p-8 text-center sm:p-12">
      <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-3xl bg-pastel-blue/20 text-blue-600 shadow-btn dark:bg-dream-surface dark:text-dream-neon-blue">
        <Package size={32} />
      </div>
      <h3 className="text-xl font-black text-gray-800 dark:text-white">{t(titleKey)}</h3>
      <p className="mx-auto max-w-md text-sm text-gray-500 dark:text-gray-400">{t(descKey)}</p>
      <div className="pt-2">
        <Link
          href={`/servers/${serverId}/files`}
          className="btn-puffy inline-flex items-center gap-2 px-6 py-2.5 font-black text-gray-800 dark:text-gray-900"
        >
          <FolderOpen size={18} />
          <span>{t('servers.go_to_files')}</span>
        </Link>
      </div>
    </div>
  )
}
