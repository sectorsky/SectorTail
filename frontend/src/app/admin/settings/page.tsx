'use client'
import { useEffect, useState, useCallback } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import { Globe, Save, Clock, Bell, Link } from 'lucide-react'
import toast from 'react-hot-toast'
import axios from 'axios'
import Cookies from 'js-cookie'

// API base
function getApiBase() {
  if (process.env.NEXT_PUBLIC_API_URL) return process.env.NEXT_PUBLIC_API_URL
  if (typeof window === 'undefined') return 'http://localhost:11443'
  return `${window.location.protocol}//${window.location.hostname}:11443`
}

const api = axios.create({ baseURL: `${getApiBase()}/api`, timeout: 15000 })
api.interceptors.request.use(cfg => {
  const t = Cookies.get('token'); if (t) cfg.headers.Authorization = `Bearer ${t}`; return cfg
})

interface Settings {
  timezone: string
  discord_webhook_url: string
  backup_max_count: string
  metrics_interval_seconds: string
  auto_restart_on_crash: string
}

const COMMON_TZ = [
  'Asia/Tokyo', 'Asia/Seoul', 'Asia/Shanghai', 'Asia/Singapore',
  'Asia/Taipei', 'Asia/Bangkok', 'Asia/Jakarta',
  'Europe/London', 'Europe/Paris', 'Europe/Berlin', 'Europe/Moscow',
  'America/New_York', 'America/Chicago', 'America/Los_Angeles',
  'America/Sao_Paulo', 'Australia/Sydney', 'Pacific/Auckland', 'UTC',
]

export default function AdminSettingsPage() {
  const [settings, setSettings] = useState<Settings>({
    timezone: 'Asia/Tokyo',
    discord_webhook_url: '',
    backup_max_count: '10',
    metrics_interval_seconds: '10',
    auto_restart_on_crash: 'true',
  })
  const [allTimezones, setAllTimezones] = useState<string[]>(COMMON_TZ)
  const [saving, setSaving] = useState(false)
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    try {
      const [settingsRes, tzRes] = await Promise.all([
        api.get('/settings/'),
        api.get('/settings/timezones'),
      ])
      setSettings(settingsRes.data)
      setAllTimezones(tzRes.data.timezones || COMMON_TZ)
    } catch {
      toast.error('設定の読み込みに失敗しました')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  const save = async () => {
    setSaving(true)
    try {
      await api.patch('/settings/', settings)
      toast.success('設定を保存しました')
    } catch {
      toast.error('保存に失敗しました')
    } finally {
      setSaving(false)
    }
  }

  const set = (key: keyof Settings, val: string) =>
    setSettings(prev => ({ ...prev, [key]: val }))

  return (
    <AppLayout title="全体設定">
      {loading ? (
        <div className="text-center py-20 text-gray-400">読み込み中...</div>
      ) : (
        <div className="max-w-2xl space-y-6">

          {/* タイムゾーン設定 */}
          <div className="card-puffy p-6">
            <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4 flex items-center gap-2">
              <Globe size={22} className="text-pastel-blue" /> タイムゾーン設定
            </h2>
            <p className="text-gray-500 text-sm mb-4">
              ログ・解析・スケジュールに使用するタイムゾーンを選択してください。
            </p>
            <div className="space-y-2">
              <label className="block text-sm font-bold text-gray-700 dark:text-white">
                タイムゾーン
              </label>
              <select
                value={settings.timezone}
                onChange={e => set('timezone', e.target.value)}
                className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white font-semibold"
              >
                <optgroup label="よく使われるタイムゾーン">
                  {COMMON_TZ.map(tz => (
                    <option key={tz} value={tz}>{tz}</option>
                  ))}
                </optgroup>
                <optgroup label="その他">
                  {allTimezones.filter(tz => !COMMON_TZ.includes(tz)).map(tz => (
                    <option key={tz} value={tz}>{tz}</option>
                  ))}
                </optgroup>
              </select>
              <p className="text-xs text-gray-400">
                現在のタイムゾーン: <span className="font-mono font-bold">{settings.timezone}</span>
              </p>
            </div>
          </div>

          {/* バックアップ・メトリクス設定 */}
          <div className="card-puffy p-6">
            <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4 flex items-center gap-2">
              <Clock size={22} className="text-pastel-blue" /> バックアップ・メトリクス
            </h2>
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                  最大バックアップ保持数
                </label>
                <input
                  type="number"
                  value={settings.backup_max_count}
                  onChange={e => set('backup_max_count', e.target.value)}
                  min={1} max={100}
                  className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white font-semibold"
                />
              </div>
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                  メトリクス収集間隔（秒）
                </label>
                <input
                  type="number"
                  value={settings.metrics_interval_seconds}
                  onChange={e => set('metrics_interval_seconds', e.target.value)}
                  min={5} max={3600}
                  className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white font-semibold"
                />
              </div>
              <div className="flex items-center gap-3">
                <input
                  type="checkbox"
                  id="auto-restart"
                  checked={settings.auto_restart_on_crash === 'true'}
                  onChange={e => set('auto_restart_on_crash', e.target.checked ? 'true' : 'false')}
                  className="w-4 h-4 accent-blue-400"
                />
                <label htmlFor="auto-restart" className="text-sm font-bold text-gray-700 dark:text-white">
                  クラッシュ時に自動再起動
                </label>
              </div>
            </div>
          </div>

          {/* Discord Webhook */}
          <div className="card-puffy p-6">
            <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4 flex items-center gap-2">
              <Bell size={22} className="text-pastel-pink" /> Discord Webhook（グローバル）
            </h2>
            <p className="text-sm text-gray-500 mb-3">
              全サーバーのイベント通知に使用するWebhook URLを設定します。<br />
              各サーバー個別の設定はサーバー設定ページで行えます。
            </p>
            <input
              type="text"
              value={settings.discord_webhook_url}
              onChange={e => set('discord_webhook_url', e.target.value)}
              placeholder="https://discord.com/api/webhooks/..."
              className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-pink/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-pink bg-white font-mono text-sm"
            />
          </div>

          {/* SFTP情報 */}
          <div className="card-puffy p-6">
            <h2 className="font-black text-gray-800 dark:text-white text-xl mb-2 flex items-center gap-2">
              <Link size={22} className="text-pastel-blue" /> 📡 SFTP接続情報
            </h2>
            <p className="text-sm text-gray-500 mb-3">FileZilla等のSFTPクライアントで接続できます</p>
            <div className="bg-gray-950 text-green-400 font-mono text-sm p-4 rounded-2xl space-y-1">
              <p>Host: {typeof window !== 'undefined' ? window.location.hostname : 'your-server-ip'}</p>
              <p>Port: 2222</p>
              <p>Protocol: SFTP</p>
              <p>Auth: Sector-Tail ログインと同じ</p>
            </div>
          </div>

          {/* 環境変数設定情報 */}
          <div className="card-puffy p-6">
            <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4">⚙️ 環境変数設定</h2>
            <p className="text-gray-500 text-sm">以下の設定は <code className="bg-gray-100 dark:bg-dream-surface px-2 py-0.5 rounded">.env</code> ファイルで管理されます。</p>
            <div className="mt-4 space-y-3">
              {[
                { key: 'APP_PORT', label: 'バックエンドポート', value: '11443' },
                { key: 'SFTP_PORT', label: 'SFTPポート', value: '2222' },
                { key: 'CURSEFORGE_API_KEY', label: 'CurseForge APIキー', value: '(未設定)' },
                { key: 'DISCORD_BOT_TOKEN', label: 'グローバルDiscord Bot Token', value: '(未設定)' },
              ].map(({ key, label, value }) => (
                <div key={key} className="flex items-center justify-between p-3 bg-pastel-blue/10 dark:bg-dream-surface rounded-xl">
                  <div>
                    <p className="font-bold text-gray-700 dark:text-white text-sm">{label}</p>
                    <p className="text-xs text-gray-400 font-mono">{key}</p>
                  </div>
                  <span className="font-mono text-sm font-bold text-gray-500 dark:text-gray-400">{value}</span>
                </div>
              ))}
            </div>
          </div>

          {/* 保存ボタン */}
          <button
            onClick={save}
            disabled={saving}
            className="btn-puffy w-full py-4 text-gray-700 font-black text-lg flex items-center justify-center gap-2 disabled:opacity-50"
          >
            <Save size={20} />
            {saving ? '保存中...' : '設定を保存'}
          </button>
        </div>
      )}
    </AppLayout>
  )
}
