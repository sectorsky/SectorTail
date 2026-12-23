'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shared Bot token source selector toggling between managed Bot credential sets and legacy direct token input.
 * JA: Bot 資格情報セット参照と従来の個別トークン直接入力を切り替える共通 Discord Bot トークン設定コンポーネント。
 */

import Link from 'next/link'
import { AlertTriangle, ExternalLink, Info, KeyRound, ShieldCheck } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import type { DiscordCredentialSetSafe } from '@/lib/automation/taskTypes'

interface Props {
  mode: 'credential' | 'direct'
  credentialId: string
  directToken: string
  clearDirectToken?: boolean
  directTokenConfigured?: boolean
  linkedCredentialName?: string | null
  linkedCredentialEnabled?: boolean | null
  options: DiscordCredentialSetSafe[]
  loadingOptions: boolean
  disabled?: boolean
  showServerPanelShortcut?: boolean
  inputClassName: string
  onChangeMode: (nextMode: 'credential' | 'direct') => void
  onChangeCredentialId: (nextId: string) => void
  onChangeDirectToken: (nextToken: string) => void
  onChangeClearDirectToken?: (clear: boolean) => void
  onOpenCredentialsPanel?: () => void
  compact?: boolean
}

export default function DiscordBotTokenSourceField({
  mode,
  credentialId,
  directToken,
  clearDirectToken = false,
  directTokenConfigured = false,
  linkedCredentialName,
  linkedCredentialEnabled,
  options,
  loadingOptions,
  disabled = false,
  showServerPanelShortcut = false,
  inputClassName,
  onChangeMode,
  onChangeCredentialId,
  onChangeDirectToken,
  onChangeClearDirectToken,
  onOpenCredentialsPanel,
  compact = false,
}: Props) {
  const { t } = useI18n()

  const selectedCred = options.find((item) => item.id === credentialId) || null
  const isSelectedDisabled =
    selectedCred !== null ? !selectedCred.is_enabled : linkedCredentialEnabled === false && Boolean(credentialId)
  const isMissingSelected =
    Boolean(credentialId) && !loadingOptions && selectedCred === null && !linkedCredentialName

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <label className="flex items-center gap-1.5 text-sm font-bold text-gray-700 dark:text-white">
          <span>{t('server_settings.discord_bot_token')}</span>
          <Tooltip text={t('server_settings.discord_bot_token_tip')} />
        </label>
        {mode === 'direct' && directTokenConfigured && !clearDirectToken && (
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-bold text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300">
            <ShieldCheck size={11} />
            <span>{t('server_settings.discord_token_configured')}</span>
          </span>
        )}
        {mode === 'credential' && selectedCred && selectedCred.is_enabled && (
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-bold text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300">
            <ShieldCheck size={11} />
            <span>{selectedCred.name}</span>
          </span>
        )}
      </div>

      <div
        role="tablist"
        aria-label={t('server_settings.discord_bot_token')}
        className="inline-flex w-full flex-col gap-1 rounded-2xl border border-pastel-pink/35 bg-pastel-pink/15 p-1 sm:w-auto sm:flex-row dark:border-dream-border dark:bg-dream-bg"
      >
        {(['credential', 'direct'] as const).map((tab) => {
          const active = mode === tab
          return (
            <button
              key={tab}
              type="button"
              role="tab"
              aria-selected={active}
              disabled={disabled}
              onClick={() => onChangeMode(tab)}
              className={`rounded-xl px-3 py-1.5 text-xs font-bold transition disabled:cursor-not-allowed disabled:opacity-50 ${
                active
                  ? 'bg-white text-gray-800 shadow-soft dark:bg-dream-surface dark:text-white'
                  : 'text-gray-600 hover:bg-white/60 dark:text-gray-300 dark:hover:bg-dream-surface/50'
              }`}
            >
              {tab === 'credential'
                ? t('server_settings.discord_token_mode_credential')
                : t('server_settings.discord_token_mode_direct')}
            </button>
          )
        })}
      </div>

      {mode === 'credential' ? (
        <div className="space-y-2">
          {loadingOptions ? (
            <div className="flex items-center gap-2 rounded-2xl border border-pastel-pink/30 bg-white/70 px-3 py-2 text-xs text-gray-500 dark:border-dream-border dark:bg-dream-surface/60 dark:text-gray-300">
              <LoadingSpinner size="sm" />
              <span>{t('common.loading')}</span>
            </div>
          ) : options.length === 0 ? (
            <div className="space-y-2 rounded-2xl border border-dashed border-pastel-pink/50 bg-pastel-pink/10 p-3 text-xs text-gray-700 dark:border-dream-border dark:bg-dream-bg/60 dark:text-gray-200">
              <div className="flex items-start gap-2">
                <Info size={14} className="mt-0.5 shrink-0 text-pastel-pink dark:text-dream-neon-pink" />
                <p className="leading-relaxed">
                  {showServerPanelShortcut
                    ? t('server_settings.discord_bot_cred_empty_hint')
                    : t('server_settings.discord_bot_cred_global_tip')}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {showServerPanelShortcut && onOpenCredentialsPanel && (
                  <button
                    type="button"
                    disabled={disabled}
                    onClick={onOpenCredentialsPanel}
                    className="btn-puffy btn-puffy-pink inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold text-gray-800 disabled:cursor-not-allowed disabled:opacity-50 dark:text-dream-bg"
                  >
                    <KeyRound size={12} />
                    <span>{t('server_settings.discord_bot_cred_open_panel_btn')}</span>
                  </button>
                )}
                <Link
                  href="/settings"
                  className="inline-flex items-center gap-1 rounded-xl border border-pastel-blue/40 bg-white/80 px-2.5 py-1.5 text-xs font-bold text-gray-700 transition hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200 dark:hover:bg-dream-bg"
                >
                  <ExternalLink size={11} />
                  <span>{t('nav.settings')}</span>
                </Link>
              </div>
            </div>
          ) : (
            <>
              <select
                value={credentialId}
                disabled={disabled}
                onChange={(e) => onChangeCredentialId(e.target.value)}
                className={`${inputClassName} text-sm font-semibold disabled:cursor-not-allowed disabled:opacity-60`}
              >
                <option value="">{t('server_settings.discord_bot_cred_select_ph')}</option>
                {options.map((cred) => {
                  const scopeLabel =
                    cred.scope === 'global'
                      ? t('automation.discord_cred.scope_global')
                      : t('automation.discord_cred.scope_server')
                  const disabledSuffix = cred.is_enabled ? '' : ` (${t('discord_cred.disable')})`
                  return (
                    <option key={cred.id} value={cred.id}>
                      [{scopeLabel}] {cred.name}
                      {disabledSuffix}
                    </option>
                  )
                })}
              </select>
              {selectedCred?.default_channel_id && (
                <p className="text-xs text-gray-500 dark:text-gray-400">
                  {t('server_settings.discord_bot_cred_channel_fallback_hint', {
                    channelId: selectedCred.default_channel_id,
                  })}
                </p>
              )}
              {showServerPanelShortcut && onOpenCredentialsPanel && !compact && (
                <button
                  type="button"
                  disabled={disabled}
                  onClick={onOpenCredentialsPanel}
                  className="inline-flex items-center gap-1 text-xs font-bold text-pastel-blue transition hover:underline disabled:opacity-50 dark:text-dream-neon-blue"
                >
                  <KeyRound size={12} />
                  <span>{t('server_settings.discord_bot_cred_open_panel_btn')}</span>
                </button>
              )}
            </>
          )}
          {!loadingOptions && isSelectedDisabled && !isMissingSelected && (
            <div className="flex items-start gap-2 rounded-2xl border border-amber-300/70 bg-pastel-yellow/35 p-2.5 text-xs font-semibold text-amber-800 dark:border-amber-700/50 dark:bg-amber-900/20 dark:text-amber-200">
              <AlertTriangle size={14} className="mt-0.5 shrink-0" />
              <span>{t('server_settings.discord_bot_cred_disabled_warn')}</span>
            </div>
          )}
          {isMissingSelected && (
            <div className="flex items-start gap-2 rounded-2xl border border-red-300/70 bg-red-50 p-2.5 text-xs font-semibold text-red-700 dark:border-red-700/50 dark:bg-red-900/20 dark:text-red-300">
              <AlertTriangle size={14} className="mt-0.5 shrink-0" />
              <span>{t('server_settings.discord_bot_cred_missing_warn')}</span>
            </div>
          )}
        </div>
      ) : (
        <div className="space-y-2">
          <input
            type="password"
            value={directToken}
            onChange={(e) => {
              onChangeDirectToken(e.target.value)
              if (e.target.value && clearDirectToken && onChangeClearDirectToken) {
                onChangeClearDirectToken(false)
              }
            }}
            disabled={disabled || clearDirectToken}
            placeholder={t('server_settings.discord_bot_placeholder')}
            className={`${inputClassName} text-sm disabled:cursor-not-allowed disabled:opacity-60`}
          />
          {directTokenConfigured && onChangeClearDirectToken && (
            <label className="inline-flex items-center gap-2 text-xs font-semibold text-gray-600 dark:text-gray-300">
              <input
                type="checkbox"
                checked={clearDirectToken}
                disabled={disabled}
                onChange={(e) => {
                  onChangeClearDirectToken(e.target.checked)
                  if (e.target.checked) onChangeDirectToken('')
                }}
                className="h-3.5 w-3.5 cursor-pointer disabled:opacity-50"
              />
              <span>{t('server_settings.discord_token_clear_label')}</span>
            </label>
          )}
        </div>
      )}
    </div>
  )
}
