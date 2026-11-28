// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing server.properties state, dirty key computation, range validation, and saves.
 * JA: server.properties の状態管理、変更差分抽出、数値範囲検証、および保存処理を担うカスタムフック。
 */

import { useCallback, useEffect, useMemo, useState } from 'react'
import toast from 'react-hot-toast'

import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import { areFlatRecordsEqual } from '@/lib/serverSettings'
import { extractErrorMessage } from '@/lib/utils'

export interface PropertySpec {
  key: string
  category: 'gameplay' | 'world' | 'network'
  type: 'bool' | 'enum' | 'int' | 'string' | 'boolean' | 'integer'
  options?: string[]
  default?: unknown
  min?: number
  max?: number
}

export interface PropertiesResponse {
  edition: string
  server_type: string
  has_game_properties: boolean
  is_proxy: boolean
  config_file?: string
  properties: Record<string, string | boolean | number>
  schema: PropertySpec[]
  custom_properties: Record<string, string>
}

export function useServerGameProperties(
  serverId: string | number,
  isProxy: boolean,
  onDirtyChange?: (dirty: boolean) => void,
) {
  const { t } = useI18n()
  const [data, setData] = useState<PropertiesResponse | null>(null)
  const [values, setValues] = useState<Record<string, unknown>>({})
  const [customKeys, setCustomKeys] = useState<Record<string, string>>({})
  const [deletedCustomKeys, setDeletedCustomKeys] = useState<string[]>([])
  const [baseline, setBaseline] = useState<{
    props: Record<string, unknown>
    custom: Record<string, string>
  }>({ props: {}, custom: {} })
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)

  const loadProperties = useCallback(async () => {
    if (isProxy) {
      setLoading(false)
      return
    }
    setLoading(true)
    try {
      const res = await serverApi.getProperties(serverId)
      const props = (res.data?.properties || {}) as Record<string, unknown>
      const custom = (res.data?.custom_properties || {}) as Record<string, string>
      setData(res.data as PropertiesResponse)
      setValues(props)
      setCustomKeys(custom)
      setDeletedCustomKeys([])
      setBaseline({ props, custom })
    } catch (err) {
      toast.error(extractErrorMessage(err, t('server_properties.save_failed'), t))
    } finally {
      setLoading(false)
    }
  }, [serverId, isProxy, t])

  useEffect(() => {
    void loadProperties()
  }, [loadProperties])

  const validationErrors = useMemo(() => {
    const errors: Record<string, string> = {}
    for (const spec of data?.schema || []) {
      const isInt = spec.type === 'int' || spec.type === 'integer'
      if (!isInt) continue
      const raw = values[spec.key]
      const str = raw === undefined || raw === null ? '' : String(raw).trim()
      if (!str || !/^-?\d+$/.test(str)) {
        errors[spec.key] = t('server_properties.invalid_int')
        continue
      }
      const num = Number(str)
      if (typeof spec.min === 'number' && num < spec.min) {
        errors[spec.key] = t('server_properties.range_error', {
          min: spec.min,
          max: spec.max ?? '',
        })
      } else if (typeof spec.max === 'number' && num > spec.max) {
        errors[spec.key] = t('server_properties.range_error', {
          min: spec.min ?? '',
          max: spec.max,
        })
      }
    }
    return errors
  }, [data?.schema, values, t])

  const hasValidationError = Object.keys(validationErrors).length > 0

  const isDirty =
    !isProxy &&
    (deletedCustomKeys.length > 0 ||
      !areFlatRecordsEqual(values, baseline.props) ||
      !areFlatRecordsEqual(customKeys, baseline.custom))

  useEffect(() => {
    onDirtyChange?.(isDirty)
  }, [isDirty, onDirtyChange])

  const handleSave = async () => {
    if (hasValidationError || saving) return
    setSaving(true)
    try {
      // EN: Submit only modified schema keys and edited custom keys to preserve unrelated file entries.
      // JA: 未編集の項目を不用意に上書きしないよう、変更されたスキーマ項目およびカスタムキーのみを送信する。
      const changedUpdates: Record<string, unknown> = {}
      for (const [key, val] of Object.entries(values)) {
        if (String(val ?? '') !== String(baseline.props[key] ?? '')) {
          changedUpdates[key] = val
        }
      }
      for (const [key, val] of Object.entries(customKeys)) {
        if (String(val ?? '') !== String(baseline.custom[key] ?? '')) {
          changedUpdates[key] = val
        }
      }
      await serverApi.updateProperties(serverId, changedUpdates, deletedCustomKeys)
      setBaseline({ props: { ...values }, custom: { ...customKeys } })
      setDeletedCustomKeys([])
      toast.success(t('server_properties.saved'))
    } catch (err) {
      toast.error(extractErrorMessage(err, t('server_properties.save_failed'), t))
    } finally {
      setSaving(false)
    }
  }

  const handleDiscard = () => {
    setValues({ ...baseline.props })
    setCustomKeys({ ...baseline.custom })
    setDeletedCustomKeys([])
    toast.success(t('server_settings.discard_done'))
  }

  const applyPreset = (presetValues: Record<string, string | boolean | number>) => {
    const schemaKeys = new Set((data?.schema || []).map((s) => s.key))
    setValues((prev) => {
      const next = { ...prev }
      for (const [k, v] of Object.entries(presetValues)) {
        if (schemaKeys.has(k)) {
          next[k] = v
        }
      }
      return next
    })
  }

  return {
    data,
    values,
    setValues,
    customKeys,
    setCustomKeys,
    deletedCustomKeys,
    setDeletedCustomKeys,
    baseline,
    loading,
    saving,
    isDirty,
    validationErrors,
    hasValidationError,
    handleSave,
    handleDiscard,
    applyPreset,
  }
}
