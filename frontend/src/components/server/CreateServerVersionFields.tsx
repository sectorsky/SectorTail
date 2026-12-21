'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Version and build selection fields for server creation, integrating dynamic download URL preview.
 * JA: サーバー作成時のバージョン・ビルド選択 UI および動的ダウンロード URL プレビューを描画するコンポーネント。
 */

import { Link2, X } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'
import type { ServerType } from '@/types'
import { isProxyServerType } from '@/lib/serverTypes'
import DownloadUrlPreview, { type DownloadPreviewStatus } from '@/components/server/DownloadUrlPreview'
import CreateServerModBedrockFields from '@/components/server/CreateServerModBedrockFields'
import CreateServerProxyFields from '@/components/server/CreateServerProxyFields'
import type { useCreateServerVersions } from '@/components/server/useCreateServerVersions'

interface Props {
  serverType: ServerType
  mcVersion: string
  onChangeMcVersion: (v: string) => void
  verState: ReturnType<typeof useCreateServerVersions>
  inputClassName: string
  onPreviewStatusChange?: (status: DownloadPreviewStatus) => void
}

export default function CreateServerVersionFields({
  serverType,
  mcVersion,
  onChangeMcVersion,
  verState,
  inputClassName,
  onPreviewStatusChange,
}: Props) {
  const { t } = useI18n()
  const isBedrock = serverType === 'bedrock'
  const isNeoForge = serverType === 'neoforge'
  const isPaper = serverType === 'paper'
  const isPurpur = serverType === 'purpur'
  const isFolia = serverType === 'folia'
  const isYouer = serverType === 'youer'
  const isProxy = isProxyServerType(serverType)
  const canShowSnapshot = serverType === 'vanilla' || serverType === 'fabric'

  const primaryLabel = (() => {
    switch (serverType) {
      case 'velocity':
        return t('servers.velocity_version')
      case 'bungeecord':
        return t('servers.bungeecord_build')
      case 'geyser_standalone':
        return t('servers.geyser_version')
      case 'bedrock_connect':
        return t('servers.bedrock_connect_version')
      case 'mc_xbox_broadcast':
        return t('servers.mc_xbox_broadcast_version')
      case 'waterdogpe':
        return t('servers.waterdogpe_version')
      case 'viaproxy':
        return t('servers.viaproxy_version')
      default:
        return t('servers.mc_version')
    }
  })()

  const activeBuild = (() => {
    if (isPaper) return verState.paper.selectedBuild
    if (isPurpur) return verState.purpur.selectedBuild
    if (isFolia) return verState.folia.selectedBuild
    if (serverType === 'velocity') return verState.proxy.velocity.selectedBuild
    if (serverType === 'geyser_standalone') return verState.proxy.geyser.selectedBuild
    if (serverType === 'bungeecord') return mcVersion || 'latest'
    return undefined
  })()

  const previewVersion = isNeoForge ? verState.neoforgeMcVersion || mcVersion : mcVersion

  const renderSimpleVersionSelect = (
    list: string[],
    loading: boolean,
    hintKey: string,
  ) =>
    list.length > 0 ? (
      <select value={mcVersion} onChange={(e) => onChangeMcVersion(e.target.value)} className={inputClassName}>
        {list.map((v) => (
          <option key={v} value={v}>
            {v}
          </option>
        ))}
      </select>
    ) : (
      <div className="px-3 py-2.5 rounded-xl bg-pastel-blue/10 dark:bg-dream-surface text-gray-400 text-sm">
        {loading ? t('servers.version_loading') : t(hintKey)}
      </div>
    )

  return (
    <div className="space-y-3">
      <div>
        <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
          <span className="flex items-center justify-between gap-2">
            <span>
              {primaryLabel}
              {verState.isAnyVersionLoading && (
                <span className="text-gray-400 dark:text-gray-500 ml-1">{t('servers.version_loading')}</span>
              )}
              {isBedrock && <span className="text-blue-400 ml-1">{t('servers.bedrock_auto')}</span>}
            </span>
            {canShowSnapshot && (
              <label className="flex items-center gap-1 cursor-pointer">
                <input
                  type="checkbox"
                  checked={verState.showSnapshot}
                  onChange={(e) => verState.setShowSnapshot(e.target.checked)}
                  className="w-3 h-3 rounded accent-pastel-pink"
                />
                <span className="text-[10px] text-gray-400 font-normal">{t('servers.show_snapshot')}</span>
              </label>
            )}
          </span>
        </label>

        {isBedrock ? (
          <div className="space-y-2">
            <div className="flex items-center gap-2">
              {(['stable', 'preview'] as const).map((ch) => (
                <button
                  key={ch}
                  type="button"
                  onClick={() => {
                    verState.setBedrockChannel(ch)
                    verState.setBedrockManualUrl('')
                    verState.setShowBedrockManual(false)
                  }}
                  className={[
                    'px-3 py-1 rounded-xl text-[11px] font-black transition-all border',
                    verState.bedrockChannel === ch && !verState.showBedrockManual
                      ? 'bg-gradient-to-r from-pastel-blue/40 to-pastel-pink/30 border-pastel-blue text-gray-800 dark:from-dream-neon-blue/30 dark:to-dream-neon-pink/30 dark:border-dream-neon-blue dark:text-white shadow-sm'
                      : 'bg-white/80 dark:bg-dream-surface border-pastel-blue/25 dark:border-dream-border text-gray-500 dark:text-gray-300 hover:bg-pastel-blue/10',
                  ].join(' ')}
                >
                  {ch === 'stable' ? t('servers.bedrock_channel_stable') : t('servers.bedrock_channel_preview')}
                </button>
              ))}
            </div>
            <div className="h-10 px-3 rounded-2xl border-2 border-pastel-blue/30 bg-pastel-blue/10 dark:bg-dream-surface/60 dark:border-dream-border flex items-center justify-between gap-2 shadow-sm overflow-hidden">
              <div className="flex items-center gap-1.5 min-w-0 flex-1 overflow-hidden">
                <YumekawaIcon name="package" tone="blue" size={15} />
                <span className="text-gray-600 dark:text-gray-300 text-xs font-semibold truncate">
                  {verState.bedrockLatestVersion
                    ? t('servers.bedrock_resolved_version', { version: verState.bedrockLatestVersion })
                    : t('servers.bedrock_auto_download')}
                </span>
                {verState.bedrockFetchFailed && (
                  <YumekawaIcon name="warning" tone="danger" size={14} />
                )}
              </div>
              <button
                type="button"
                onClick={() => {
                  verState.setShowBedrockManual((v) => !v)
                  verState.setBedrockFetchFailed(false)
                }}
                className={[
                  'flex items-center gap-1 text-[11px] font-black px-2.5 py-1 rounded-xl flex-shrink-0 transition-all',
                  verState.showBedrockManual
                    ? 'bg-gray-100 dark:bg-dream-bg text-gray-600 dark:text-gray-300 shadow-inner'
                    : verState.bedrockFetchFailed
                      ? 'bg-gradient-to-r from-red-400/80 to-pastel-pink text-white shadow-btn animate-pulse'
                      : 'bg-gradient-to-r from-pastel-pink/90 to-pastel-blue/90 dark:from-dream-neon-pink dark:to-dream-neon-blue text-gray-800 shadow-btn hover:shadow-puffy-pink',
                ].join(' ')}
              >
                {verState.showBedrockManual ? <X size={12} /> : <Link2 size={12} />}
                <span>
                  {verState.showBedrockManual
                    ? t('servers.bedrock_hide_manual')
                    : verState.bedrockFetchFailed
                      ? t('servers.bedrock_fetch_failed_short')
                      : t('servers.bedrock_use_manual')}
                </span>
              </button>
            </div>
          </div>
        ) : isProxy ? (
          <CreateServerProxyFields
            serverType={serverType}
            mcVersion={mcVersion}
            onChangeMcVersion={onChangeMcVersion}
            verState={verState}
            inputClassName={inputClassName}
          />
        ) : isPaper ? (
          renderSimpleVersionSelect(verState.paper.versions, verState.paper.versionsLoading, 'servers.paper_hint')
        ) : isPurpur ? (
          renderSimpleVersionSelect(verState.purpur.versions, verState.purpur.versionsLoading, 'servers.purpur_hint')
        ) : isFolia ? (
          renderSimpleVersionSelect(verState.folia.versions, verState.folia.versionsLoading, 'servers.folia_hint')
        ) : isYouer ? (
          renderSimpleVersionSelect(verState.youer.versions, verState.youer.versionsLoading, 'servers.youer_hint')
        ) : isNeoForge ? (
          verState.neoforgeMeta.mc_versions.length > 0 ? (
            <select
              value={verState.neoforgeMcVersion}
              onChange={(e) => verState.setNeoforgeMcVersion(e.target.value)}
              className={inputClassName}
            >
              {verState.neoforgeMeta.mc_versions.map((v) => (
                <option key={v} value={v}>{v}</option>
              ))}
            </select>
          ) : (
            <div className="px-3 py-2.5 rounded-xl bg-pastel-blue/10 dark:bg-dream-surface text-gray-400 text-sm">
              {verState.neoforgeLoading ? t('servers.version_loading') : t('servers.neoforge_hint')}
            </div>
          )
        ) : verState.mcVersions.length > 0 ? (
          <select value={mcVersion} onChange={(e) => onChangeMcVersion(e.target.value)} className={inputClassName}>
            {verState.mcVersions.map((v) => (
              <option key={v} value={v}>{v}</option>
            ))}
          </select>
        ) : (
          <input value={mcVersion} onChange={(e) => onChangeMcVersion(e.target.value)} placeholder="1.21.11" className={inputClassName} />
        )}
      </div>

      <CreateServerModBedrockFields
        serverType={serverType}
        verState={verState}
        inputClassName={inputClassName}
      />

      {/* Paper / Folia ビルド選択 */}
      {(isPaper || isFolia) && (() => {
        const pair = isPaper ? verState.paper : verState.folia
        const labelKey = isPaper ? 'servers.paper_build' : 'servers.folia_build'
        const hintKey = isPaper ? 'servers.paper_hint' : 'servers.folia_hint'
        return (
          <div>
            <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">{t(labelKey)}</label>
            {pair.builds.length > 0 ? (
              <select value={pair.selectedBuild} onChange={(e) => pair.setSelectedBuild(e.target.value)} className={inputClassName}>
                {pair.builds.map((b) => (
                  <option key={b.build} value={String(b.build)}>
                    #{b.build}{b.promoted ? ` [${t('servers.paper_recommended')}]` : ''} [{b.channel}]
                  </option>
                ))}
              </select>
            ) : (
              <div className="px-3 py-2.5 rounded-xl bg-pastel-blue/10 dark:bg-dream-surface text-gray-400 text-sm">
                {pair.buildsLoading ? t('servers.version_loading') : t(hintKey)}
              </div>
            )}
          </div>
        )
      })()}

      {isPurpur && (
        <div>
          <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">{t('servers.purpur_build')}</label>
          {verState.purpur.builds.length > 0 ? (
            <select value={verState.purpur.selectedBuild} onChange={(e) => verState.purpur.setSelectedBuild(e.target.value)} className={inputClassName}>
              {verState.purpur.builds.map((b, idx) => (
                <option key={b} value={b}>#{b}{idx === 0 ? ` [${t('servers.paper_recommended')}]` : ''}</option>
              ))}
            </select>
          ) : (
            <div className="px-3 py-2.5 rounded-xl bg-pastel-blue/10 dark:bg-dream-surface text-gray-400 text-sm">
              {verState.purpur.buildsLoading ? t('servers.version_loading') : t('servers.purpur_hint')}
            </div>
          )}
        </div>
      )}

      {/* サーバーアプリケーション共通のダウンロード URL プレビュー */}
      <DownloadUrlPreview
        serverType={serverType}
        version={isBedrock ? '' : previewVersion}
        build={activeBuild}
        forgeVersion={verState.forgeVersion}
        neoforgeVersion={verState.neoforgeVersion}
        fabricLoaderVersion={verState.fabricLoaderVer}
        fabricInstallerVersion={verState.fabricInstallerVer}
        bedrockManualUrl={verState.bedrockManualUrl}
        bedrockChannel={verState.bedrockChannel}
        parentLoading={verState.isAnyVersionLoading}
        onStatusChange={onPreviewStatusChange}
      />
    </div>
  )
}
