'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Actionable setup cards shown when EULA acceptance or server JAR runtime preparation is incomplete.
 * JA: EULA 未同意時およびサーバー JAR 未準備時に起動条件を案内するアクションカード群。
 */
import { motion } from 'framer-motion'
import { Check, CheckSquare, Download } from 'lucide-react'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'
import { isProxyServerType } from '@/lib/serverTypes'
import { cn } from '@/lib/utils'
import type { MinecraftServer } from '@/types'

interface ServerDetailNoticesProps {
  server: MinecraftServer
  eulaChecked: boolean
  setEulaChecked: (v: boolean) => void
  eulaAccepting: boolean
  downloading: boolean
  onAcceptEula: () => void
  onDownloadJar: () => void
  t: (key: string, params?: Record<string, string | number>) => string
}

/**
 * EN: Renders guided EULA agreement and missing JAR/runtime download cards cleanly above overview content.
 * JA: 初心者にも分かりやすく EULA 同意および実行ファイル取得へ誘導するカードを描画。
 */
export default function ServerDetailNotices({
  server,
  eulaChecked,
  setEulaChecked,
  eulaAccepting,
  downloading,
  onAcceptEula,
  onDownloadJar,
  t,
}: ServerDetailNoticesProps) {
  const isBedrock = server.server_type === 'bedrock'
  const isProxy = isProxyServerType(server.server_type)

  return (
    <>
      {!server.eula_accepted && !isProxy && (
        <div className="card-puffy border-2 border-pink-200 p-6 dark:border-pink-800/40">
          <h3 className="mb-3 flex items-center gap-2 text-lg font-extrabold text-gray-800 dark:text-white">
            <CheckSquare size={20} className="text-pink-400" />
            {t('server_detail.eula_title')}
          </h3>
          <p className="mb-4 text-sm text-gray-500 dark:text-gray-400">
            <a
              href="https://aka.ms/MinecraftEULA"
              target="_blank"
              rel="noopener noreferrer"
              className="mx-1 font-medium text-blue-500 underline"
            >
              Minecraft EULA
            </a>
          </p>
          <label className="group mb-4 flex cursor-pointer items-start gap-3">
            <input
              type="checkbox"
              checked={eulaChecked}
              onChange={e => setEulaChecked(e.target.checked)}
              className="sr-only"
            />
            <div
              className={cn(
                'mt-0.5 flex h-6 w-6 items-center justify-center rounded-lg border-2 shadow-btn',
                eulaChecked
                  ? 'border-transparent bg-gradient-to-br from-pastel-blue to-pastel-pink'
                  : 'border-gray-300 bg-white group-hover:border-pink-300 dark:border-dream-border dark:bg-dream-surface',
              )}
            >
              {eulaChecked && <Check size={14} className="text-white" strokeWidth={3} />}
            </div>
            <span className="text-sm font-medium text-gray-700 dark:text-gray-200">
              {t('server_detail.eula_agree_label')}
            </span>
          </label>
          <motion.button
            type="button"
            whileHover={{ scale: eulaChecked ? 1.03 : 1 }}
            whileTap={{ scale: eulaChecked ? 0.97 : 1 }}
            disabled={!eulaChecked || eulaAccepting}
            onClick={onAcceptEula}
            className="btn-puffy flex items-center gap-2 px-6 py-2.5 text-sm font-extrabold text-gray-700 disabled:cursor-not-allowed disabled:opacity-40"
          >
            <CheckSquare size={16} />
            {eulaAccepting ? t('server_detail.eula_accepting') : t('server_detail.eula_btn')}
          </motion.button>
        </div>
      )}

      {!server.jar_ready && (
        <div className="card-puffy flex flex-wrap items-center gap-4 border-2 border-amber-200 p-5 dark:border-amber-800/40">
          <div className="flex-1 min-w-[200px]">
            <p className="flex items-center gap-2 text-sm font-extrabold text-gray-800 dark:text-white">
              <YumekawaIcon name="package" tone="yellow" size={18} />
              {isBedrock ? t('server_detail.jar_missing_bedrock') : t('server_detail.jar_missing_java')}
            </p>
            <p className="mt-0.5 text-xs text-gray-500 dark:text-gray-400">
              {isBedrock ? t('server_detail.jar_desc_bedrock') : t('server_detail.jar_desc_java')}
            </p>
          </div>
          <motion.button
            type="button"
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            disabled={downloading}
            onClick={onDownloadJar}
            className="btn-puffy flex items-center gap-2 px-4 py-2 text-sm font-bold text-gray-700 disabled:opacity-50"
          >
            <Download size={14} />
            {downloading ? t('server_detail.downloading') : t('server_detail.download_btn')}
          </motion.button>
        </div>
      )}
    </>
  )
}
