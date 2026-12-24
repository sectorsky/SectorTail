'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Exact build or loader version for server creation, with the address the files are downloaded from. The latest
 *     stable build is already selected, so these fields only matter to people who need a specific one.
 * JA: サーバー作成時のビルド・ローダーのバージョンと、ファイルの取得元。最新の安定版が選択済みのため、
 *     特定のビルドが必要な人だけが変更すればよい。
 */
import CreateServerModBedrockFields from '@/components/server/CreateServerModBedrockFields'
import DownloadUrlPreview, { type DownloadPreviewStatus } from '@/components/server/DownloadUrlPreview'
import type { useCreateServerVersions } from '@/components/server/useCreateServerVersions'
import { useI18n } from '@/contexts/I18nContext'
import type { ServerType } from '@/types'

interface Props {
  serverType: ServerType
  mcVersion: string
  verState: ReturnType<typeof useCreateServerVersions>
  inputClassName: string
  onPreviewStatusChange?: (status: DownloadPreviewStatus) => void
}

function activeBuild(serverType: ServerType, mcVersion: string, verState: Props['verState']) {
  switch (serverType) {
    case 'paper':
    case 'purpur':
    case 'folia':
      return verState[serverType].selectedBuild
    case 'velocity':
      return verState.proxy.velocity.selectedBuild
    case 'geyser_standalone':
      return verState.proxy.geyser.selectedBuild
    case 'bungeecord':
      return mcVersion || 'latest'
    default:
      return undefined
  }
}

export default function CreateServerBuildFields({ serverType, mcVersion, verState, inputClassName, onPreviewStatusChange }: Props) {
  const { t } = useI18n()
  const isPaper = serverType === 'paper'
  const isFolia = serverType === 'folia'
  const isPurpur = serverType === 'purpur'
  const version = serverType === 'neoforge' ? verState.neoforgeMcVersion || mcVersion : mcVersion

  return (
    <div className="space-y-3">
      <CreateServerModBedrockFields
        serverType={serverType}
        verState={verState}
        inputClassName={inputClassName}
      />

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

      <DownloadUrlPreview
        serverType={serverType}
        version={serverType === 'bedrock' ? '' : version}
        build={activeBuild(serverType, mcVersion, verState)}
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
