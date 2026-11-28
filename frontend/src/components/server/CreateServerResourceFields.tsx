'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Resource allocation, Java runtime selection, and port configuration fields for server creation modal.
 * JA: サーバー新規作成モーダルにおけるリソース割り当て、Javaバージョン選択、およびポート設定フィールドコンポーネント。
 */

import { AlertTriangle, Coffee, RotateCcw } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import type { CreateServerFormState } from '@/lib/createServerPayload'
import { SUPPORTED_JAVA_LTS_VERSIONS, getRecommendedJava } from '@/lib/serverTypes'
import type { MinecraftServer } from '@/types'

interface Props {
  form: CreateServerFormState
  setForm: React.Dispatch<React.SetStateAction<CreateServerFormState>>
  isBedrock: boolean
  isProxy: boolean
  hideMemory?: boolean
  showMotd?: boolean
  inputClassName: string
  existingServers?: MinecraftServer[]
  recommendedJava?: number
  javaManuallySelected?: boolean
  onChangeJavaVersion?: (nextJava: string) => void
  onResetJavaAuto?: () => void
}

export default function CreateServerResourceFields({
  form,
  setForm,
  isBedrock,
  isProxy,
  hideMemory = false,
  showMotd = false,
  inputClassName,
  existingServers = [],
  recommendedJava,
  javaManuallySelected = false,
  onChangeJavaVersion,
  onResetJavaAuto,
}: Props) {
  const { t } = useI18n()
  const effectiveRecommendedJava =
    recommendedJava ?? getRecommendedJava(form.mc_version, form.server_type)
  const selectedJava = form.java_version || String(effectiveRecommendedJava)

  // EN: Identify existing managed servers sharing the same port to display a non-blocking preparation/switchover warning.
  // JA: 事前準備・切り替え運用時の注意喚起として、同一ポート番号が設定された既存サーバーを検出する。
  const conflictingServerNames = (() => {
    if (form.server_type === 'mc_xbox_broadcast') return []
    const trimmed = (form.port || '').trim()
    if (!trimmed) return []
    const portNum = parseInt(trimmed, 10)
    if (!Number.isFinite(portNum) || portNum < 1 || portNum > 65535) return []
    return existingServers
      .filter((s) => (s.server_type || '').toLowerCase() !== 'mc_xbox_broadcast' && Number(s.port) === portNum)
      .map((s) => s.display_name || s.name)
  })()

  const portLabel = (() => {
    if (isBedrock) return `${t('servers.port_ipv4')} ${t('servers.port_default_bedrock')}`
    if (
      form.server_type === 'geyser_standalone' ||
      form.server_type === 'bedrock_connect' ||
      form.server_type === 'waterdogpe'
    ) {
      return `${t('servers.port')} ${t('servers.port_default_bedrock')}`
    }
    if (form.server_type === 'viaproxy') {
      return `${t('servers.port')} ${t('servers.port_default_viaproxy')}`
    }
    if (form.server_type === 'velocity' || form.server_type === 'bungeecord') {
      return `${t('servers.port')} ${t('servers.port_default_proxy')}`
    }
    return `${t('servers.port')} ${t('servers.port_default_java')}`
  })()

  return (
    <div className="space-y-4">
      {!isBedrock && (
        <div>
          <div className="flex items-center justify-between mb-1">
            <label className="text-xs font-bold text-gray-500 dark:text-gray-400 flex items-center gap-1.5">
              <Coffee size={14} className="text-pastel-pink" />
              <span>{t('server_settings.java_version')}</span>
            </label>
            {javaManuallySelected && onResetJavaAuto && (
              <button
                type="button"
                onClick={onResetJavaAuto}
                className="text-[11px] font-bold text-pastel-blue hover:underline inline-flex items-center gap-1"
              >
                <RotateCcw size={11} />
                <span>{t('servers.java_auto_follow', { major: effectiveRecommendedJava })}</span>
              </button>
            )}
          </div>
          <select
            value={selectedJava}
            onChange={(e) => {
              const nextVal = e.target.value
              if (onChangeJavaVersion) onChangeJavaVersion(nextVal)
              else setForm({ ...form, java_version: nextVal })
            }}
            className={inputClassName}
          >
            {SUPPORTED_JAVA_LTS_VERSIONS.map((ver) => {
              const baseLabel = ver === 25 ? t('java.option_lts_latest', { version: ver }) : t('java.option_lts', { version: ver })
              const recSuffix = ver === effectiveRecommendedJava ? ` — ${t('servers.java_recommended')}` : ''
              return <option key={ver} value={String(ver)}>{baseLabel}{recSuffix}</option>
            })}
          </select>
          <p className="text-[11px] text-gray-400 dark:text-gray-500 mt-1">
            {t('servers.java_recommended_hint', { major: effectiveRecommendedJava })}
          </p>
        </div>
      )}

      <div className={`grid grid-cols-1 ${hideMemory ? 'sm:grid-cols-2' : 'sm:grid-cols-3'} gap-4`}>
        {!isBedrock && !hideMemory && (
          <>
            <div>
              <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                {t('servers.max_memory')}
              </label>
              <input
                value={form.max_memory}
                onChange={(e) => setForm({ ...form, max_memory: e.target.value })}
                placeholder="2G"
                className={inputClassName}
              />
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                {t('servers.min_memory')}
              </label>
              <input
                value={form.min_memory}
                onChange={(e) => setForm({ ...form, min_memory: e.target.value })}
                placeholder="1G"
                className={inputClassName}
              />
            </div>
          </>
        )}
        <div>
          <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
            {portLabel}
          </label>
          <input
            type="number"
            value={form.port}
            onChange={(e) => setForm({ ...form, port: e.target.value })}
            placeholder={t('servers.port_auto')}
            className={inputClassName}
          />
          {form.server_type === 'mc_xbox_broadcast' && (
            <p className="text-[11px] text-gray-400 dark:text-gray-500 mt-1">
              {t('servers.port_mc_xbox_broadcast_hint')}
            </p>
          )}
        </div>
        {isBedrock && (
          <div>
            <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
              {t('servers.port_ipv6')} {t('servers.port_default_bedrock_v6')}
            </label>
            <input
              type="number"
              value={form.port_secondary}
              onChange={(e) => setForm({ ...form, port_secondary: e.target.value })}
              placeholder={t('servers.port_auto')}
              className={inputClassName}
            />
          </div>
        )}
      </div>

      {conflictingServerNames.length > 0 && (
        <div className="p-3 rounded-xl border border-amber-300/60 bg-amber-50 dark:border-amber-700/40 dark:bg-amber-900/20 text-xs text-amber-700 dark:text-amber-300 flex items-start gap-1.5 font-semibold">
          <AlertTriangle size={14} className="shrink-0 mt-0.5" />
          <span>
            {t('servers.port_duplicate_warning', {
              port: form.port.trim(),
              names: conflictingServerNames.join(', '),
            })}
          </span>
        </div>
      )}

      {showMotd && !isProxy && (
        <div>
          <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
            {t('server_settings.motd')}
          </label>
          <input
            type="text"
            value={form.motd}
            onChange={(e) => setForm({ ...form, motd: e.target.value })}
            placeholder={t('servers.default_motd')}
            className={inputClassName}
          />
        </div>
      )}

      {!isProxy && (
        <div>
          <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
            {t('server_settings.level_seed')}
          </label>
          <input
            type="text"
            value={form.level_seed || ''}
            onChange={(e) => setForm({ ...form, level_seed: e.target.value })}
            placeholder={t('server_settings.level_seed_placeholder')}
            className={inputClassName}
          />
        </div>
      )}

      {!isBedrock && !isProxy && (
        <div>
          <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
            {t('servers.query_port')}
          </label>
          <input
            type="number"
            value={form.port_secondary}
            onChange={(e) => setForm({ ...form, port_secondary: e.target.value })}
            placeholder={t('servers.query_port_auto')}
            className={inputClassName}
          />
          <p className="text-xs text-gray-400 dark:text-gray-500 mt-1">
            {t('servers.query_port_hint')}
          </p>
        </div>
      )}

      <div className="pt-2 border-t border-gray-100 dark:border-dream-border/50 space-y-3">
        <div className="flex items-center justify-between gap-3">
          <div>
            <label
              htmlFor="create_auto_start_on_boot"
              className="text-xs font-bold text-gray-700 dark:text-gray-300 cursor-pointer block"
            >
              {t('server_settings.auto_start_on_boot')}
            </label>
            <p className="text-[11px] text-gray-400 dark:text-gray-500">
              {t('server_settings.auto_start_on_boot_desc')}
            </p>
          </div>
          <input
            type="checkbox"
            id="create_auto_start_on_boot"
            checked={Boolean(form.auto_start_on_boot)}
            onChange={(e) => setForm({ ...form, auto_start_on_boot: e.target.checked })}
            className="w-4 h-4 rounded accent-pastel-blue cursor-pointer"
          />
        </div>

        <div className="flex items-center justify-between gap-3">
          <div>
            <label
              htmlFor="create_auto_restart_on_crash"
              className="text-xs font-bold text-gray-700 dark:text-gray-300 cursor-pointer block"
            >
              {t('server_settings.auto_restart_on_crash')}
            </label>
            <p className="text-[11px] text-gray-400 dark:text-gray-500">
              {t('server_settings.auto_restart_on_crash_desc')}
            </p>
          </div>
          <input
            type="checkbox"
            id="create_auto_restart_on_crash"
            checked={Boolean(form.auto_restart_on_crash)}
            onChange={(e) =>
              setForm({
                ...form,
                auto_restart_on_crash: e.target.checked,
                auto_restart: e.target.checked,
              })
            }
            className="w-4 h-4 rounded accent-pastel-blue cursor-pointer"
          />
        </div>
      </div>
    </div>
  )
}
