'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Power-user accordion panels for server creation (launch/JVM, OS resource limits, crash recovery, and integrations).
 * JA: サーバー新規作成モーダル向けの上級者用サブアコーディオン群（起動・JVM・OS 制限・復旧・保守設定）。
 */

import { useState } from 'react'
import { ChevronDown, ChevronRight } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import type { CreateServerFormState } from '@/lib/createServerPayload'
import CreateServerDiscordRconFields from '@/components/server/CreateServerDiscordRconFields'

interface Props {
  form: CreateServerFormState
  setForm: React.Dispatch<React.SetStateAction<CreateServerFormState>>
  isBedrock: boolean
  isProxy: boolean
  inputClassName: string
}

export default function CreateServerAdvancedAccordions({
  form,
  setForm,
  isBedrock,
  isProxy,
  inputClassName,
}: Props) {
  const { t } = useI18n()
  const [openPanels, setOpenPanels] = useState<Record<string, boolean>>({})

  const togglePanel = (key: string) => {
    setOpenPanels((prev) => ({ ...prev, [key]: !prev[key] }))
  }

  return (
    <div className="space-y-2.5 pt-2 border-t border-pastel-blue/20 dark:border-dream-border/50">
      <div className="rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-white/60 dark:bg-dream-bg/40 overflow-hidden">
        <button
          type="button"
          onClick={() => togglePanel('launch')}
          className="w-full px-3.5 py-2.5 flex items-center justify-between text-xs font-black text-gray-700 dark:text-gray-200 hover:bg-pastel-blue/10 dark:hover:bg-dream-surface/50"
        >
          <span>{t('servers.adv_section_launch')}</span>
          {openPanels.launch ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        </button>
        {openPanels.launch && (
          <div className="p-3.5 pt-2 border-t border-pastel-blue/20 dark:border-dream-border/50 space-y-3">
            {!isBedrock && (
              <div>
                <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                  {t('server_settings.jvm_args')}
                </label>
                <input
                  value={form.jvm_args || ''}
                  onChange={(e) => setForm((f) => ({ ...f, jvm_args: e.target.value }))}
                  placeholder="-XX:+UseG1GC"
                  className={`${inputClassName} font-mono`}
                />
              </div>
            )}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {!isBedrock && (
                <div>
                  <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                    {t('server_settings.jar_file')}
                  </label>
                  <input
                    value={form.jar_file || ''}
                    onChange={(e) => setForm((f) => ({ ...f, jar_file: e.target.value }))}
                    placeholder="server.jar"
                    className={`${inputClassName} font-mono`}
                  />
                </div>
              )}
              <div>
                <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                  {t('server_settings.launch_file')}
                </label>
                <input
                  value={form.launch_file || ''}
                  onChange={(e) => setForm((f) => ({ ...f, launch_file: e.target.value }))}
                  placeholder={isBedrock ? 'bedrock_server' : 'server.jar'}
                  className={`${inputClassName} font-mono`}
                />
              </div>
            </div>
          </div>
        )}
      </div>

      <div className="rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-white/60 dark:bg-dream-bg/40 overflow-hidden">
        <button
          type="button"
          onClick={() => togglePanel('limits')}
          className="w-full px-3.5 py-2.5 flex items-center justify-between text-xs font-black text-gray-700 dark:text-gray-200 hover:bg-pastel-blue/10 dark:hover:bg-dream-surface/50"
        >
          <span>{t('servers.adv_section_os_limits')}</span>
          {openPanels.limits ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        </button>
        {openPanels.limits && (
          <div className="p-3.5 pt-2 border-t border-pastel-blue/20 dark:border-dream-border/50 grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                {t('server_settings.memory_max_mb')}
              </label>
              <input
                type="number"
                min={128}
                max={1048576}
                value={form.memory_max_mb || ''}
                onChange={(e) => setForm((f) => ({ ...f, memory_max_mb: e.target.value }))}
                placeholder={t('servers.adv_unlimited_placeholder')}
                className={inputClassName}
              />
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                {t('server_settings.cpu_quota_percent')}
              </label>
              <input
                type="number"
                min={10}
                max={1600}
                value={form.cpu_quota_percent || ''}
                onChange={(e) => setForm((f) => ({ ...f, cpu_quota_percent: e.target.value }))}
                placeholder={t('servers.adv_unlimited_placeholder')}
                className={inputClassName}
              />
            </div>
          </div>
        )}
      </div>

      <div className="rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-white/60 dark:bg-dream-bg/40 overflow-hidden">
        <button
          type="button"
          onClick={() => togglePanel('recovery')}
          className="w-full px-3.5 py-2.5 flex items-center justify-between text-xs font-black text-gray-700 dark:text-gray-200 hover:bg-pastel-blue/10 dark:hover:bg-dream-surface/50"
        >
          <span>{t('servers.adv_section_recovery')}</span>
          {openPanels.recovery ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        </button>
        {openPanels.recovery && (
          <div className="p-3.5 pt-2 border-t border-pastel-blue/20 dark:border-dream-border/50 space-y-3">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                  {t('server_settings.max_crash_restarts')}
                </label>
                <input
                  type="number"
                  min={1}
                  max={10}
                  value={form.max_crash_restarts || '3'}
                  onChange={(e) => setForm((f) => ({ ...f, max_crash_restarts: e.target.value }))}
                  className={inputClassName}
                />
              </div>
              <div>
                <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                  {t('server_settings.crash_restart_delay_sec')}
                </label>
                <input
                  type="number"
                  min={3}
                  max={300}
                  value={form.crash_restart_delay_sec || '10'}
                  onChange={(e) => setForm((f) => ({ ...f, crash_restart_delay_sec: e.target.value }))}
                  className={inputClassName}
                />
              </div>
            </div>
            <label className="flex items-center justify-between gap-2 text-xs font-bold text-gray-700 dark:text-gray-200 cursor-pointer">
              <span>{t('server_settings.maintenance_mode')}</span>
              <input
                type="checkbox"
                checked={Boolean(form.maintenance_mode)}
                onChange={(e) => setForm((f) => ({ ...f, maintenance_mode: e.target.checked }))}
                className="w-4 h-4 rounded accent-pastel-blue"
              />
            </label>
          </div>
        )}
      </div>

      <CreateServerDiscordRconFields
        form={form}
        setForm={setForm}
        isBedrock={isBedrock}
        isProxy={isProxy}
        inputClassName={inputClassName}
        openPanels={openPanels}
        onTogglePanel={togglePanel}
      />
    </div>
  )
}
