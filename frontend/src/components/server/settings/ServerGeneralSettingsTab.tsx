'use client'

/**
 * EN: General & Appearance settings tab showing read-only application identity, MOTD/ports form, and instant icon/tag tools.
 * JA: 基本・外観タブ。読み取り専用の種別・アプリケーション表示、表示名・MOTD・ポート設定、およびアイコン・タグ管理を扱う。
 */

import Link from 'next/link'
import { AlertTriangle, ArrowRight, FolderOpen, Zap } from 'lucide-react'
import MotdField from '@/components/server/MotdField'
import ServerIconUploaderCard from '@/components/server/ServerIconUploaderCard'
import ServerTagManager from '@/components/server/ServerTagManager'
import ServerSettingsSectionDivider from '@/components/server/settings/ServerSettingsSectionDivider'
import ServerSettingsTabFooter from '@/components/server/settings/ServerSettingsTabFooter'
import { useI18n } from '@/contexts/I18nContext'
import { getDefaultServerIcon } from '@/lib/serverIcon'
import { ServerSettingsForm, SETTINGS_INPUT_CLS } from '@/lib/serverSettings'
import { getCategoryByServerType, isProxyServerType } from '@/lib/serverTypes'
import { cn, SERVER_TYPE_COLORS } from '@/lib/utils'
import { MinecraftServer } from '@/types'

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
  server,
  form,
  savedServerType,
  conflictingPortServerNames,
  hasCustomIcon,
  canUpdateServer,
  canWriteSettings,
  isDirty,
  saving,
  onChangeForm,
  onSave,
  onDiscard,
  onNavigateToMaintenance,
  onIconChanged,
}: Props) {
  const { t } = useI18n()
  const isBedrockType = savedServerType === 'bedrock'
  const isProxyType = isProxyServerType(savedServerType)
  const category = getCategoryByServerType(savedServerType)
  const categoryLabel = t(`server.category.${category}`) || category
  const appLabel = t(`server.type.${savedServerType}`) || savedServerType
  const descKey = `server.type_desc.${savedServerType}`
  const descRaw = t(descKey)
  const appDesc = descRaw !== descKey ? descRaw : ''

  const autoTags = Array.from(
    new Set([server.server_type, server.status].filter(Boolean).map(String)),
  )

  return (
    <div className="space-y-6">
      {/* EN: Scope sticky save bar strictly to the basic settings form above instant tools.
          JA: 追従型保存バーの適用範囲を上部の基本設定フォーム領域のみに限定する。 */}
      <div className="space-y-6">
        <div className="card-puffy p-6 space-y-5">
          <h2 className="font-black text-gray-800 dark:text-white text-xl flex items-center gap-2">
            <Zap size={20} className="text-pastel-blue" /> {t('server_settings.basic_title')}
          </h2>

          {/* EN: Read-only server category & application card; editing and core upgrades live in Maintenance.
              JA: 読み取り専用のサーバー種別・アプリケーション表示領域（変更・アップグレードは保守・管理タブへ集約）。 */}
          <div className="rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-gradient-to-r from-pastel-blue/15 via-pastel-purple/10 to-pastel-pink/15 dark:from-dream-surface dark:via-dream-bg dark:to-dream-surface p-4 space-y-3">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-center gap-3 min-w-0">
                <img
                  src={getDefaultServerIcon(savedServerType)}
                  alt={appLabel}
                  width={40}
                  height={40}
                  className="w-10 h-10 rounded-xl shrink-0 object-contain"
                />
                <div className="min-w-0 space-y-1">
                  <p className="text-xs font-bold text-gray-500 dark:text-gray-400">
                    {t('server_settings.application_readonly_title')}
                  </p>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-white/80 dark:bg-dream-bg text-gray-700 dark:text-gray-200 border border-pastel-blue/30 dark:border-dream-border">
                      {categoryLabel}
                    </span>
                    <span
                      className={cn(
                        'text-[11px] font-bold px-2.5 py-0.5 rounded-full',
                        SERVER_TYPE_COLORS[savedServerType] ||
                          'bg-pastel-blue/20 text-gray-700 dark:text-gray-200',
                      )}
                    >
                      {appLabel}
                    </span>
                    {server.mc_version && (
                      <span className="text-[11px] font-mono font-bold px-2 py-0.5 rounded-full bg-white/70 dark:bg-dream-surface text-gray-600 dark:text-gray-300 border border-pastel-blue/25 dark:border-dream-border">
                        v{server.mc_version}
                      </span>
                    )}
                  </div>
                  {appDesc && (
                    <p className="text-xs text-gray-600 dark:text-gray-300 leading-snug">{appDesc}</p>
                  )}
                </div>
              </div>

              <button
                type="button"
                onClick={onNavigateToMaintenance}
                className="px-3.5 py-2 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border bg-white/80 dark:bg-dream-surface text-xs font-bold text-gray-700 dark:text-gray-200 hover:bg-pastel-blue/15 dark:hover:bg-dream-bg flex items-center gap-1.5 self-start sm:self-center shrink-0 transition"
              >
                <span>{t('server_settings.application_manage_in_maintenance_btn')}</span>
                <ArrowRight size={14} />
              </button>
            </div>

            <p className="text-[11px] text-gray-500 dark:text-gray-400">
              {t('server_settings.application_readonly_hint')}
            </p>
          </div>

          <div className="space-y-4">
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                {t('server_settings.display_name')}
              </label>
              <input
                value={form.display_name}
                onChange={(e) => onChangeForm({ display_name: e.target.value })}
                disabled={!canUpdateServer}
                className={SETTINGS_INPUT_CLS + ' disabled:opacity-60'}
              />
            </div>

            {isProxyType && (
              <div className="flex items-start gap-3 p-4 rounded-2xl bg-pastel-blue/15 dark:bg-dream-surface border border-pastel-blue/30 dark:border-dream-border">
                <FolderOpen className="text-pastel-blue shrink-0 mt-0.5" size={20} />
                <div className="flex-1 text-xs text-gray-600 dark:text-gray-300 space-y-2">
                  <p className="font-bold text-gray-800 dark:text-white">
                    {t('servers.settings_proxy_config_notice')}
                  </p>
                  <Link
                    href={`/servers/${server.id}/files`}
                    className="inline-flex items-center gap-1.5 font-bold text-pastel-blue hover:underline"
                  >
                    <FolderOpen size={14} />
                    <span>{t('servers.go_to_files')}</span>
                  </Link>
                </div>
              </div>
            )}

            {!isProxyType && (
              <MotdField
                serverType={savedServerType}
                mcVersion={server.mc_version}
                value={form.motd}
                onChange={(v) => onChangeForm({ motd: v })}
                inputClassName={SETTINGS_INPUT_CLS}
              />
            )}

            <div className={isBedrockType ? 'grid grid-cols-1 sm:grid-cols-2 gap-3' : ''}>
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                  {isBedrockType ? t('server_settings.port_ipv4') : t('server_settings.port')}
                </label>
                <input
                  type="number"
                  min={1}
                  max={65535}
                  value={form.port}
                  onChange={(e) => onChangeForm({ port: e.target.value })}
                  disabled={!canUpdateServer}
                  className={SETTINGS_INPUT_CLS + ' font-mono disabled:opacity-60'}
                />
                <p className="text-xs text-gray-400 mt-1">{t('server_settings.port_hint')}</p>
              </div>
              {isBedrockType && (
                <div>
                  <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                    {t('server_settings.port_ipv6')}
                  </label>
                  <input
                    type="number"
                    min={1}
                    max={65535}
                    value={form.port_secondary}
                    onChange={(e) => onChangeForm({ port_secondary: e.target.value })}
                    disabled={!canUpdateServer}
                    placeholder={t('server_settings.port_auto_placeholder')}
                    className={SETTINGS_INPUT_CLS + ' font-mono disabled:opacity-60'}
                  />
                  <p className="text-xs text-gray-400 mt-1">{t('server_settings.port_ipv6_hint')}</p>
                </div>
              )}
            </div>

            {conflictingPortServerNames.length > 0 && (
              <div className="p-3 rounded-xl border border-amber-300/60 bg-amber-50 dark:border-amber-700/40 dark:bg-amber-900/20 text-xs text-amber-700 dark:text-amber-300 flex items-start gap-1.5 font-semibold">
                <AlertTriangle size={14} className="shrink-0 mt-0.5" />
                <span>
                  {t('server_settings.port_duplicate_warning', {
                    port: String(form.port || '').trim(),
                    names: conflictingPortServerNames.join(', '),
                  })}
                </span>
              </div>
            )}

            {!isBedrockType && !isProxyType && (
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                  {t('server_settings.query_port')}
                </label>
                <input
                  type="number"
                  min={1}
                  max={65535}
                  value={form.port_secondary}
                  onChange={(e) => onChangeForm({ port_secondary: e.target.value })}
                  disabled={!canUpdateServer}
                  placeholder={t('server_settings.port_auto_placeholder')}
                  className={SETTINGS_INPUT_CLS + ' font-mono disabled:opacity-60'}
                />
                <p className="text-xs text-gray-400 mt-1">{t('server_settings.query_port_hint')}</p>
              </div>
            )}
          </div>
        </div>

        <ServerSettingsTabFooter
          isDirty={isDirty}
          saving={saving}
          canSave={canUpdateServer}
          saveLabel={t('server_settings.save_changes_btn')}
          onSave={onSave}
          onDiscard={onDiscard}
        />
      </div>

      <ServerSettingsSectionDivider
        title={t('server_settings.immediate_tools_section_title')}
        subtitle={t('server_settings.immediate_tools_section_desc')}
        badgeLabel={t('server_settings.instant_apply_badge')}
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
        <ServerIconUploaderCard
          serverId={server.id}
          serverType={savedServerType}
          hasCustomIcon={hasCustomIcon}
          canWriteSettings={canWriteSettings}
          onIconChanged={onIconChanged}
        />
        <ServerTagManager serverId={server.id} autoTags={autoTags} />
      </div>
    </div>
  )
}
