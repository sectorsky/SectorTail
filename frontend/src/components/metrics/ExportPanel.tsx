'use client'
/**
 * [第5回追加: 監査 Phase4 / 改修1, 10, 11] メトリクスエクスポートパネル。
 *
 * - CSV / JSON、粒度 (raw / 5m / 1h / 1d)、集計方法 (raw / mean)、
 *   タイムゾーン (現在の表示 TZ) を指定してダウンロードする。
 * - ダウンロード中 / 成功 / 失敗 / 権限不足 (403) / レート制限 (429) /
 *   セッション期限切れ (401) を日本語・英語の i18n メッセージで表示する。
 * - 列名・ファイル名はバックエンド側が lang パラメータで i18n 化する。
 */
import { useState } from 'react'
import { metricsApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'

type ExportState = 'idle' | 'downloading' | 'done' | 'error' | 'forbidden' | 'rate_limited' | 'expired'

export default function ExportPanel({
  serverId,
  rangeParams,
  timezone,
}: {
  serverId: string
  rangeParams: Record<string, string | number>
  timezone: string
}) {
  const { t, lang } = useI18n()
  const [format, setFormat] = useState<'csv' | 'json'>('csv')
  const [granularity, setGranularity] = useState<'raw' | '5m' | '1h' | '1d'>('raw')
  const [agg, setAgg] = useState<'raw' | 'mean'>('raw')
  const [state, setState] = useState<ExportState>('idle')
  const [message, setMessage] = useState('')

  const stateText: Record<ExportState, string> = {
    idle: '',
    downloading: t('analytics.export_state_downloading'),
    done: t('analytics.export_state_done'),
    error: t('analytics.export_state_error'),
    forbidden: t('analytics.export_state_forbidden'),
    rate_limited: t('analytics.export_state_rate_limited'),
    expired: t('analytics.export_state_expired'),
  }

  async function run() {
    setState('downloading')
    setMessage('')
    try {
      const res = await metricsApi.exportFile(serverId, {
        ...rangeParams, format, granularity, agg, tz: timezone,
        lang: lang.split('_')[0],
      })
      const cd: string = res.headers?.['content-disposition'] || ''
      const m = /filename="?([^";]+)"?/.exec(cd)
      const name = m?.[1] || `metrics.${format}`
      const url = URL.createObjectURL(res.data as Blob)
      const a = document.createElement('a')
      a.href = url
      a.download = name
      document.body.appendChild(a)
      a.click()
      a.remove()
      URL.revokeObjectURL(url)
      setState('done')
    } catch (e: any) {
      const status = e?.response?.status
      if (status === 403) setState('forbidden')
      else if (status === 429) setState('rate_limited')
      else if (status === 401) setState('expired')
      else {
        setState('error')
        setMessage(typeof e?.message === 'string' ? e.message : '')
      }
    }
  }

  return (
    <div className="card-puffy p-4 space-y-3">
      <h3 className="font-bold text-sm text-gray-700 dark:text-white">{t('analytics.export_title')}</h3>
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <label className="text-xs font-semibold text-gray-500">{t('analytics.export_format')}</label>
        <select value={format} onChange={e => setFormat(e.target.value as 'csv' | 'json')}
          className="px-2 py-1.5 rounded-lg border-2 border-pastel-blue/40 dark:bg-dream-surface dark:text-white text-xs font-bold">
          <option value="csv">CSV</option>
          <option value="json">JSON</option>
        </select>
        <label className="text-xs font-semibold text-gray-500">{t('analytics.export_granularity')}</label>
        <select value={granularity} onChange={e => setGranularity(e.target.value as any)}
          className="px-2 py-1.5 rounded-lg border-2 border-pastel-blue/40 dark:bg-dream-surface dark:text-white text-xs font-bold">
          <option value="raw">{t('analytics.granularity_raw')}</option>
          <option value="5m">{t('analytics.granularity_5m')}</option>
          <option value="1h">{t('analytics.granularity_1h')}</option>
          <option value="1d">{t('analytics.granularity_1d')}</option>
        </select>
        <select value={agg} onChange={e => setAgg(e.target.value as 'raw' | 'mean')}
          className="px-2 py-1.5 rounded-lg border-2 border-pastel-blue/40 dark:bg-dream-surface dark:text-white text-xs font-bold">
          <option value="raw">raw</option>
          <option value="mean">mean</option>
        </select>
        <button onClick={run} disabled={state === 'downloading'}
          className="px-4 py-1.5 rounded-xl bg-pastel-blue text-gray-700 text-xs font-bold shadow-btn disabled:opacity-50">
          {t('analytics.export_download')}
        </button>
      </div>
      {state !== 'idle' && (
        <p role="status" className={`text-xs font-semibold ${
          state === 'done' ? 'text-green-600' : state === 'downloading' ? 'text-gray-500' : 'text-red-500'
        }`}>
          {stateText[state]}{message ? ` (${message})` : ''}
        </p>
      )}
    </div>
  )
}
