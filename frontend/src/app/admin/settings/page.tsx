'use client'
import { useEffect, useState, useCallback } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import { Globe, Save, Clock, Bell, Link, Check, RefreshCw } from 'lucide-react'
import toast from 'react-hot-toast'
import { motion, AnimatePresence } from 'framer-motion'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { settingsApi, userApi } from '@/lib/api'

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

// ── 言語選択カード ──────────────────────────────────────────────────
function LangCard({
  lang, label, selected, onSelect,
}: {
  lang: string
  label: string
  selected: boolean
  onSelect: (code: string) => void
}) {
  return (
    <motion.button
      type="button"
      whileHover={{ scale: 1.03, y: -2 }}
      whileTap={{ scale: 0.97 }}
      onClick={() => onSelect(lang)}
      className={[
        'relative flex items-center gap-3 px-4 py-3 rounded-2xl border-2 font-bold text-sm transition-all text-left w-full',
        selected
          ? 'border-pastel-pink bg-gradient-to-r from-pastel-blue/20 to-pastel-pink/20 dark:from-pastel-blue/10 dark:to-pastel-pink/10 text-gray-800 dark:text-white shadow-btn'
          : 'border-pastel-blue/30 dark:border-dream-border bg-white dark:bg-dream-surface text-gray-600 dark:text-gray-300 hover:border-pastel-pink/60',
      ].join(' ')}
    >
      <span className="text-lg select-none">
        {/* 言語コードから国旗絵文字を生成（ regional indicator symbols） */}
        {langToFlag(lang)}
      </span>
      <div className="flex-1 min-w-0">
        <p className="truncate">{label}</p>
        <p className="text-xs font-mono text-gray-400 mt-0.5">{lang}</p>
      </div>
      <AnimatePresence>
        {selected && (
          <motion.div
            initial={{ scale: 0, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            exit={{ scale: 0, opacity: 0 }}
            className="w-6 h-6 rounded-full bg-gradient-to-br from-pastel-blue to-pastel-pink flex items-center justify-center shadow-btn flex-shrink-0"
          >
            <Check size={12} className="text-white" strokeWidth={3} />
          </motion.div>
        )}
      </AnimatePresence>
    </motion.button>
  )
}

/** 言語コード → 国旗絵文字（Regional Indicator Symbol） */
function langToFlag(code: string): string {
  const country = code.split('_')[1]?.toUpperCase() ?? ''
  if (!country || country.length !== 2) return '🌐'
  const offset = 0x1F1E6 - 65  // 'A' = 65
  return String.fromCodePoint(
    offset + country.charCodeAt(0),
    offset + country.charCodeAt(1),
  )
}

// ── メインページ ────────────────────────────────────────────────────
export default function AdminSettingsPage() {
  const { t, lang: currentLang, setLang, availableLanguages } = useI18n()
  const { patchSettings, reload: reloadSettings } = useAppSettings()

  const [settings, setSettings] = useState<Settings>({
    timezone: 'Asia/Tokyo',
    language: 'ja_JP',
    discord_webhook_url: '',
    backup_max_count: '10',
    metrics_interval_seconds: '10',
    auto_restart_on_crash: 'true',
  })
  const [allTimezones,  setAllTimezones]  = useState<string[]>(COMMON_TZ)
  const [saving,        setSaving]        = useState(false)
  const [loading,       setLoading]       = useState(true)
  // 言語プレビュー: 保存前にセレクタで変更した時点で即時反映
  const [previewLang,   setPreviewLang]   = useState<string | null>(null)
  const [langSaving,    setLangSaving]    = useState(false)

  const load = useCallback(async () => {
    try {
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

  const set = (key: keyof Settings, val: string) =>
    setSettings(prev => ({ ...prev, [key]: val }))

  /** 言語選択時: 即時プレビュー（コンテキストとローカル state を更新） */
  const handleLangSelect = (code: string) => {
    setPreviewLang(code)
    set('language', code)
    // Context を即時更新してUIプレビューを反映
    setLang(code)
  }

  /** 言語のみ即時保存ボタン */
  const saveLangOnly = async () => {
    const targetLang = settings.language
    setLangSaving(true)
    try {
      // App 設定にも保存
      await settingsApi.update({ language: targetLang })
      // ユーザー DB にも保存（ログイン中のみ有効 — エラーは無視）
      await userApi.updateMyLanguage(targetLang).catch(() => {})
      patchSettings({ language: targetLang })
      setLang(targetLang)
      setPreviewLang(null)
      toast.success(t('settings.language_applied'))
    } catch {
      toast.error(t('settings.save_error'))
    } finally {
      setLangSaving(false)
    }
  }

  /** 全体設定を保存（言語を含む） */
  const save = async () => {
    setSaving(true)
    try {
      await settingsApi.update(settings)
      // 言語設定をユーザー DB にも保存
      await userApi.updateMyLanguage(settings.language).catch(() => {})
      setLang(settings.language)
      patchSettings({ timezone: settings.timezone, language: settings.language })
      await reloadSettings()
      setPreviewLang(null)
      toast.success(t('settings.save_success'))
    } catch {
      toast.error(t('settings.save_error'))
    } finally {
      setSaving(false)
    }
  }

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

          {/* ── 🌐 言語設定 ────────────────────────────────────── */}
          <div className="card-puffy p-6">
            <h2 className="font-black text-gray-800 dark:text-white text-xl mb-1 flex items-center gap-2">
              <Globe size={22} className="text-pastel-pink" />
              {t('settings.language_section')}
            </h2>
            <p className="text-gray-500 text-sm mb-5">{t('settings.language_desc')}</p>

            {/* 言語カード グリッド */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 mb-4">
              {availableLanguages.map(l => (
                <LangCard
                  key={l.code}
                  lang={l.code}
                  label={l.label}
                  selected={settings.language === l.code}
                  onSelect={handleLangSelect}
                />
              ))}
            </div>

            {/* 現在の選択 + 即時保存ボタン */}
            <div className="flex items-center justify-between gap-3 mt-3 p-3 bg-pastel-blue/10 dark:bg-dream-surface rounded-2xl">
              <div className="flex items-center gap-2 text-sm">
                <span className="text-gray-500">{t('settings.language_label')}:</span>
                <span className="font-bold text-gray-700 dark:text-white font-mono">
                  {settings.language}
                </span>
                {previewLang && previewLang !== currentLang && (
                  <motion.span
                    initial={{ opacity: 0, x: -4 }}
                    animate={{ opacity: 1, x: 0 }}
                    className="text-xs px-2 py-0.5 rounded-full bg-pastel-pink/30 text-pink-600 dark:text-pink-300 font-semibold"
                  >
                    プレビュー中
                  </motion.span>
                )}
              </div>
              <motion.button
                type="button"
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={saveLangOnly}
                disabled={langSaving || settings.language === currentLang}
                className="flex items-center gap-1.5 px-4 py-2 rounded-2xl btn-puffy text-gray-700 font-bold text-xs disabled:opacity-40"
              >
                {langSaving
                  ? <><RefreshCw size={12} className="animate-spin" /> 適用中...</>
                  : <><Check size={12} /> 言語を適用</>
                }
              </motion.button>
            </div>
          </div>

          {/* ── 🕐 タイムゾーン設定 ─────────────────────────────── */}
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

          {/* ── ⏱️ バックアップ・メトリクス ──────────────────────── */}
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

          {/* ── 🔔 Discord Webhook ────────────────────────────── */}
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

          {/* ── 📡 SFTP情報 ──────────────────────────────────── */}
          <div className="card-puffy p-6">
            <h2 className="font-black text-gray-800 dark:text-white text-xl mb-2 flex items-center gap-2">
              <Link size={22} className="text-pastel-blue" /> {t('settings.sftp_section')}
            </h2>
            <p className="text-sm text-gray-500 mb-3">{t('settings.sftp_desc')}</p>
            <div className="bg-gray-950 text-green-400 font-mono text-sm p-4 rounded-2xl space-y-1">
              <p>Host: <SftpHost /></p>
              <p>Port: 2222</p>
              <p>{t('settings.sftp_protocol')}</p>
              <p>{t('settings.sftp_auth')}</p>
            </div>
          </div>

          {/* ── ⚙️ 環境変数設定情報 ──────────────────────────── */}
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

          {/* ── 💾 全設定保存ボタン ──────────────────────────── */}
          <motion.button
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            onClick={save}
            disabled={saving}
            className="btn-puffy w-full py-4 text-gray-700 font-black text-lg flex items-center justify-center gap-2 disabled:opacity-50"
          >
            <Save size={20} />
            {saving ? t('settings.saving_button') : t('settings.save_button')}
          </motion.button>
        </div>
      )}
    </AppLayout>
  )
}

function SftpHost() {
  const [host, setHost] = useState('your-server-ip')
  useEffect(() => { setHost(window.location.hostname) }, [])
  return <>{host}</>
}
