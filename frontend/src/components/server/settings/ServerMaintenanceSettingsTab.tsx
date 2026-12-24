'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Maintenance & Operations tab for server type/app switching, metrics retention, core upgrades, cloning, and deletion.
 * JA: 保守・管理タブ。サーバー種別・アプリケーション変更、メトリクス保持日数、アップグレード、複製、および危険ゾーンを扱う。
 */

import { ArrowUpCircle, Copy, RotateCcw, Wrench } from 'lucide-react'
import ServerCategoryAppSelector from '@/components/server/ServerCategoryAppSelector'
import ServerDangerZoneCard from '@/components/server/settings/ServerDangerZoneCard'
import ServerSettingsSectionDivider from '@/components/server/settings/ServerSettingsSectionDivider'
import ServerSettingsTabFooter from '@/components/server/settings/ServerSettingsTabFooter'
import { AdvancedSettings, Setting } from '@/components/server/settings/SettingFocus'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import type { ServerSettingsForm } from '@/lib/serverSettings'
import { cn } from '@/lib/utils'
import type { MinecraftServer } from '@/types'

const RETENTION_DAYS = ['7', '30', '90', '365', '0'] as const

interface Props {
  server: MinecraftServer
  form: ServerSettingsForm
  savedServerType: string
  canUpdateServer: boolean
  canWriteSettings: boolean
  canCloneServer: boolean
  canDeleteServer: boolean
  isDirty: boolean
  saving: boolean
  onChangeForm: (patch: Partial<ServerSettingsForm>) => void
  onSave: () => void
  onDiscard: () => void
  onOpenUpgradeModal: () => void
  onOpenCloneModal: () => void
}

export default function ServerMaintenanceSettingsTab({
  server,
  form,
  savedServerType,
  canUpdateServer,
  canWriteSettings,
  canCloneServer,
  canDeleteServer,
  isDirty,
  saving,
  onChangeForm,
  onSave,
  onDiscard,
  onOpenUpgradeModal,
  onOpenCloneModal,
}: Props) {
  const { t } = useI18n()
  const hasPendingTypeChange = (form.server_type || savedServerType).toLowerCase() !== savedServerType

  return (
    <div className="space-y-6">
      {/* EN: The sticky save bar belongs to this block only. JA: 追従する保存ボタンの範囲を、このまとまりだけに限定する。 */}
      <div className="space-y-6">
        <SectionCard title={t('server_settings.maintenance_policy_title')} icon={Wrench}>
          <Setting id="maintenance">
            <Switch checked={Boolean(form.maintenance_mode)} onChange={(maintenance_mode) => onChangeForm({ maintenance_mode })} disabled={!canUpdateServer} label={t('server_settings.maintenance_mode_title')} description={t('server_settings.maintenance_mode_desc')} />
          </Setting>
          <Setting id="retention" className="space-y-2.5">
            <Field className="max-w-md" label={t('server_settings.metrics_retention_title')} hint={t('server_settings.metrics_retention_hint')}>
              <input type="number" min={0} max={3650} value={form.metrics_retention_days} onChange={(e) => onChangeForm({ metrics_retention_days: e.target.value })} disabled={!canUpdateServer} placeholder={t('server_settings.metrics_retention_placeholder')} className={INPUT_CLASS} />
            </Field>
            <div className="flex flex-wrap gap-2">
              {RETENTION_DAYS.map((days) => (
                <button key={days} type="button" aria-pressed={form.metrics_retention_days === days} disabled={!canUpdateServer} onClick={() => onChangeForm({ metrics_retention_days: days })} className={cn('min-h-10 px-3.5 text-sm disabled:opacity-50', form.metrics_retention_days === days ? 'btn-puffy' : 'btn-plain')}>
                  {days === '0' ? t('server_settings.metrics_retention_preset_unlimited') : t('server_settings.metrics_retention_preset_days', { days })}
                </button>
              ))}
              {form.metrics_retention_days !== '' && canUpdateServer && (
                <button type="button" onClick={() => onChangeForm({ metrics_retention_days: '' })} className="inline-flex min-h-10 items-center gap-1.5 px-2 text-sm font-bold text-blue-600 hover:underline dark:text-dream-neon-blue">
                  <RotateCcw size={16} aria-hidden="true" /> {t('server_settings.metrics_retention_reset_default')}
                </button>
              )}
            </div>
          </Setting>
          <AdvancedSettings ids={['server_type']} contents={[t('server_settings.maintenance_config_title')]} forceOpen={hasPendingTypeChange}>
            <Setting id="server_type" className="space-y-2.5">
              <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('server_settings.maintenance_config_title')}</h3>
              <p className="text-sm text-gray-600 dark:text-gray-300">{t('server_settings.server_application_hint')}</p>
              <ServerCategoryAppSelector value={form.server_type || savedServerType} onChange={(server_type) => onChangeForm({ server_type })} disabled={!canUpdateServer} categoryLabelKey="server_settings.server_category" applicationLabelKey="server_settings.server_application" variant="settings" />
            </Setting>
          </AdvancedSettings>
        </SectionCard>
        <ServerSettingsTabFooter isDirty={isDirty} saving={saving} canSave={canUpdateServer} saveLabel={t('server_settings.save_changes_btn')} onSave={onSave} onDiscard={onDiscard} />
      </div>

      <ServerSettingsSectionDivider title={t('server_settings.maintenance_operations_title')} subtitle={t('server_settings.immediate_tools_section_desc')} />
      <div className="grid gap-6 lg:grid-cols-2">
        <Setting id="upgrade">
          <SectionCard title={t('server_upgrade.title')} icon={ArrowUpCircle} description={t('server_upgrade.subtitle')} className="h-full">
            {hasPendingTypeChange && <p className="text-sm font-semibold text-amber-800 dark:text-amber-200">{t('server_settings.upgrade_pending_type_note')}</p>}
            {!canWriteSettings && <p className="text-sm text-gray-600 dark:text-gray-300">{t('server_settings.permission_settings_write_required')}</p>}
            <button type="button" onClick={onOpenUpgradeModal} disabled={!canWriteSettings} className="btn-puffy min-h-11 px-5 text-sm disabled:opacity-50">{t('server_upgrade.open_btn')}</button>
          </SectionCard>
        </Setting>
        <Setting id="clone">
          <SectionCard title={t('server_settings.clone_section_title')} icon={Copy} description={t('server_settings.clone_section_desc')} className="h-full">
            <button type="button" onClick={onOpenCloneModal} disabled={!canCloneServer} className="btn-plain min-h-11 px-5 text-sm disabled:opacity-50">{t('server_settings.clone_section_btn')}</button>
          </SectionCard>
        </Setting>
      </div>
      <Setting id="delete">
        <ServerDangerZoneCard server={server} canDeleteServer={canDeleteServer} />
      </Setting>
    </div>
  )
}
