'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Additional configuration fields for Bedrock manual URLs, Forge, NeoForge, and Fabric loaders.
 * JA: 統合版の手動 URL 入力、Forge、NeoForge、および Fabric ローダー設定を追加描画するコンポーネント。
 */

import { RefreshCw } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'
import type { ServerType } from '@/types'
import type { useCreateServerVersions } from '@/components/server/useCreateServerVersions'

interface Props {
  serverType: ServerType
  verState: ReturnType<typeof useCreateServerVersions>
  inputClassName: string
}

export default function CreateServerModBedrockFields({
  serverType,
  verState,
  inputClassName,
}: Props) {
  const { t } = useI18n()

  if (serverType === 'bedrock' && verState.showBedrockManual) {
    return (
      <div className="relative overflow-hidden rounded-3xl p-4 space-y-3 border-2 border-pastel-pink/40 dark:border-dream-neon-pink/30 bg-gradient-to-br from-white/90 via-pastel-pink/10 to-pastel-blue/10 dark:from-dream-bg dark:via-dream-surface dark:to-dream-bg shadow-sm">
        {verState.bedrockFetchFailed && (
          <div className="flex items-start gap-2 px-3 py-2 rounded-2xl bg-red-50 dark:bg-red-900/20 border border-red-200/60 dark:border-red-700/40">
            <YumekawaIcon name="warning" tone="danger" size={16} className="mt-0.5" />
            <div>
              <p className="text-xs font-black text-red-600 dark:text-red-400">
                {t('servers.bedrock_fetch_failed')}
              </p>
              <p className="text-[10px] text-red-400 dark:text-red-500 mt-0.5">
                {t('servers.bedrock_fetch_retry')}
              </p>
            </div>
          </div>
        )}
        <div>
          <p className="font-black text-sm text-gray-800 dark:text-white">
            {t('servers.bedrock_manual_title')}
          </p>
          <p className="text-xs text-gray-400 dark:text-gray-500">{t('servers.bedrock_manual_hint')}</p>
        </div>
        <input
          type="url"
          value={verState.bedrockManualUrl}
          onChange={(e) => verState.setBedrockManualUrl(e.target.value)}
          placeholder={t('servers.bedrock_manual_placeholder')}
          className="w-full px-4 py-2.5 rounded-2xl border-2 font-mono text-xs font-semibold border-pastel-pink/50 dark:border-dream-neon-pink/30 bg-white dark:bg-dream-bg text-gray-700 dark:text-gray-100 focus:outline-none focus:border-pastel-pink"
        />
        <p className="text-[10px] text-gray-400 dark:text-gray-500 font-mono">
          {t('servers.bedrock_manual_example')}
        </p>
        <a
          href="https://www.minecraft.net/download/server/bedrock"
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1.5 text-xs font-bold text-pastel-pink dark:text-dream-neon-pink hover:underline"
        >
          <YumekawaIcon name="globe" tone="pink" size={14} />
          <span>{t('servers.bedrock_official_link')}</span>
        </a>
      </div>
    )
  }

  if (serverType === 'neoforge') {
    const list = verState.neoforgeMeta.by_mc_version[verState.neoforgeMcVersion] || []
    const visible = list.filter((v) => verState.showNeoforgeUnstable || v.stable)
    return (
      <div className="space-y-2 p-3 rounded-2xl bg-orange-50/40 dark:bg-orange-900/10 border-2 border-orange-300/40 dark:border-orange-700/30">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-black text-orange-500 dark:text-orange-300">
            {t('servers.neoforge_version')}
          </span>
          <label className="flex items-center gap-1 cursor-pointer">
            <input
              type="checkbox"
              checked={verState.showNeoforgeUnstable}
              onChange={(e) => verState.setShowNeoforgeUnstable(e.target.checked)}
              className="w-3 h-3 rounded accent-pastel-pink"
            />
            <span className="text-[10px] text-gray-400">{t('servers.show_unstable')}</span>
          </label>
        </div>
        {visible.length > 0 ? (
          <select
            value={verState.neoforgeVersion}
            onChange={(e) => verState.setNeoforgeVersion(e.target.value)}
            className={inputClassName}
          >
            {visible.map((v) => (
              <option key={v.version} value={v.version}>
                {v.version}
                {v.stable ? '' : ` (${t('servers.prerelease_label')})`}
                {v.version === verState.neoforgeMeta.latest_stable ? ` [${t('servers.forge_latest')}]` : ''}
              </option>
            ))}
          </select>
        ) : (
          <div className="px-3 py-2 rounded-xl bg-pastel-blue/10 dark:bg-dream-surface text-gray-400 text-sm">
            {verState.neoforgeLoading ? t('servers.version_loading') : t('servers.neoforge_hint')}
          </div>
        )}
      </div>
    )
  }

  if (serverType === 'forge') {
    return (
      <div>
        <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
          {t('servers.forge_version')}
        </label>
        {verState.forgeVersions.versions.length > 0 ? (
          <select
            value={verState.forgeVersion}
            onChange={(e) => verState.setForgeVersion(e.target.value)}
            className={inputClassName}
          >
            {verState.forgeVersions.versions.map((v) => (
              <option key={v} value={v}>
                {v}
                {v === verState.forgeVersions.recommended ? ` [${t('servers.forge_recommended')}]` : ''}
                {v === verState.forgeVersions.latest && v !== verState.forgeVersions.recommended
                  ? ` ${t('servers.forge_latest')}`
                  : ''}
              </option>
            ))}
          </select>
        ) : (
          <div className="px-3 py-2.5 rounded-xl bg-pastel-blue/10 dark:bg-dream-surface text-gray-400 text-sm">
            {verState.forgeLoading ? t('servers.version_loading') : t('servers.forge_hint')}
          </div>
        )}
      </div>
    )
  }

  if (serverType === 'fabric') {
    return (
      <div className="space-y-3 p-3 rounded-2xl bg-pastel-blue/5 dark:bg-dream-surface/40 border-2 border-pastel-blue/20 dark:border-dream-border">
        <div className="flex items-center gap-2">
          <span className="text-xs font-black text-pastel-blue uppercase tracking-wide">Fabric</span>
          {verState.fabricLoading && (
            <span className="text-xs text-gray-400 flex items-center gap-1">
              <RefreshCw size={10} className="animate-spin" /> {t('servers.version_loading')}
            </span>
          )}
        </div>
        <div>
          <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 flex items-center justify-between">
            <span>{t('servers.fabric_loader_version')}</span>
            <label className="flex items-center gap-1 cursor-pointer">
              <input
                type="checkbox"
                checked={verState.showFabricUnstable}
                onChange={(e) => verState.setShowFabricUnstable(e.target.checked)}
                className="w-3 h-3 rounded accent-pastel-pink"
              />
              <span className="text-[10px] text-gray-400 font-normal">{t('servers.show_unstable')}</span>
            </label>
          </label>
          {verState.fabricLoaders.length > 0 ? (
            <select
              value={verState.fabricLoaderVer}
              onChange={(e) => verState.setFabricLoaderVer(e.target.value)}
              className={inputClassName}
            >
              {verState.fabricLoaders
                .filter((l) => verState.showFabricUnstable || l.stable)
                .map((l) => (
                  <option key={l.version} value={l.version}>
                    {l.version}{l.stable ? '' : ` (${t('servers.unstable_label')})`}
                  </option>
                ))}
            </select>
          ) : (
            <div className="px-3 py-2.5 rounded-xl bg-pastel-blue/10 dark:bg-dream-surface text-gray-400 text-sm">
              {verState.fabricLoading ? t('servers.version_loading') : t('servers.fabric_loader_hint')}
            </div>
          )}
        </div>
        <div>
          <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
            {t('servers.fabric_installer_version')}
          </label>
          {verState.fabricInstallers.length > 0 ? (
            <select
              value={verState.fabricInstallerVer}
              onChange={(e) => verState.setFabricInstallerVer(e.target.value)}
              className={inputClassName}
            >
              {verState.fabricInstallers.map((i) => (
                <option key={i.version} value={i.version}>
                  {i.version}{i.stable ? '' : ` (${t('servers.unstable_label')})`}
                </option>
              ))}
            </select>
          ) : (
            <div className="px-3 py-2.5 rounded-xl bg-pastel-blue/10 dark:bg-dream-surface text-gray-400 text-sm">
              {verState.fabricLoading ? t('servers.version_loading') : t('servers.fabric_installer_hint')}
            </div>
          )}
        </div>
      </div>
    )
  }

  return null
}
