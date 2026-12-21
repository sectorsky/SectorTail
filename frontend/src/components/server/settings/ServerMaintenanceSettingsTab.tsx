'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Maintenance & Operations tab for server type/app switching, metrics retention, core upgrades, cloning, and deletion.
 * JA: 保守・管理タブ。サーバー種別・アプリケーション変更、メトリクス保持日数、アップグレード、複製、および危険ゾーンを扱う。
 */

import { ArrowUpCircle, Copy, Database, Info, Layers, RotateCcw, Wrench } from 'lucide-react'
import ServerCategoryAppSelector from '@/components/server/ServerCategoryAppSelector'
import ServerDangerZoneCard from '@/components/server/settings/ServerDangerZoneCard'
import ServerSettingsSectionDivider from '@/components/server/settings/ServerSettingsSectionDivider'
import ServerSettingsTabFooter from '@/components/server/settings/ServerSettingsTabFooter'
import { useI18n } from '@/contexts/I18nContext'
import { ServerSettingsForm, SETTINGS_INPUT_CLS } from '@/lib/serverSettings'
import { MinecraftServer } from '@/types'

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
      {/* EN: Scope sticky save bar strictly to type/retention config cards above maintenance tools.
          JA: 追従型保存バーの適用範囲を上部の種別・保持ポリシーフォーム群のみに限定する。 */}
      <div className="space-y-6">
        {/* EN: Server category and application configuration form card.
            JA: サーバー種別およびアプリケーション種別の設定変更カード。 */}
        <div className="card-puffy p-6 space-y-4">
          <h2 className="font-black text-gray-800 dark:text-white text-xl flex items-center gap-2">
            <Layers size={20} className="text-pastel-blue" /> {t('server_settings.maintenance_config_title')}
          </h2>

          <div className="space-y-2">
            <ServerCategoryAppSelector
              value={form.server_type || savedServerType}
              onChange={(nextType) => onChangeForm({ server_type: nextType })}
              disabled={!canUpdateServer}
              categoryLabelKey="server_settings.server_category"
              applicationLabelKey="server_settings.server_application"
              variant="settings"
            />
            <p className="text-xs text-gray-400 dark:text-gray-500">
              {t('server_settings.server_application_hint')}
            </p>
          </div>
        </div>

        {/* EN: Metrics retention override and maintenance mode toggle grouped side-by-side on desktop.
            JA: メトリクス保持日数設定とメンテナンスモード切替をデスクトップでは 2 列に配置する。 */}
        <div className="grid grid-cols-1 items-stretch gap-6 lg:grid-cols-2">
          <div className="card-puffy h-full p-6 space-y-4">
            <h2 className="font-black text-gray-800 dark:text-white text-xl flex items-center gap-2">
              <Database size={20} className="text-pastel-blue" /> {t('server_settings.metrics_retention_title')}
            </h2>

            <div className="space-y-2">
              <label className="block text-sm font-bold text-gray-700 dark:text-white">
                {t('server_settings.metrics_retention_days')}
              </label>
              <div className="flex flex-col sm:flex-row gap-2">
                <input
                  type="number"
                  min={0}
                  max={3650}
                  value={form.metrics_retention_days}
                  onChange={(e) => onChangeForm({ metrics_retention_days: e.target.value })}
                  disabled={!canUpdateServer}
                  placeholder={t('server_settings.metrics_retention_placeholder')}
                  className={SETTINGS_INPUT_CLS + ' flex-1 font-mono disabled:opacity-60'}
                />
                {form.metrics_retention_days !== '' && canUpdateServer && (
                  <button
                    type="button"
                    onClick={() => onChangeForm({ metrics_retention_days: '' })}
                    className="px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border text-xs font-bold text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/10 dark:hover:bg-dream-surface flex items-center gap-1.5 shrink-0 transition"
                  >
                    <RotateCcw size={13} />
                    <span>{t('server_settings.metrics_retention_reset_default')}</span>
                  </button>
                )}
              </div>
              <div className="flex flex-wrap gap-1.5">
                {(['7', '30', '90', '365', '0'] as const).map((days) => {
                  const active = form.metrics_retention_days === days
                  return (
                    <button
                      key={days}
                      type="button"
                      disabled={!canUpdateServer}
                      onClick={() => onChangeForm({ metrics_retention_days: days })}
                      className={`rounded-xl border px-2.5 py-1 text-[11px] font-bold transition disabled:opacity-50 ${
                        active
                          ? 'border-pastel-blue bg-pastel-blue/35 text-gray-800 dark:border-dream-neon-blue dark:bg-dream-neon-blue/25 dark:text-white'
                          : 'border-pastel-blue/30 bg-white text-gray-600 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-bg dark:text-gray-300'
                      }`}
                    >
                      {days === '0'
                        ? t('server_settings.metrics_retention_preset_unlimited')
                        : t('server_settings.metrics_retention_preset_days', { days })}
                    </button>
                  )
                })}
              </div>
              <p className="text-xs text-gray-500 dark:text-gray-400">
                {t('server_settings.metrics_retention_hint')}
              </p>
            </div>
          </div>

          <div className="card-puffy flex h-full flex-col justify-between p-6 space-y-4">
            <div className="space-y-1">
              <h2 className="font-black text-gray-800 dark:text-white text-xl flex items-center gap-2">
                <Wrench size={20} className="text-pastel-blue" /> {t('server_settings.maintenance_mode_title')}
              </h2>
              <p className="text-xs text-gray-500 dark:text-gray-400">
                {t('server_settings.maintenance_mode_desc')}
              </p>
            </div>
            <label className="inline-flex cursor-pointer items-center gap-2.5 self-start select-none">
              <input
                type="checkbox"
                checked={Boolean(form.maintenance_mode)}
                onChange={(e) => onChangeForm({ maintenance_mode: e.target.checked })}
                disabled={!canUpdateServer}
                className="h-5 w-5 rounded-lg border-2 border-pastel-blue/50 accent-pastel-blue disabled:opacity-50"
              />
              <span className="text-sm font-bold text-gray-700 dark:text-gray-200">
                {form.maintenance_mode ? t('server_settings.maintenance_mode_on') : t('server_settings.maintenance_mode_off')}
              </span>
            </label>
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
        title={t('server_settings.maintenance_operations_title')}
        subtitle={t('server_settings.immediate_tools_section_desc')}
        badgeLabel={t('server_settings.instant_apply_badge')}
      />

      {/* EN: Core version upgrade and server duplication cards displayed side-by-side on desktop.
          JA: バージョンアップグレードとサーバー複製カード（デスクトップは 2 列配置）。 */}
      <div className="grid grid-cols-1 items-stretch gap-6 lg:grid-cols-2">
        <div className="card-puffy flex h-full flex-col p-6 space-y-3">
          <div className="flex items-center gap-2">
            <ArrowUpCircle size={20} className="text-pastel-blue" />
            <h2 className="font-black text-gray-800 dark:text-white text-xl">
              {t('server_upgrade.title')}
            </h2>
          </div>
          <p className="text-xs text-gray-500 dark:text-gray-400">{t('server_upgrade.subtitle')}</p>

          {hasPendingTypeChange && (
            <div className="p-3 rounded-xl border border-amber-300/60 bg-amber-50 dark:border-amber-700/40 dark:bg-amber-900/20 text-xs font-semibold text-amber-700 dark:text-amber-300 flex items-start gap-2">
              <Info size={14} className="shrink-0 mt-0.5" />
              <span>{t('server_settings.upgrade_pending_type_note')}</span>
            </div>
          )}

          {!canWriteSettings && (
            <p className="text-xs font-semibold text-gray-500 dark:text-gray-400">
              {t('server_settings.permission_settings_write_required')}
            </p>
          )}

          <div className="mt-auto pt-2">
            <button
              type="button"
              onClick={onOpenUpgradeModal}
              disabled={!canWriteSettings}
              className="btn-puffy px-5 py-2.5 text-sm font-bold text-gray-800 dark:text-dream-bg flex items-center gap-2 disabled:opacity-50"
            >
              <ArrowUpCircle size={16} />
              <span>{t('server_upgrade.open_btn')}</span>
            </button>
          </div>
        </div>

        <div className="card-puffy flex h-full flex-col p-6 space-y-3">
          <div className="flex items-center gap-2">
            <Copy size={20} className="text-pastel-blue" />
            <h2 className="font-black text-gray-800 dark:text-white text-xl">
              {t('server_settings.clone_section_title')}
            </h2>
          </div>
          <p className="text-xs text-gray-500 dark:text-gray-400">
            {t('server_settings.clone_section_desc')}
          </p>
          <div className="mt-auto pt-2">
            <button
              type="button"
              onClick={onOpenCloneModal}
              disabled={!canCloneServer}
              className="btn-puffy px-5 py-2.5 text-sm font-bold text-gray-800 dark:text-dream-bg flex items-center gap-2 disabled:opacity-50"
            >
              <Copy size={16} />
              {t('server_settings.clone_section_btn')}
            </button>
          </div>
        </div>
      </div>

      <ServerDangerZoneCard server={server} canDeleteServer={canDeleteServer} />
    </div>
  )
}
