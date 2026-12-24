'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Basics of a server: what it is, its name, message, and port, followed by the icon and tags that save on their own.
 * JA: サーバーの基本設定。種類、名前、説明文、ポートに続けて、その場で保存されるアイコンとタグを置く。
 */
import Link from 'next/link'
import { AlertTriangle, FolderOpen, Settings } from 'lucide-react'
import MotdField from '@/components/server/MotdField'
import ServerIconUploaderCard from '@/components/server/ServerIconUploaderCard'
import ServerTagManager from '@/components/server/ServerTagManager'
import { AdvancedSettings, Setting } from '@/components/server/settings/SettingFocus'
import ServerSettingsSectionDivider from '@/components/server/settings/ServerSettingsSectionDivider'
import ServerSettingsTabFooter from '@/components/server/settings/ServerSettingsTabFooter'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { getDefaultServerIcon } from '@/lib/serverIcon'
import type { ServerSettingsForm } from '@/lib/serverSettings'
import { isProxyServerType } from '@/lib/serverTypes'
import type { MinecraftServer } from '@/types'

interface Props {
  server: MinecraftServer
  form: ServerSettingsForm
  savedServerType: string
  conflictingPortServerNames: string[]
  hasCustomIcon: boolean
  canUpdateServer: boolean
  canWriteSettings: boolean
  isDirty: boolean
  saving: boolean
  onChangeForm: (patch: Partial<ServerSettingsForm>) => void
  onSave: () => void
  onDiscard: () => void
  onNavigateToMaintenance: () => void
  onIconChanged: (hasCustom: boolean) => void
}

export default function ServerGeneralSettingsTab({
  server, form, savedServerType, conflictingPortServerNames, hasCustomIcon, canUpdateServer, canWriteSettings,
  isDirty, saving, onChangeForm, onSave, onDiscard, onNavigateToMaintenance, onIconChanged,
}: Props) {
  const { t } = useI18n()
  const isBedrock = savedServerType === 'bedrock'
  const isProxy = isProxyServerType(savedServerType)
  const appLabel = t(`server.type.${savedServerType}`)
  const version = isBedrock ? server.bedrock_version || server.mc_version : server.mc_version
  const secondaryPortLabel = t(isBedrock ? 'server_settings.port_ipv6' : 'server_settings.query_port')

  return (
    <div className="space-y-6">
      {/* EN: The sticky save bar belongs to this block only. JA: 追従する保存ボタンの範囲を、このまとまりだけに限定する。 */}
      <div className="space-y-6">
        <SectionCard title={t('server_settings.basic_title')} icon={Settings}>
          <div className="flex flex-wrap items-center gap-3 rounded-3xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
            <img src={getDefaultServerIcon(savedServerType)} alt="" width={40} height={40} className="h-10 w-10 shrink-0 rounded-xl object-contain" />
            <div className="min-w-0 flex-1 basis-48">
              <p className="text-base font-extrabold text-gray-800 dark:text-white">{appLabel} {version}</p>
              <p className="text-sm text-gray-600 dark:text-gray-300">{t(`server.description.${savedServerType}`)}</p>
            </div>
            <button type="button" onClick={onNavigateToMaintenance} className="btn-plain min-h-11 px-4 text-sm">{t('server_settings.application_manage_in_maintenance_btn')}</button>
          </div>

          <Setting id="display_name">
            <Field label={t('server_settings.display_name')} hint={t('server_settings.display_name_hint')}>
              <input value={form.display_name} onChange={(e) => onChangeForm({ display_name: e.target.value })} disabled={!canUpdateServer} className={INPUT_CLASS} />
            </Field>
          </Setting>
          {isProxy ? (
            <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-gray-600 dark:text-gray-300">
              {t('servers.settings_proxy_config_notice')}
              <Link href={`/servers/${server.id}/files`} className="inline-flex min-h-10 items-center gap-1.5 font-bold text-blue-600 hover:underline dark:text-dream-neon-blue"><FolderOpen size={17} aria-hidden="true" /> {t('servers.go_to_files')}</Link>
            </p>
          ) : (
            <Setting id="motd">
              <MotdField serverType={savedServerType} mcVersion={server.mc_version} value={form.motd} onChange={(motd) => onChangeForm({ motd })} inputClassName={INPUT_CLASS} />
            </Setting>
          )}
          <Setting id="port">
            <Field className="max-w-sm" label={t(isBedrock ? 'server_settings.port_ipv4' : 'server_settings.port')} hint={t('server_settings.port_hint')}>
              <input type="number" min={1} max={65535} value={form.port} onChange={(e) => onChangeForm({ port: e.target.value })} disabled={!canUpdateServer} className={INPUT_CLASS} />
            </Field>
          </Setting>
          {conflictingPortServerNames.length > 0 && (
            <p className="flex items-start gap-2 rounded-2xl bg-amber-50 px-4 py-3 text-sm font-semibold text-amber-800 dark:bg-amber-500/10 dark:text-amber-200">
              <AlertTriangle size={18} aria-hidden="true" className="mt-0.5 shrink-0" />
              {t('server_settings.port_duplicate_warning', { port: String(form.port || '').trim(), names: conflictingPortServerNames.join(', ') })}
            </p>
          )}
          {!isProxy && (
            <AdvancedSettings ids={['port_secondary']} contents={[secondaryPortLabel]}>
              <Setting id="port_secondary">
                <Field className="max-w-sm" label={secondaryPortLabel} hint={t(isBedrock ? 'server_settings.port_ipv6_hint' : 'server_settings.query_port_hint')}>
                  <input type="number" min={1} max={65535} value={form.port_secondary} onChange={(e) => onChangeForm({ port_secondary: e.target.value })} disabled={!canUpdateServer} placeholder={t('server_settings.port_auto_placeholder')} className={INPUT_CLASS} />
                </Field>
              </Setting>
            </AdvancedSettings>
          )}
        </SectionCard>
        <ServerSettingsTabFooter isDirty={isDirty} saving={saving} canSave={canUpdateServer} saveLabel={t('server_settings.save_changes_btn')} onSave={onSave} onDiscard={onDiscard} />
      </div>

      <ServerSettingsSectionDivider title={t('server_settings.immediate_tools_section_title')} subtitle={t('server_settings.immediate_tools_section_desc')} />
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <Setting id="icon">
          <ServerIconUploaderCard serverId={server.id} serverType={savedServerType} hasCustomIcon={hasCustomIcon} canWriteSettings={canWriteSettings} onIconChanged={onIconChanged} />
        </Setting>
        <Setting id="tags">
          <ServerTagManager serverId={server.id} autoTags={[...new Set([server.server_type, server.status].filter(Boolean).map(String))]} />
        </Setting>
      </div>
    </div>
  )
}
