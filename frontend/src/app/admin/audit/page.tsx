'use client';

/**
 * EN: Security audit log viewer page for inspecting administrative events and system actions.
 * JA: 管理者操作およびシステムイベント履歴を検査するセキュリティ監査ログビューアページ。
 */

import { useEffect, useState } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import { auditApi } from '@/lib/api'
import { ClipboardList, RefreshCw, Search } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'
import { AuditActionIcon } from '@/components/icons/semanticIcons'

export default function AuditPage() {
  const { t } = useI18n()
  const { formatDateTZ, timezone } = useAppSettings()
  const [logs, setLogs]       = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  //  キーワードフィルタ (対象 / 実行者 / アクション名で検索)
  const [keyword, setKeyword] = useState('')
  const [action, setAction] = useState('')
  const [actions, setActions] = useState<string[]>([])

  const load = async () => {
    setLoading(true)
    try {
      const params: Record<string, string> = {}
      if (keyword.trim()) params.keyword = keyword.trim()
      if (action) params.action = action
      const res = await auditApi.list(200, params)
      setLogs(res.data)
    } catch {} finally { setLoading(false) }
  }

  useEffect(() => {
    load()
    auditApi.actions().then(res => {
      const values = Array.isArray(res.data) ? res.data : (res.data.actions ?? [])
      setActions(values.filter((value: unknown): value is string => typeof value === 'string' && value.length > 0))
    }).catch(() => setActions([]))
  }, [])

  useEffect(() => {
    load()
  }, [action])

  // 監査アクションラベルをi18nから取得
  const getActionLabel = (action: string): string => {
    // バックエンドが記録するアクション名は
    //   "user.create" / "role.server_scope.update" のようなドット区切りと
    //   "server_create" のようなアンダースコア区切りが混在している。
    // t() はキーをドットでネスト探索するため、ドットをそのまま渡すと
    // 辞書キーに一致せず生のキー文字列が表示されていた。
    // そのため辞書ルックアップ前にドットをアンダースコアへ正規化する。
    const key = `audit.actions.${action.replace(/\./g, '_')}`
    const val = t(key)
    // t() がキーをそのまま返した場合はアクション名をそのまま使う
    return val === key ? action : val
  }

  return (
    <AppLayout requiredPermission="menu.audit.read" title={t('audit.title')}>
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <p className="text-sm text-gray-500 font-semibold">{logs.length} {t('audit.log_count')}</p>
            <span className="inline-flex items-center gap-1 text-xs text-gray-400 font-semibold bg-gray-100 dark:bg-dream-surface px-2.5 py-0.5 rounded-full">
              <YumekawaIcon name="pin" tone="pink" size={13} />
              <span>{timezone}</span>
            </span>
          </div>
          <button
            onClick={load}
            className="p-2.5 rounded-xl bg-white dark:bg-dream-surface border border-pastel-blue/30 shadow-sm"
            title={t('common.refresh')}
          >
            <RefreshCw size={16} className={`text-gray-500 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>

        {/* EN: Responsive keyword/action filter bar wrapping inputs nicely on narrow screens while keeping one row on `sm+`.
            JA: 狭幅では検索入力とフィルタを折り返し、`sm` 以上では 1 行に並べるキーワード・操作フィルタ欄。 */}
        <div className="card-puffy flex flex-wrap items-center gap-3 p-3">
          <Search size={16} className="flex-shrink-0 text-gray-400" />
          <input
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter') load() }}
            placeholder={t('common.search')}
            className="min-w-0 flex-1 basis-full sm:basis-auto rounded-xl border-2 border-pastel-blue/40 px-3 py-2 text-sm focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
          />
          <select
            value={action}
            onChange={(e) => setAction(e.target.value)}
            aria-label={t('audit.action_filter.label')}
            className="min-w-0 flex-1 sm:flex-none rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm font-semibold text-gray-700 focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
          >
            <option value="">{t('audit.action_filter.all')}</option>
            {actions.map(value => <option key={value} value={value}>{getActionLabel(value)}</option>)}
          </select>
          <button onClick={load} className="btn-puffy shrink-0 px-4 py-2 text-sm font-bold text-gray-700">
            {t('common.search')}
          </button>
        </div>

        <div className="card-puffy p-4">
          {loading ? (
            <div className="text-center py-10 text-gray-400">{t('common.loading')}</div>
          ) : logs.length === 0 ? (
            <div className="text-center py-10">
              <ClipboardList size={40} className="mx-auto mb-2 text-gray-300" />
              <p className="text-gray-400">{t('audit.no_logs')}</p>
            </div>
          ) : (
            /**
 * EN: Header table layout with horizontal scroll container for responsive mobile displays.
 * JA: モバイル表示対応のため横スクロールコンテナを備えたヘッダー付きテーブルレイアウト。
 */
            <div className="overflow-x-auto">
              <div className="overflow-y-auto max-h-[600px] min-w-[640px]">
                <table className="w-full text-sm">
                  <thead className="sticky top-0 z-10 bg-white dark:bg-dream-surface">
                    <tr className="border-b-2 border-pastel-blue/30 text-left text-xs font-black text-gray-500 dark:text-gray-300">
                      <th className="px-4 py-2 whitespace-nowrap">{t('audit.header_action')}</th>
                      <th className="px-4 py-2 whitespace-nowrap">{t('audit.header_actor')}</th>
                      <th className="px-4 py-2">{t('audit.header_target')}</th>
                      <th className="px-4 py-2 whitespace-nowrap">{t('audit.header_ip')}</th>
                      <th className="px-4 py-2 text-right whitespace-nowrap">{t('audit.header_time')}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {logs.map(log => (
                      <tr
                        key={log.id}
                        className="border-b border-pastel-blue/10 hover:bg-pastel-blue/5 dark:hover:bg-dream-surface transition-colors align-top"
                      >
                        <td className="px-4 py-3 font-bold text-gray-700 dark:text-white whitespace-nowrap">
                          <span className="inline-flex items-center gap-1.5">
                            <AuditActionIcon action={log.action} size={15} />
                            <span>{getActionLabel(log.action)}</span>
                          </span>
                        </td>
                        <td className="px-4 py-3 text-xs font-semibold text-gray-400 whitespace-nowrap">
                          {log.actor_name || t('common.unknown')}
                        </td>
                        <td className="px-4 py-3 text-gray-500 dark:text-gray-400">
                          {log.target && (
                            <span className="font-semibold text-gray-600 dark:text-gray-300">{log.target}</span>
                          )}
                          {log.detail && (
                            <span className="ml-2 text-xs break-all">{log.detail}</span>
                          )}
                        </td>
                        <td className="px-4 py-3 text-xs text-gray-400 whitespace-nowrap">
                          {log.ip_address}
                        </td>
                        {/* タイムゾーン設定に従い表示 */}
                        <td className="px-4 py-3 text-xs text-gray-400 text-right font-semibold whitespace-nowrap">
                          {formatDateTZ(log.timestamp)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </div>
    </AppLayout>
  )
}
