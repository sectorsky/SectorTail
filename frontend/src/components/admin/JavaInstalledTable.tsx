'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Installed Java runtimes table rendering paths, architecture metadata, clickable server links, and delete controls.
 * JA: インストール済み Java パス、アーキテクチャ、利用サーバーへのリンクバッジ、および削除ボタンを表示するテーブル。
 */

import Link from 'next/link'
import { RefreshCw, Terminal, Trash2 } from 'lucide-react'

import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import type { JavaRuntime, SystemInfo } from '@/hooks/useJavaManager'

interface JavaInstalledTableProps {
  javas: JavaRuntime[]
  loading: boolean
  isTermux: boolean
  systemInfo: SystemInfo | null
  deletingVersion: string | null
  onRequestDelete: (item: JavaRuntime) => void
}

/**
 * EN: Render installed Java runtimes table with scoped clickable server usage badges.
 * JA: 権限範囲内のサーバー遷移バッジを含むインストール済み Java 一覧テーブルを描画する。
 */
export default function JavaInstalledTable({
  javas,
  loading,
  isTermux,
  systemInfo,
  deletingVersion,
  onRequestDelete,
}: JavaInstalledTableProps) {
  const { t } = useI18n()

  return (
    <section className="card-puffy p-6">
      <div className="mb-4 flex items-center gap-2">
        <Terminal size={21} className="text-pastel-blue" />
        <h2 className="text-xl font-black text-gray-800 dark:text-white">{t('java.installed.title')}</h2>
      </div>
      {loading ? (
        <div className="flex justify-center py-8">
          <LoadingSpinner size="sm" />
        </div>
      ) : javas.length === 0 ? (
        <div className="rounded-2xl bg-pastel-blue/10 px-4 py-5 text-center text-sm text-gray-500 dark:text-gray-400">
          {t('java.installed.empty')}
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-sm">
            <thead>
              <tr className="border-b-2 border-pastel-blue/20 text-left text-xs font-black text-gray-500 dark:text-gray-300">
                <th className="whitespace-nowrap px-3 py-2">{t('java.column.major')}</th>
                <th className="w-1/3 whitespace-nowrap px-3 py-2">{t('java.column.path')}</th>
                <th className="whitespace-nowrap px-3 py-2">{t('java.column.vendor')}</th>
                <th className="whitespace-nowrap px-3 py-2">{t('java.column.arch')}</th>
                <th className="whitespace-nowrap px-3 py-2">{t('java.column.platform')}</th>
                <th className="whitespace-nowrap px-3 py-2">{t('java.column.servers')}</th>
                <th className="whitespace-nowrap px-3 py-2 text-right">{t('java.column.actions')}</th>
              </tr>
            </thead>
            <tbody>
              {javas.map((item, index) => {
                const srvList = item.servers || []
                return (
                  <tr key={`${item.version ?? 'java'}-${index}`} className="border-b border-pastel-blue/10 dark:border-dream-border/50">
                    <td className="px-3 py-3 font-bold text-gray-700 dark:text-white">
                      {item.version ?? t('common.unknown')}
                    </td>
                    <td className="max-w-[280px] px-3 font-mono text-xs text-gray-500 dark:text-gray-400 lg:max-w-[340px] xl:max-w-[460px] 2xl:max-w-[560px]" title={item.path ?? undefined}>
                      <div className="custom-scrollbar overflow-x-auto whitespace-nowrap py-3">
                        {item.path ?? t('common.unknown')}
                      </div>
                    </td>
                    <td className="px-3 py-3 text-gray-500 dark:text-gray-400">{item.vendor ?? t('common.unknown')}</td>
                    <td className="px-3 py-3 text-gray-500 dark:text-gray-400">{item.arch ?? t('common.unknown')}</td>
                    <td className="px-3 py-3 text-gray-500 dark:text-gray-400">
                      {isTermux ? t('java.platform.termux') : (systemInfo?.os ?? t('common.unknown'))}
                    </td>
                    <td className="px-3 py-3">
                      <div className="flex flex-wrap items-center gap-1">
                        <span
                          className={`inline-flex items-center justify-center rounded-full px-2 py-0.5 text-xs font-bold ${
                            (item.server_count ?? 0) > 0
                              ? 'bg-pastel-blue/25 text-blue-700 dark:bg-pastel-blue/30 dark:text-dream-neon-blue'
                              : 'bg-gray-100 text-gray-400 dark:bg-dream-border dark:text-gray-400'
                          }`}
                        >
                          {item.server_count ?? 0}
                        </span>
                        {srvList.slice(0, 3).map((srv) => (
                          <Link
                            key={srv.id}
                            href={`/servers/${srv.id}/settings`}
                            className="max-w-[110px] truncate rounded-xl border border-pastel-blue/30 bg-white/80 px-2 py-0.5 text-[11px] font-bold text-gray-700 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200 dark:hover:bg-dream-bg xl:max-w-[150px]"
                            title={srv.name}
                          >
                            {srv.name}
                          </Link>
                        ))}
                        {srvList.length > 3 && (
                          <span className="text-[11px] font-bold text-gray-400">+{srvList.length - 3}</span>
                        )}
                      </div>
                    </td>
                    <td className="px-3 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => onRequestDelete(item)}
                        disabled={deletingVersion === item.version || (item.server_count ?? 0) > 0}
                        title={
                          (item.server_count ?? 0) > 0
                            ? t('java.delete.in_use', { count: item.server_count ?? 0 })
                            : t('java.action.delete')
                        }
                        className="btn-puffy inline-flex items-center gap-1 px-2.5 py-1 text-xs font-bold text-red-500 hover:text-red-600 disabled:opacity-40 dark:text-red-400"
                      >
                        {deletingVersion === item.version ? (
                          <RefreshCw size={12} className="animate-spin" />
                        ) : (
                          <Trash2 size={12} />
                        )}
                        <span>{t('java.action.delete')}</span>
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
