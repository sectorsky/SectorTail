'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Version and build fields for proxy and auxiliary servers during creation.
 * JA: サーバー新規作成時におけるプロキシおよび補助サーバー向けバージョン・ビルド選択フィールドコンポーネント。
 */

import { useI18n } from '@/contexts/I18nContext'
import type { ServerType } from '@/types'
import type { useCreateServerVersions } from '@/components/server/useCreateServerVersions'

interface Props {
  serverType: ServerType
  mcVersion: string
  onChangeMcVersion: (v: string) => void
  verState: ReturnType<typeof useCreateServerVersions>
  inputClassName: string
}

export default function CreateServerProxyFields({
  serverType,
  mcVersion,
  onChangeMcVersion,
  verState,
  inputClassName,
}: Props) {
  const { t } = useI18n()
  const { proxy } = verState

  const renderSelect = (
    list: string[],
    loading: boolean,
    hintKey: string,
    formatOption?: (item: string) => string,
  ) =>
    list.length > 0 ? (
      <select value={mcVersion} onChange={(e) => onChangeMcVersion(e.target.value)} className={inputClassName}>
        {list.map((v) => (
          <option key={v} value={v}>
            {formatOption ? formatOption(v) : v}
          </option>
        ))}
      </select>
    ) : (
      <div className="px-3 py-2.5 rounded-xl bg-pastel-blue/10 dark:bg-dream-surface text-gray-400 text-sm">
        {loading ? t('servers.version_loading') : t(hintKey)}
      </div>
    )

  if (serverType === 'velocity') {
    return (
      <div className="space-y-3">
        {renderSelect(proxy.velocity.versions, proxy.velocity.versionsLoading, 'servers.velocity_hint')}
        <div>
          <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
            {t('servers.velocity_build')}
          </label>
          {proxy.velocity.builds.length > 0 ? (
            <select
              value={proxy.velocity.selectedBuild}
              onChange={(e) => proxy.velocity.setSelectedBuild(e.target.value)}
              className={inputClassName}
            >
              {proxy.velocity.builds.map((b) => (
                <option key={b.build} value={String(b.build)}>
                  #{b.build}{b.promoted ? ` [${t('servers.paper_recommended')}]` : ''} [{b.channel}]
                </option>
              ))}
            </select>
          ) : (
            <div className="px-3 py-2.5 rounded-xl bg-pastel-blue/10 dark:bg-dream-surface text-gray-400 text-sm">
              {proxy.velocity.buildsLoading ? t('servers.version_loading') : t('servers.velocity_hint')}
            </div>
          )}
        </div>
      </div>
    )
  }

  if (serverType === 'bungeecord') {
    return (
      <div>
        {renderSelect(
          proxy.bungeecord.versions,
          proxy.bungeecord.versionsLoading,
          'servers.bungeecord_hint',
          (b) => (b === 'latest' ? t('servers.bungeecord_latest') : `#${b}`),
        )}
        <p className="text-[11px] text-gray-400 dark:text-gray-500 mt-1">{t('servers.bungeecord_hint')}</p>
      </div>
    )
  }

  if (serverType === 'geyser_standalone') {
    return (
      <div className="space-y-3">
        {renderSelect(proxy.geyser.versions, proxy.geyser.versionsLoading, 'servers.geyser_hint')}
        <div>
          <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
            {t('servers.geyser_build')}
          </label>
          {proxy.geyser.builds.length > 0 ? (
            <select
              value={proxy.geyser.selectedBuild}
              onChange={(e) => proxy.geyser.setSelectedBuild(e.target.value)}
              className={inputClassName}
            >
              {proxy.geyser.builds.map((b, idx) => (
                <option key={b} value={b}>
                  #{b}{idx === 0 ? ` [${t('servers.paper_recommended')}]` : ''}
                </option>
              ))}
            </select>
          ) : (
            <div className="px-3 py-2.5 rounded-xl bg-pastel-blue/10 dark:bg-dream-surface text-gray-400 text-sm">
              {proxy.geyser.buildsLoading ? t('servers.version_loading') : t('servers.geyser_hint')}
            </div>
          )}
        </div>
      </div>
    )
  }

  if (serverType === 'bedrock_connect') {
    return (
      <div>
        {renderSelect(proxy.bedrockConnect.versions, proxy.bedrockConnect.versionsLoading, 'servers.bedrock_connect_hint')}
        <p className="text-[11px] text-gray-400 dark:text-gray-500 mt-1">{t('servers.bedrock_connect_hint')}</p>
      </div>
    )
  }

  if (serverType === 'mc_xbox_broadcast') {
    return (
      <div>
        {renderSelect(proxy.mcXboxBroadcast.versions, proxy.mcXboxBroadcast.versionsLoading, 'servers.mc_xbox_broadcast_hint')}
        <p className="text-[11px] text-gray-400 dark:text-gray-500 mt-1">{t('servers.mc_xbox_broadcast_hint')}</p>
      </div>
    )
  }

  if (serverType === 'waterdogpe') {
    return (
      <div>
        {renderSelect(proxy.waterdogpe.versions, proxy.waterdogpe.versionsLoading, 'servers.waterdogpe_hint')}
        <p className="text-[11px] text-gray-400 dark:text-gray-500 mt-1">{t('servers.waterdogpe_hint')}</p>
      </div>
    )
  }

  if (serverType === 'viaproxy') {
    return (
      <div>
        {renderSelect(proxy.viaproxy.versions, proxy.viaproxy.versionsLoading, 'servers.viaproxy_hint')}
        <p className="text-[11px] text-gray-400 dark:text-gray-500 mt-1">{t('servers.viaproxy_hint')}</p>
      </div>
    )
  }

  return null
}
