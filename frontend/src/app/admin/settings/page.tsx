'use client'
/**
 * admin/settings/page.tsx
 *
 * 【クラッシュ修正】
 * 旧実装: `const api = axios.create({ baseURL: getApiBase() })` をモジュールトップレベルで実行。
 * Next.js が webpack でこのページをバンドルする際、モジュール評価のタイミングで
 * getApiBase() が SSR/CSR 双方で異なる値を返すため、生成されたチャンクのファクトリ関数が
 * undefined になり "Cannot read properties of undefined (reading 'call')" が発生。
 *
 * 修正: axios インスタンスを useMemo / 遅延生成に変更し、
 *       モジュールレベルの副作用を完全に排除する。
 */
import { useEffect, useState, useCallback, useMemo } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import { Globe, Save, Clock, Bell, Link } from 'lucide-react'
import toast from 'react-hot-toast'
import Cookies from 'js-cookie'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { settingsApi } from '@/lib/api'   // 共通 api インスタンスを再利用

interface Settings {
  timezone: string
  language: string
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
  const { t, setLang, availableLanguages } = useI18n()
  const { patchSettings, reload: reloadSettings } = useAppSettings()

  const [settings, setSettings] = useState<Settings>({
    timezone: 'Asia/Tokyo',
    language: 'ja_JP',
    discord_webhook_url: '',
    backup_max_count: '10',
    metrics_interval_seconds: '10',
    auto_restart_on_crash: 'true',
  })
  const [allTimezones, setAllTimezones] = useState<string[]>(COMMON_TZ)
  const [saving, setSaving]   = useState(false)
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    try {
      // 共通 api インスタンス（lib/api.ts）を使用 — モジュールレベルの副作用なし
      const [settingsRes, tzRes] = await Promise.all([
        settingsApi.get(),
        settingsApi.timezones(),
      ])
      setSettings(settingsRes.data)
      setAllTimezones(tzRes.data.timezones || COMMON_TZ)
    } catch {
      toast.error(t('settings.load_error'))
    } finally {
      setLoading(false)
    }
  }, [t])

  useEffect(() => { load() }, [load])

  const save = async () => {
    setSaving(true)
    try {
      await settingsApi.update(settings)
      setLang(settings.language)
      patchSettings({ timezone: settings.timezone, language: settings.language })
      await reloadSettings()
      toast.success(t('settings.save_success'))
    } catch {
      toast.error(t('settings.save_error'))
    } finally {
      setSaving(false)
    }
  }

  const set = (key: keyof Settings, val: string) =>
    setSettings(prev => ({ ...prev, [key]: val }))

  const ENV_ROWS = [
    { key: 'APP_PORT',           label: t('settings.env_keys.APP_PORT'),           value: '11443'    },
    { key: 'SFTP_PORT',          label: t('settings.env_keys.SFTP_PORT'),           value: '2222'     },
    { key: 'CURSEFORGE_API_KEY', label: t('settings.env_keys.CURSEFORGE_API_KEY'), value: '(未設定)' },
    { key: 'DISCORD_BOT_TOKEN',  label: t('settings.env_keys.DISCORD_BOT_TOKEN'),  value: '(未設定)' },
  ]

  return (
    <AppLayout title={t('settings.title')}>
      {loading ? (
        <div className="text-center py-20 text-gray-400">{t('common.loading')}</div>
      ) : (
        <div className="max-w-2xl space-y-6">

          {/* ── 言語設定 ── */}
          <div className="card-puffy p-6">
            <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4 flex items-center gap-2">
              <Globe size={22} className="text-pastel-pink" /> {t('settings.language_section')}
            </h2>
            <p className="text-gray-500 text-sm mb-4">{t('settings.language_desc')}</p>
            <div className="space-y-2">
              <label className="block text-sm font-bold text-gray-700 dark:text-white">
                {t('settings.language_label')}
              </label>
              <select
                value={settings.language}
                onChange={e => set('language', e.target.value)}
                className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-pink/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-pink bg-white font-semibold"
              >
                {availableLanguages.map(l => (
                  <option key={l.code} value={l.code}>{l.label}</option>
                ))}
              </select>
              <p className="text-xs text-gray-400">
                {t('settings.language_label')}: <span className="font-mono font-bold">{settings.language}</span>
              </p>
            </div>
          </div>

          {/* ── タイムゾーン設定 ── */}
          <div className="card-puffy p-6">
            <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4 flex items-center gap-2">
              <Clock size={22} className="text-pastel-blue" /> {t('settings.timezone_section')}
            </h2>
            <p className="text-gray-500 text-sm mb-4">{t('settings.timezone_desc')}</p>
            <div className="space-y-2">
              <label className="block text-sm font-bold text-gray-700 dark:text-white">
                {t('settings.timezone_label')}
              </label>
              <select
                value={settings.timezone}
                onChange={e => set('timezone', e.target.value)}
                className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white font-semibold"
              >
                <optgroup label={t('settings.timezone_common')}>
                  {COMMON_TZ.map(tz => (
                    <option key={tz} value={tz}>{tz}</option>
                  ))}
                </optgroup>
                <optgroup label={t('settings.timezone_others')}>
                  {allTimezones.filter(tz => !COMMON_TZ.includes(tz)).map(tz => (
                    <option key={tz} value={tz}>{tz}</option>
                  ))}
                </optgroup>
              </select>
              <p className="text-xs text-gray-400">
                {t('settings.timezone_current')}{' '}
                <span className="font-mono font-bold">{settings.timezone}</span>
              </p>
            </div>
          </div>

          {/* ── バックアップ・メトリクス設定 ── */}
          <div className="card-puffy p-6">
            <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4 flex items-center gap-2">
              <Clock size={22} className="text-pastel-blue" /> {t('settings.backup_metrics_section')}
            </h2>
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                  {t('settings.backup_max_count')}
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
                  {t('settings.metrics_interval')}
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
                  {t('settings.auto_restart')}
                </label>
              </div>
            </div>
          </div>

          {/* ── Discord Webhook ── */}
          <div className="card-puffy p-6">
            <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4 flex items-center gap-2">
              <Bell size={22} className="text-pastel-pink" /> {t('settings.discord_section')}
            </h2>
            <p className="text-sm text-gray-500 mb-3">{t('settings.discord_desc')}</p>
            <input
              type="text"
              value={settings.discord_webhook_url}
              onChange={e => set('discord_webhook_url', e.target.value)}
              placeholder="https://discord.com/api/webhooks/..."
              className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-pink/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-pink bg-white font-mono text-sm"
            />
          </div>

          {/* ── SFTP情報 ── */}
          <div className="card-puffy p-6">
            <h2 className="font-black text-gray-800 dark:text-white text-xl mb-2 flex items-center gap-2">
              <Link size={22} className="text-pastel-blue" /> {t('settings.sftp_section')}
            </h2>
            <p className="text-sm text-gray-500 mb-3">{t('settings.sftp_desc')}</p>
            <div className="bg-gray-950 text-green-400 font-mono text-sm p-4 rounded-2xl space-y-1">
              {/* window は useEffect 後にのみアクセス可 — 直接レンダリングしない */}
              <p>Host: <SftpHost /></p>
              <p>Port: 2222</p>
              <p>{t('settings.sftp_protocol')}</p>
              <p>{t('settings.sftp_auth')}</p>
            </div>
          </div>

          {/* ── 環境変数設定情報 ── */}
          <div className="card-puffy p-6">
            <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4">{t('settings.env_section')}</h2>
            <p className="text-gray-500 text-sm">
              {t('settings.env_desc').split('.env').map((part: string, i: number, arr: string[]) =>
                i < arr.length - 1
                  ? <span key={i}>{part}<code className="bg-gray-100 dark:bg-dream-surface px-2 py-0.5 rounded">.env</code></span>
                  : <span key={i}>{part}</span>
              )}
            </p>
            <div className="mt-4 space-y-3">
              {ENV_ROWS.map(({ key, label, value }) => (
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

          {/* ── 保存ボタン ── */}
          <button
            onClick={save}
            disabled={saving}
            className="btn-puffy w-full py-4 text-gray-700 font-black text-lg flex items-center justify-center gap-2 disabled:opacity-50"
          >
            <Save size={20} />
            {saving ? t('settings.saving_button') : t('settings.save_button')}
          </button>
        </div>
      )}
    </AppLayout>
  )
}

/**
 * SftpHost — window.location.hostname をクライアント側でのみ読む小コンポーネント
 * (直接 JSX 内で window.location を参照するとハイドレーションエラーになるため分離)
 */
function SftpHost() {
  const [host, setHost] = useState('your-server-ip')
  useEffect(() => {
    setHost(window.location.hostname)
  }, [])
  return <>{host}</>
}
