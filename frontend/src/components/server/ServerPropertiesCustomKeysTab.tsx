'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom server.properties key-value editor tab component.
 * JA: server.properties のカスタム項目（未知のキーと値）の編集・削除を行うタブコンポーネント。
 */

import React, { useState } from 'react'
import { Plus, Trash2 } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  customKeys: Record<string, string>
  onAdd: (key: string, value: string) => void
  onDelete: (key: string) => void
  inputCls: string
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
  inputCls,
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
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="text-[11px] font-bold text-gray-500 dark:text-gray-400">
          {t('server_properties.common_keys_label')}
        </span>
        {COMMON_CUSTOM_KEYS.map((item) => (
          <button
            key={item.key}
            type="button"
            disabled={disabled}
            onClick={() => {
              setNewKey(item.key)
              if (!newVal.trim() && item.defaultVal) setNewVal(item.defaultVal)
            }}
            className="rounded-xl border border-pastel-blue/40 bg-white px-2 py-0.5 font-mono text-[10.5px] font-bold text-gray-700 hover:bg-pastel-blue/15 disabled:opacity-45 dark:border-dream-border dark:bg-dream-surface dark:text-dream-neon-blue"
          >
            {item.key}
          </button>
        ))}
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-5 gap-2 items-center">
        <input
          type="text"
          placeholder={t('server_properties.custom_key_name')}
          value={newKey}
          onChange={(e) => setNewKey(e.target.value)}
          disabled={disabled}
          className={`sm:col-span-2 disabled:opacity-50 ${inputCls}`}
        />
        <input
          type="text"
          placeholder={t('server_properties.custom_key_val')}
          value={newVal}
          onChange={(e) => setNewVal(e.target.value)}
          disabled={disabled}
          className={`sm:col-span-2 disabled:opacity-50 ${inputCls}`}
        />
        <button
          type="button"
          onClick={handleAdd}
          disabled={disabled}
          className="btn-puffy px-3 py-2 text-xs font-bold text-gray-700 dark:text-white flex items-center justify-center gap-1 disabled:opacity-40"
        >
          <Plus size={14} />
          {t('server_properties.add_custom_key')}
        </button>
      </div>

      <div className="divide-y divide-pastel-blue/10 dark:divide-dream-border/30">
        {Object.keys(customKeys).length === 0 ? (
          <p className="text-xs text-gray-400 dark:text-gray-500 py-4 text-center">
            {t('server_properties.empty_custom')}
          </p>
        ) : (
          Object.entries(customKeys).map(([k, val]) => (
            <div key={k} className="py-2.5 flex items-center justify-between gap-3">
              <div className="flex-1 font-mono text-xs text-gray-700 dark:text-gray-300 truncate">
                <span className="font-bold">{k}</span> = <span>{val}</span>
              </div>
              <button
                type="button"
                onClick={() => onDelete(k)}
                disabled={disabled}
                className="p-1.5 text-pastel-pink hover:bg-pastel-pink/10 rounded-lg transition disabled:opacity-40"
                title={t('server_properties.delete_custom_key')}
              >
                <Trash2 size={15} />
              </button>
            </div>
          ))
        )}
      </div>
    </div>
  )
}
