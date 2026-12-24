'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom server.properties key-value editor tab component.
 * JA: server.properties のカスタム項目（未知のキーと値）の編集・削除を行うタブコンポーネント。
 */

import { useState } from 'react'
import { Plus, Trash2 } from 'lucide-react'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import { cn } from '@/lib/utils'

interface Props {
  customKeys: Record<string, string>
  onAdd: (key: string, value: string) => void
  onDelete: (key: string) => void
  disabled?: boolean
}

const COMMON_CUSTOM_KEYS: readonly { key: string; defaultVal: string }[] = [
  { key: 'simulation-distance', defaultVal: '10' },
  { key: 'enforce-secure-profile', defaultVal: 'true' },
  { key: 'resource-pack', defaultVal: '' },
  { key: 'resource-pack-sha1', defaultVal: '' },
  { key: 'hide-online-players', defaultVal: 'false' },
]

export default function ServerPropertiesCustomKeysTab({
  customKeys,
  onAdd,
  onDelete,
  disabled = false,
}: Props) {
  const { t } = useI18n()
  const [newKey, setNewKey] = useState('')
  const [newVal, setNewVal] = useState('')

  const handleAdd = () => {
    if (disabled) return
    const k = newKey.trim()
    if (!k) return
    onAdd(k, newVal)
    setNewKey('')
    setNewVal('')
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-sm font-bold text-gray-600 dark:text-gray-300">{t('server_properties.common_keys_label')}</span>
        {COMMON_CUSTOM_KEYS.map((item) => (
          <button
            key={item.key}
            type="button"
            disabled={disabled}
            onClick={() => {
              setNewKey(item.key)
              if (!newVal.trim() && item.defaultVal) setNewVal(item.defaultVal)
            }}
            className="btn-plain min-h-10 px-3 font-mono text-sm disabled:opacity-50"
          >
            {item.key}
          </button>
        ))}
      </div>
      <div className="grid items-end gap-3 sm:grid-cols-[1fr_1fr_auto]">
        <Field label={t('server_properties.custom_key_name')}>
          <input value={newKey} onChange={(e) => setNewKey(e.target.value)} disabled={disabled} className={cn(INPUT_CLASS, 'font-mono text-sm')} />
        </Field>
        <Field label={t('server_properties.custom_key_val')}>
          <input value={newVal} onChange={(e) => setNewVal(e.target.value)} disabled={disabled} className={cn(INPUT_CLASS, 'font-mono text-sm')} />
        </Field>
        <button type="button" onClick={handleAdd} disabled={disabled || !newKey.trim()} className="btn-plain inline-flex min-h-11 items-center justify-center gap-2 px-4 text-sm disabled:opacity-50">
          <Plus size={17} aria-hidden="true" /> {t('server_properties.add_custom_key')}
        </button>
      </div>
      {Object.keys(customKeys).length === 0 ? (
        <p className="text-sm text-gray-600 dark:text-gray-300">{t('server_properties.empty_custom')}</p>
      ) : (
        <ul className="space-y-1.5">
          {Object.entries(customKeys).map(([key, value]) => (
            <li key={key} className="flex items-center gap-3 rounded-2xl bg-white/70 py-1 pl-4 pr-1 dark:bg-dream-surface/70">
              <code className="min-w-0 flex-1 break-all text-sm text-gray-800 dark:text-gray-100"><b>{key}</b> = {value}</code>
              <button type="button" onClick={() => onDelete(key)} disabled={disabled} aria-label={`${key}: ${t('common.delete')}`} title={t('common.delete')} className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl text-red-600 hover:bg-red-50 disabled:opacity-40 dark:text-red-300 dark:hover:bg-red-500/10">
                <Trash2 size={17} aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
