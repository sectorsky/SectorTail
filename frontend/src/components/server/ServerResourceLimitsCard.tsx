'use client'

/**
 * EN: Server process hard resource limits card managing RSS physical memory cap and CPU quota watchdog.
 * JA: 物理メモリ（RSS）上限およびCPUクォータによる暴走保護を管理するリソース制限設定カード。
 */

import React, { useState, useEffect } from 'react'
import { Cpu, Save, ShieldAlert } from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

interface Props {
  serverId: string | number
  memoryMaxMb?: number | null
  cpuQuotaPercent?: number | null
  serverType?: string
  onSaved?: (mem: number | null, cpu: number | null) => void
}

const INPUT_CLS =
  'w-full px-4 py-2 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white text-sm font-semibold'

export default function ServerResourceLimitsCard({
  serverId,
  memoryMaxMb,
  cpuQuotaPercent,
  serverType,
  onSaved,
}: Props) {
  const { t } = useI18n()
  const [memVal, setMemVal] = useState<string>('')
  const [cpuVal, setCpuVal] = useState<string>('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    setMemVal(memoryMaxMb ? String(memoryMaxMb) : '')
    setCpuVal(cpuQuotaPercent ? String(cpuQuotaPercent) : '')
  }, [memoryMaxMb, cpuQuotaPercent])

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    try {
      const parsedMem = memVal.trim() ? parseInt(memVal.trim(), 10) : null
      const parsedCpu = cpuVal.trim() ? parseInt(cpuVal.trim(), 10) : null

      const payload = {
        memory_max_mb: parsedMem && parsedMem > 0 ? parsedMem : null,
        cpu_quota_percent: parsedCpu && parsedCpu > 0 ? parsedCpu : null,
      }

      await serverApi.updateResourceLimits(serverId, payload)
      toast.success(t('resource_limits.saved'))
      if (onSaved) onSaved(payload.memory_max_mb, payload.cpu_quota_percent)
    } catch (err) {
      toast.error(extractErrorMessage(err, t('resource_limits.save_failed')))
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="card-puffy p-6 space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="font-black text-gray-800 dark:text-white text-xl flex items-center gap-2">
            <Cpu size={20} className="text-pastel-blue" />
            {t('resource_limits.title')}
          </h2>
          <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
            {t('resource_limits.subtitle')}
          </p>
        </div>
      </div>

      <div className="flex items-start gap-2.5 p-3 rounded-2xl bg-pastel-blue/10 border border-pastel-blue/20 text-xs text-gray-600 dark:text-gray-300">
        <ShieldAlert size={16} className="text-pastel-blue shrink-0 mt-0.5" />
        <p className="leading-relaxed">
          {t('resource_limits.rss_hint')}
        </p>
      </div>

      <form onSubmit={handleSave} className="space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="text-xs font-bold text-gray-700 dark:text-gray-300 block mb-1">
              {t('resource_limits.rss_limit')}
            </label>
            <input
              type="number"
              min="0"
              step="128"
              value={memVal}
              onChange={(e) => setMemVal(e.target.value)}
              placeholder="e.g. 4096 (MB)"
              className={INPUT_CLS}
            />
          </div>

          <div>
            <label className="text-xs font-bold text-gray-700 dark:text-gray-300 block mb-1">
              {t('resource_limits.cpu_quota')}
            </label>
            <input
              type="number"
              min="0"
              step="50"
              value={cpuVal}
              onChange={(e) => setCpuVal(e.target.value)}
              placeholder="e.g. 200 (%)"
              className={INPUT_CLS}
            />
            <p className="text-[11px] text-gray-400 dark:text-gray-500 mt-1">
              {t('resource_limits.cpu_quota_hint')}
            </p>
          </div>
        </div>

        <div className="flex justify-end pt-2">
          <button
            type="submit"
            disabled={saving}
            className="btn-puffy px-4 py-2 text-xs font-bold text-gray-700 dark:text-white flex items-center gap-1.5 disabled:opacity-50"
          >
            <Save size={14} />
            {saving ? t('resource_limits.saving') : t('resource_limits.save_btn')}
          </button>
        </div>
      </form>
    </div>
  )
}
