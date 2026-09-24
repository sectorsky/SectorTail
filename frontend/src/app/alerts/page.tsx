'use client'
/**
 * [第4回追加: 監査 Phase2 / 改修1, 4] アラート設定画面。
 *
 * - サーバー単位の閾値ルールの一覧 / 作成 / 編集 / 削除 / 有効・無効切替。
 * - 通知チャネルは /api/alerts/capabilities が返す「設定済み」のものだけ
 *   選択可能 (未設定チャネルはモーダル内で disabled 表示)。
 * - menu.settings.write 権限を持つ場合は、SMTP / Webhook の通知チャネル設定
 *   (パスワード・URL はマスク表示、秘密情報は画面に平文表示しない) を併設する。
 * - 権限不足 / エラー / 空状態を i18n キーで明示する (改修9)。
 */
import { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import toast from 'react-hot-toast'
import { BellRing, History, Pencil, Plus, Power, Trash2 } from 'lucide-react'
import AppLayout from '@/components/layout/AppLayout'
import AlertRuleModal, { type AlertRuleFormData } from '@/components/alerts/AlertRuleModal'
import { alertApi, serverApi, settingsApi } from '@/lib/api'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'
import { PERM } from '@/lib/permissions'

interface Rule extends AlertRuleFormData { id: string }

const SECRET_KEYS = new Set(['alert_smtp_password', 'alert_webhook_url'])

export default function AlertsPage() {
  const { t } = useI18n()
  const { user, hasPermission } = useAuth()
  const isAdmin = user?.role === 'admin'
  const canWrite = isAdmin || hasPermission(PERM.ALERT_RULE_WRITE)
  const canSettings = isAdmin || hasPermission(PERM.MENU_SETTINGS_WRITE)

  const [rules, setRules] = useState<Rule[]>([])
  const [servers, setServers] = useState<{ id: string; name: string; display_name?: string }[]>([])
  const [channels, setChannels] = useState<Record<string, boolean>>({ web: true })
  const [view, setView] = useState<'loading' | 'ready' | 'empty' | 'error'>('loading')
  const [error, setError] = useState('')
  const [editing, setEditing] = useState<Rule | null>(null)
  const [modalOpen, setModalOpen] = useState(false)
  const [channelSettings, setChannelSettings] = useState<Record<string, string>>({})

  const load = useCallback(async () => {
    setView('loading')
    try {
      const [r, c, s] = await Promise.all([
        alertApi.listRules(), alertApi.capabilities(), serverApi.list(),
      ])
      setRules(r.data)
      setChannels(c.data.channels || { web: true })
      setServers(s.data)
      setView(r.data.length === 0 ? 'empty' : 'ready')
    } catch (e) {
      setView('error')
      setError(extractErrorMessage(e, t('alerts.error_load'), t))
    }
  }, [t])

  useEffect(() => { load() }, [load])

  useEffect(() => {
    if (!canSettings) return
    settingsApi.get().then(r => {
      const keys = [
        'alert_smtp_host', 'alert_smtp_port', 'alert_smtp_user', 'alert_smtp_password',
        'alert_smtp_from', 'alert_smtp_to', 'alert_smtp_tls', 'alert_webhook_url',
      ]
      const out: Record<string, string> = {}
      keys.forEach(k => { out[k] = r.data[k] ?? '' })
      setChannelSettings(out)
    }).catch(() => {})
  }, [canSettings])

  const saveRule = async (data: AlertRuleFormData) => {
    try {
      if (editing?.id) await alertApi.updateRule(editing.id, data)
      else await alertApi.createRule(data)
      toast.success(t('alerts.rule_saved'))
      setModalOpen(false)
      setEditing(null)
      load()
    } catch (e) {
      toast.error(extractErrorMessage(e, t('alerts.save_error'), t))
    }
  }

  const removeRule = async (rule: Rule) => {
    if (!window.confirm(t('alerts.confirm_delete', { name: rule.name || rule.metric }))) return
    try {
      await alertApi.deleteRule(rule.id)
      toast.success(t('alerts.rule_deleted'))
      load()
    } catch (e) {
      toast.error(extractErrorMessage(e, t('alerts.save_error'), t))
    }
  }

  const toggleRule = async (rule: Rule) => {
    try {
      await alertApi.toggleRule(rule.id)
      load()
    } catch (e) {
      toast.error(extractErrorMessage(e, t('alerts.save_error'), t))
    }
  }

  const saveChannelSettings = async () => {
    try {
      // マスク表示 (********) のままの秘密項目は送信しない (バックエンドで既存値維持)。
      await settingsApi.update(channelSettings)
      toast.success(t('alerts.settings_saved'))
      load()
    } catch (e) {
      toast.error(extractErrorMessage(e, t('alerts.save_error'), t))
    }
  }

  const sevColor: Record<string, string> = {
    info: 'bg-pastel-blue text-gray-700',
    warning: 'bg-pastel-yellow text-gray-700',
    critical: 'bg-red-200 text-red-800',
  }

  const inputCls = 'w-full rounded-xl border-2 border-pastel-blue/40 px-3 py-2 text-sm font-semibold dark:bg-dream-surface dark:text-white dark:border-dream-border focus:outline-none'

  return (
    <AppLayout requiredPermission="menu.alerts.read" title={t('alerts.title_rules')}>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="flex items-center gap-2 text-xl font-black text-gray-800 dark:text-white">
            <BellRing size={22} /> {t('alerts.title_rules')}
          </h1>
          <div className="ml-auto flex gap-2">
            <Link
              href="/alerts/incidents"
              className="flex items-center gap-1 rounded-xl bg-white px-3 py-2 text-sm font-bold text-gray-600 shadow-btn dark:bg-dream-surface dark:text-gray-300"
            >
              <History size={16} /> {t('alerts.title_incidents')}
            </Link>
            {canWrite && (
              <button
                onClick={() => { setEditing(null); setModalOpen(true) }}
                className="flex items-center gap-1 rounded-xl bg-gradient-to-r from-pastel-blue to-pastel-pink px-3 py-2 text-sm font-black text-gray-800 shadow-btn"
              >
                <Plus size={16} /> {t('alerts.create_rule')}
              </button>
            )}
          </div>
        </div>

        {view === 'loading' && <p className="text-sm font-semibold text-gray-400">{t('common.loading')}</p>}
        {view === 'error' && (
          <div className="card-puffy p-6 text-center text-sm font-bold text-red-500" role="alert">{error}</div>
        )}
        {view === 'empty' && (
          <div className="card-puffy p-10 text-center">
            <p className="font-black text-gray-500 dark:text-gray-300">{t('alerts.empty_rules')}</p>
            <p className="mt-1 text-sm text-gray-400">{t('alerts.empty_rules_desc')}</p>
          </div>
        )}
        {view === 'ready' && (
          <div className="space-y-3">
            {rules.map(rule => (
              <div key={rule.id} className={`card-puffy flex flex-wrap items-center gap-3 p-4 ${rule.is_enabled ? '' : 'opacity-60'}`}>
                <span className={`rounded-full px-2 py-0.5 text-[11px] font-black ${sevColor[rule.severity] || sevColor.warning}`}>
                  {t(`alerts.severity_${rule.severity}`)}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate font-black text-gray-800 dark:text-white">{rule.name || t(`alerts.metric_${rule.metric}`)}</p>
                  <p className="text-xs font-semibold text-gray-400">
                    {t(`alerts.metric_${rule.metric}`)} {t(`alerts.op_${rule.operator}`)} {rule.threshold}{rule.unit}
                    {rule.recover_threshold != null && ` / ${t('alerts.recover_short')} ${rule.recover_threshold}${rule.unit}`}
                    {rule.duration_seconds > 0 && ` / ${t('alerts.duration_short', { seconds: rule.duration_seconds })}`}
                    {' / '}{rule.server_id ? (servers.find(s => s.id === rule.server_id)?.display_name || servers.find(s => s.id === rule.server_id)?.name || '') : t('alerts.server_all')}
                  </p>
                </div>
                <div className="flex gap-1">
                  {(rule.channels || []).map(ch => (
                    <span key={ch} className="rounded-full bg-gray-100 px-2 py-0.5 text-[10px] font-bold text-gray-500 dark:bg-dream-border dark:text-gray-300">
                      {t(`alerts.channel_${ch}`)}
                    </span>
                  ))}
                </div>
                {canWrite && (
                  <div className="flex items-center gap-1">
                    <button onClick={() => toggleRule(rule)} aria-pressed={rule.is_enabled} title={rule.is_enabled ? t('alerts.disable') : t('alerts.enable')} className="rounded-xl p-2 hover:bg-gray-100 dark:hover:bg-dream-border">
                      <Power size={16} className={rule.is_enabled ? 'text-green-500' : 'text-gray-400'} />
                    </button>
                    <button onClick={() => { setEditing(rule); setModalOpen(true) }} title={t('alerts.edit_rule')} className="rounded-xl p-2 hover:bg-gray-100 dark:hover:bg-dream-border">
                      <Pencil size={16} className="text-gray-500" />
                    </button>
                    <button onClick={() => removeRule(rule)} title={t('alerts.delete_rule')} className="rounded-xl p-2 hover:bg-red-50 dark:hover:bg-red-900/30">
                      <Trash2 size={16} className="text-red-400" />
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}

        {canSettings && (
          <div className="card-puffy p-6">
            <h2 className="mb-1 font-black text-gray-800 dark:text-white">{t('alerts.channel_settings_title')}</h2>
            <p className="mb-4 text-xs text-gray-400">{t('alerts.settings_hint')}</p>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              {([
                ['alert_smtp_host', 'text'], ['alert_smtp_port', 'text'],
                ['alert_smtp_user', 'text'], ['alert_smtp_password', 'password'],
                ['alert_smtp_from', 'text'], ['alert_smtp_to', 'text'],
                ['alert_webhook_url', 'password'],
              ] as const).map(([key, type]) => (
                <div key={key}>
                  <label className="mb-1 block text-xs font-black text-gray-500 dark:text-gray-300">{t(`alerts.set_${key}`)}</label>
                  <input
                    type={type} className={inputCls} autoComplete="new-password"
                    value={channelSettings[key] ?? ''}
                    onChange={e => setChannelSettings(s => ({ ...s, [key]: e.target.value }))}
                  />
                </div>
              ))}
              <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300">
                <input
                  type="checkbox"
                  checked={(channelSettings.alert_smtp_tls ?? 'true') === 'true'}
                  onChange={e => setChannelSettings(s => ({ ...s, alert_smtp_tls: e.target.checked ? 'true' : 'false' }))}
                />
                {t('alerts.set_alert_smtp_tls')}
              </label>
            </div>
            <div className="mt-4 flex justify-end">
              <button onClick={saveChannelSettings} className="rounded-xl bg-gradient-to-r from-pastel-blue to-pastel-pink px-4 py-2 text-sm font-black text-gray-800 shadow-btn">
                {t('common.save')}
              </button>
            </div>
          </div>
        )}
      </div>

      {modalOpen && (
        <AlertRuleModal
          servers={servers}
          availableChannels={channels}
          initial={editing ?? undefined}
          isAdmin={isAdmin}
          onClose={() => { setModalOpen(false); setEditing(null) }}
          onSubmit={saveRule}
        />
      )}
    </AppLayout>
  )
}
