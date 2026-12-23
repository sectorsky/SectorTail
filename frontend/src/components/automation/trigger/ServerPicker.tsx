'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Target server selector shown for events and conditions of global automations.
 * JA: 全体オートメーションのイベント・条件で対象サーバーを選ぶ欄。
 */

import { useI18n } from '@/contexts/I18nContext'

export interface ServerOption {
  id: string
  name: string
  display_name?: string
}

interface Props {
  value: string
  servers: ServerOption[]
  required: boolean
  inputCls: string
  onChange: (serverId: string) => void
}

export default function ServerPicker({ value, servers, required, inputCls, onChange }: Props) {
  const { t } = useI18n()

  return (
    <label className="flex min-w-0 flex-col gap-1">
      <span className="text-[11px] font-bold text-gray-500 dark:text-gray-300">
        {t('automation.cond.target_server_label')}
        {required ? ' *' : ''}
      </span>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className={`${inputCls} w-full ${required && !value ? 'border-amber-400/80 dark:border-amber-500/60' : ''}`}
      >
        <option value="">{t(required ? 'automation.cond.target_server_select' : 'automation.trigger.any_server')}</option>
        {servers.map((server) => (
          <option key={server.id} value={server.id}>{server.display_name || server.name}</option>
        ))}
        {value && !servers.some((server) => server.id === value) && <option value={value}>{value}</option>}
      </select>
    </label>
  )
}
