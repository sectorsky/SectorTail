'use client'

/**
 * EN: Informative guidance card displayed when mods management is requested on proxy servers.
 * JA: プロキシサーバーでMOD管理画面が開かれた際に表示される案内誘導カードコンポーネント。
 */

import Link from 'next/link'
import { FolderOpen, Package } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  serverId: string
}

export default function ProxyModsNotice({ serverId }: Props) {
  const { t } = useI18n()

  return (
    <div className="card-puffy p-8 sm:p-12 text-center space-y-4">
      <div className="w-16 h-16 mx-auto rounded-3xl bg-pastel-blue/20 dark:bg-dream-surface flex items-center justify-center text-blue-600 dark:text-dream-neon-blue shadow-btn">
        <Package size={32} />
      </div>
      <h3 className="text-xl font-black text-gray-800 dark:text-white">
        {t('servers.mods_not_supported_proxy_title')}
      </h3>
      <p className="text-sm text-gray-500 dark:text-gray-400 max-w-md mx-auto">
        {t('servers.mods_not_supported_proxy_desc')}
      </p>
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
