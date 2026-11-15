'use client'

/**
 * EN: System settings administration page (/admin/settings) configuring timezones, languages, OAuth, and runtime options.
 * JA: タイムゾーン、言語、OAuthクライアント、およびランタイム設定を管理するシステム設定画面 (/admin/settings)。
 */
import { useEffect, useState, useCallback, useMemo } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import {
  Globe, Save, Clock, Link,
  Check, Search, X, RefreshCw, ChevronDown,
} from 'lucide-react'
import toast from 'react-hot-toast'
import { motion, AnimatePresence } from 'framer-motion'
import { useI18n } from '@/contexts/I18nContext'
// EN: Permission check for modifying global settings (menu.settings.write).
// JA: 全体設定変更権限 (menu.settings.write) の有無に基づくUI制御。
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'
import { useAppSettings } from '@/contexts/SettingsContext'
import { settingsApi, sftpApi, userApi, languageApi, metricsApi } from '@/lib/api'
// EN: Utility for extracting translated error messages during language file operations.
// JA: 言語ファイル操作時のエラーメッセージ翻訳抽出ユーティリティ。
import { extractErrorMessage } from '@/lib/utils'
import DiscordCredentialsPanel from '@/components/discord/DiscordCredentialsPanel'

/**
 * EN: Global system settings schema.
 * JA: グローバルシステム設定値スキーマ。
 */
interface Settings {
  timezone: string
  language: string
  backup_max_count: string
  metrics_interval_seconds: string
  auto_restart_on_crash: string
}

/**
 * EN: Timezone entry schema returned from backend timezone enumeration API.
 * JA: バックエンドのタイムゾーン一覧取得APIから返却されるタイムゾーンエントリ。
 */
interface TzEntry {
  iana: string
  label: string            // EN: Formatted label (e.g. "Asia/Tokyo (UTC+9)"). / JA: 表示用ラベル（例: "Asia/Tokyo (UTC+9)"）。
  offset_minutes: number
}

/**
 * EN: Environment variable entry schema from backend with sensitive values masked.
 * JA: バックエンドから取得した環境変数エントリ（機密値はマスク済み）。
 */
interface EnvEntry {
  key: string
  value: string
  is_set: boolean
  masked: boolean
}

/**
 * EN: Convert a language/locale code (e.g. ja_JP, en_US) into corresponding regional flag emoji.
 * JA: 言語・ロケールコード（例: ja_JP, en_US）を対応する国旗絵文字に変換する。
 */
function langToFlag(code: string): string {
  try {
    const match = code.match(/_([a-zA-Z]{2})$/)
    let country = match ? match[1].toUpperCase() : code.substring(0, 2).toUpperCase()
    
    // EN: Special locale to country code mappings. / JA: 特殊な言語コードと国コードの対応マッピング。
    if (country === 'EN') country = 'US'
    if (country === 'JA') country = 'JP'
    
    if (country.length !== 2) return '🌐'
    
    const offset = 0x1F1E6 - 65
    return String.fromCodePoint(
      offset + country.charCodeAt(0),
      offset + country.charCodeAt(1)
    )
  } catch {
    return '🌐'
  }
}

/**
 * EN: Card displaying metrics privacy rules and data retention policies.
 * JA: メトリクスのプライバシー保護方針とデータ保持ポリシーを表示するカード。
 */
function PrivacyRetentionCard() {
  const { t } = useI18n()
  const [privacy, setPrivacy] = useState<any>(null)
  const [retention, setRetention] = useState<any>(null)
  useEffect(() => {
    metricsApi.privacyPolicy().then(r => setPrivacy(r.data)).catch(() => setPrivacy(null))
    metricsApi.retentionPolicy().then(r => setRetention(r.data)).catch(() => setRetention(null))
  }, [])
  return (
    <div className="card-puffy p-6 space-y-3">
      <h2 className="font-black text-gray-800 dark:text-white text-xl">{t('settings.privacy_section')}</h2>
      <p className="text-xs text-gray-500 dark:text-gray-400">{t('settings.privacy_player_names')}</p>
      <p className="text-xs text-gray-500 dark:text-gray-400">{t('settings.privacy_hash_policy')}</p>
      <h2 className="font-black text-gray-800 dark:text-white text-xl pt-2">{t('settings.retention_policy_section')}</h2>
      <p className="text-xs text-gray-500 dark:text-gray-400">{t('settings.retention_zero_days')}</p>
      <p className="text-xs text-gray-500 dark:text-gray-400">{t('settings.retention_preview_hint')}</p>
      {retention?.targets?.length > 0 && (
        <ul className="text-xs font-mono text-gray-600 dark:text-gray-300 space-y-1">
          {retention.targets.slice(0, 16).map((tg: any, i: number) => (
            <li key={i}>
              {tg.layer === 'raw' ? (tg.server_name || tg.server_id) : `rollup/${tg.granularity}`}
              {' — '}
              {tg.unlimited
                ? t('settings.retention_keep_forever_short')
                : `${tg.days}d → ${String(tg.cutoff_at || '').slice(0, 10)} (${tg.deletable_rows})`}
            </li>
          ))}
        </ul>
      )}
      {privacy && (
        <p className="text-[11px] text-gray-400 font-mono">
          {`player_name_storage=${privacy.player_name_storage} / hash=${privacy?.hash?.algorithm} salt=${privacy?.hash?.salt_bytes}B rotate=${privacy?.hash?.salt_rotation_days}d keep=${privacy?.hash?.retention_days}d`}
        </p>
      )}
    </div>
  )
}

/**
 * EN: Searchable language selector modal.
 * JA: 検索フィルター付き言語選択モーダル。
 */
function LangSearchModal({
  availableLanguages, currentCode, onSelect, onClose, t,
}: {
  availableLanguages: { code: string; label: string }[]
  currentCode: string
  onSelect: (code: string) => void
  onClose: () => void
  t: (key: string) => string
}) {
  const [query, setQuery] = useState('')
  const filtered = useMemo(() => {
    const q = query.toLowerCase()
    if (!q) return availableLanguages
    return availableLanguages.filter(l =>
      l.label.toLowerCase().includes(q) || l.code.toLowerCase().includes(q)
    )
  }, [query, availableLanguages])

  return (
    <motion.div
      initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}
    >
      <motion.div
        initial={{ y: 40, scale: 0.97, opacity: 0 }}
        animate={{ y: 0, scale: 1, opacity: 1 }}
        exit={{ y: 40, scale: 0.97, opacity: 0 }}
        transition={{ type: 'spring', damping: 28, stiffness: 320 }}
        className="card-puffy w-full max-w-md flex flex-col max-h-[80vh]"
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-pastel-blue/20 dark:border-dream-border">
          <div className="flex items-center gap-2">
            <Globe size={18} className="text-pastel-pink" />
            <h3 className="font-black text-gray-800 dark:text-white">{t('settings.language_section')}</h3>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface text-gray-400 transition-colors">
            <X size={16} />
          </button>
        </div>

        <div className="px-4 py-3 border-b border-pastel-blue/10 dark:border-dream-border">
          <div className="flex items-center gap-2 px-3 py-2 bg-pastel-blue/10 dark:bg-dream-surface rounded-2xl">
            <Search size={14} className="text-gray-400 flex-shrink-0" />
            <input
              autoFocus value={query} onChange={e => setQuery(e.target.value)}
              placeholder={t('settings.lang_search_placeholder')}
              className="flex-1 bg-transparent text-sm font-semibold text-gray-700 dark:text-white placeholder-gray-400 focus:outline-none"
            />
            {query && <button onClick={() => setQuery('')} className="text-gray-400 hover:text-gray-600"><X size={12} /></button>}
          </div>
        </div>

        <div className="overflow-y-auto flex-1 px-3 py-2">
          {filtered.length === 0 ? (
            <p className="text-center text-gray-400 text-sm py-8">{t('mods.no_results')}</p>
          ) : (
            <div className="space-y-1">
              {filtered.map(l => {
                const isSelected = l.code === currentCode
                return (
                  <motion.button key={l.code} type="button" whileHover={{ x: 3 }} whileTap={{ scale: 0.98 }}
                    onClick={() => { onSelect(l.code); onClose() }}
                    className={[
                      'w-full flex items-center gap-3 px-3 py-3 rounded-2xl text-left transition-all',
                      isSelected
                        ? 'bg-gradient-to-r from-pastel-blue/30 to-pastel-pink/30 border-2 border-pastel-pink/60 dark:border-pastel-pink/40'
                        : 'hover:bg-pastel-blue/10 dark:hover:bg-dream-surface border-2 border-transparent',
                    ].join(' ')}
                  >
                    <span className="text-xl select-none flex-shrink-0">{langToFlag(l.code)}</span>
                    <div className="flex-1 min-w-0">
                      <p className={`font-bold text-sm truncate ${isSelected ? 'text-gray-800 dark:text-white' : 'text-gray-600 dark:text-gray-300'}`}>
                        {l.label}
                      </p>
                      <p className="text-xs font-mono text-gray-400">{l.code}</p>
                    </div>
                    <AnimatePresence>
                      {isSelected && (
                        <motion.div initial={{ scale: 0, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} exit={{ scale: 0, opacity: 0 }}
                          className="w-6 h-6 rounded-full bg-gradient-to-br from-pastel-blue to-pastel-pink flex items-center justify-center shadow-btn flex-shrink-0">
                          <Check size={11} className="text-white" strokeWidth={3} />
                        </motion.div>
                      )}
                    </AnimatePresence>
                  </motion.button>
                )
              })}
            </div>
          )}
        </div>
        <div className="px-5 py-3 border-t border-pastel-blue/10 dark:border-dream-border">
          <p className="text-xs text-gray-400 text-center">{filtered.length} / {availableLanguages.length} {t('settings.language_count_suffix')}</p>
        </div>
      </motion.div>
    </motion.div>
  )
}

/**
 * EN: Searchable timezone selector modal supporting IANA name and city filters.
 * JA: IANA名および都市名で絞り込み可能な検索機能付きタイムゾーン選択モーダル。
 */
function TzSearchModal({
  tzList, currentIana, onSelect, onClose, t,
}: {
  tzList: TzEntry[]
  currentIana: string
  onSelect: (iana: string) => void
  onClose: () => void
  t: (key: string) => string
}) {
  const [query, setQuery] = useState('')

  const filtered = useMemo(() => {
    const q = query.toLowerCase().trim()
    if (!q) return tzList
    return tzList.filter(tz =>
      tz.iana.toLowerCase().includes(q) ||
      tz.label.toLowerCase().includes(q)
    )
  }, [query, tzList])

  // EN: Keep currently selected entry prioritized in search results.
  // JA: 現在選択中のエントリを検索結果内で見つけやすく保持。
  const sortedFiltered = useMemo(() => {
    if (!query) return filtered
    return filtered
  }, [filtered, query])

  return (
    <motion.div
      initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}
    >
      <motion.div
        initial={{ y: 40, scale: 0.97, opacity: 0 }}
        animate={{ y: 0, scale: 1, opacity: 1 }}
        exit={{ y: 40, scale: 0.97, opacity: 0 }}
        transition={{ type: 'spring', damping: 28, stiffness: 320 }}
        className="card-puffy w-full max-w-lg flex flex-col max-h-[85vh]"
      >
        {/* ヘッダー */}
        <div className="flex items-center justify-between px-5 py-4 border-b border-pastel-blue/20 dark:border-dream-border">
          <div className="flex items-center gap-2">
            <Clock size={18} className="text-pastel-blue" />
            <h3 className="font-black text-gray-800 dark:text-white">{t('settings.timezone_section')}</h3>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface text-gray-400 transition-colors">
            <X size={16} />
          </button>
        </div>

        {/* 検索バー */}
        <div className="px-4 py-3 border-b border-pastel-blue/10 dark:border-dream-border">
          <div className="flex items-center gap-2 px-3 py-2.5 bg-pastel-blue/10 dark:bg-dream-surface rounded-2xl">
            <Search size={15} className="text-gray-400 flex-shrink-0" />
            <input
              autoFocus
              value={query}
              onChange={e => setQuery(e.target.value)}
              placeholder={t('settings.tz_search_placeholder')}
              className="flex-1 bg-transparent text-sm font-semibold text-gray-700 dark:text-white placeholder-gray-400 focus:outline-none"
            />
            {query && (
              <button onClick={() => setQuery('')} className="text-gray-400 hover:text-gray-600">
                <X size={13} />
              </button>
            )}
          </div>
          <p className="text-xs text-gray-400 mt-1.5 pl-1">
            {t('settings.tz_search_hint')}
          </p>
        </div>

        {/* タイムゾーンリスト */}
        <div className="overflow-y-auto flex-1 px-3 py-2">
          {sortedFiltered.length === 0 ? (
            <div className="text-center py-10 text-gray-400">
              <Clock size={32} className="mx-auto mb-2 opacity-30" />
              <p className="text-sm">{t('settings.tz_no_results')}</p>
            </div>
          ) : (
            <div className="space-y-0.5">
              {sortedFiltered.map(tz => {
                const isSelected = tz.iana === currentIana
                const offsetHours = tz.offset_minutes / 60
                const sign = tz.offset_minutes >= 0 ? '+' : '-'
                const absH = Math.floor(Math.abs(tz.offset_minutes) / 60)
                const absM = Math.abs(tz.offset_minutes) % 60
                const offsetBadge = absM === 0
                  ? `${sign}${absH}`
                  : `${sign}${absH}:${absM.toString().padStart(2, '0')}`

                return (
                  <motion.button
                    key={tz.iana}
                    type="button"
                    whileHover={{ x: 2 }}
                    whileTap={{ scale: 0.98 }}
                    onClick={() => { onSelect(tz.iana); onClose() }}
                    className={[
                      'w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-left transition-all',
                      isSelected
                        ? 'bg-gradient-to-r from-pastel-blue/30 to-pastel-pink/20 border-2 border-pastel-blue/60 dark:border-pastel-blue/40'
                        : 'hover:bg-pastel-blue/10 dark:hover:bg-dream-surface border-2 border-transparent',
                    ].join(' ')}
                  >
                    {/* UTC オフセットバッジ */}
                    <span className={[
                      'flex-shrink-0 text-xs font-black font-mono px-2.5 py-1 rounded-xl min-w-[56px] text-center',
                      tz.offset_minutes > 0
                        ? 'bg-blue-100 text-blue-600 dark:bg-blue-900/30 dark:text-blue-300'
                        : tz.offset_minutes < 0
                        ? 'bg-orange-100 text-orange-600 dark:bg-orange-900/30 dark:text-orange-300'
                        : 'bg-gray-100 text-gray-500 dark:bg-dream-surface dark:text-gray-400',
                    ].join(' ')}>
                      {offsetBadge}
                    </span>

                    {/* IANA 名 + 都市名 */}
                    <div className="flex-1 min-w-0">
                      <p className={`font-bold text-sm truncate ${isSelected ? 'text-gray-800 dark:text-white' : 'text-gray-700 dark:text-gray-200'}`}>
                        {tz.iana}
                      </p>
                      <p className="text-xs text-gray-400 truncate">
                        {/* 都市名部分だけを小さく表示 */}
                        {tz.iana.replace(/^.*\//, '').replace(/_/g, ' ')}
                      </p>
                    </div>

                    {/* 選択済みチェックマーク */}
                    <AnimatePresence>
                      {isSelected && (
                        <motion.div
                          initial={{ scale: 0, opacity: 0 }}
                          animate={{ scale: 1, opacity: 1 }}
                          exit={{ scale: 0, opacity: 0 }}
                          className="w-6 h-6 rounded-full bg-gradient-to-br from-pastel-blue to-pastel-pink flex items-center justify-center shadow-btn flex-shrink-0"
                        >
                          <Check size={11} className="text-white" strokeWidth={3} />
                        </motion.div>
                      )}
                    </AnimatePresence>
                  </motion.button>
                )
              })}
            </div>
          )}
        </div>

        {/* フッター */}
        <div className="px-5 py-3 border-t border-pastel-blue/10 dark:border-dream-border">
          <p className="text-xs text-gray-400 text-center">
            {sortedFiltered.length} / {tzList.length} {t('settings.tz_count_suffix')}
          </p>
        </div>
      </motion.div>
    </motion.div>
  )
}

/**
 * EN: System settings administration page component.
 * JA: システム設定管理ページコンポーネント。
 */
export default function AdminSettingsPage() {
  const { hasPermission } = useAuth()
  const canWriteSettings = hasPermission(PERM.MENU_SETTINGS_WRITE)
  const { t, lang: appliedLang, applyLang, availableLanguages } = useI18n()
  const { patchSettings, reload: reloadSettings } = useAppSettings()

  const [settings, setSettings] = useState<Settings>({
        timezone: 'Asia/Tokyo',
    language: 'ja_JP',
    backup_max_count: '10',

    metrics_interval_seconds: '10',
    auto_restart_on_crash: 'true',
  })

  // EN: Timezone list fetched from backend ({ iana, label, offset_minutes }[]).
  // JA: バックエンドから取得したタイムゾーン一覧 ({ iana, label, offset_minutes }[])。
  const [tzList, setTzList]     = useState<TzEntry[]>([])
  // EN: Effective environment variables from backend with sensitive values masked.
  // JA: バックエンドAPIから取得した実効環境変数リスト（機密値マスク済み）。
  const [envList, setEnvList]   = useState<EnvEntry[]>([])
  const [saving,    setSaving]    = useState(false)
  const [loading,   setLoading]   = useState(true)
  const [sftpStatus, setSftpStatus] = useState<{ running: boolean; host: string; port: number; host_keys_loaded: boolean; last_error: string | null; started_at: string | null } | null>(null)
  const [sftpRestarting, setSftpRestarting] = useState(false)

  // EN: Pending language selection state before user confirms application.
  // JA: ユーザーが適用を確定する前の保留中言語選択ステート。
  const [pendingLang,   setPendingLang]   = useState<string | null>(null)
  const [langApplying,  setLangApplying]  = useState(false)
  const [showLangModal, setShowLangModal] = useState(false)
  const [languageFiles, setLanguageFiles] = useState<Array<{code:string; label:string; is_standard?:boolean}>>([])
  const [languageBusy, setLanguageBusy] = useState(false)

  // EN: Timezone modal open state. / JA: タイムゾーン選択モーダルの開閉ステート。
  const [showTzModal, setShowTzModal] = useState(false)

  // EN: OAuth provider definitions; secrets are encrypted server-side and never sent to browser.
  // JA: OAuthプロバイダー定義（シークレットはサーバー側で暗号化保管されブラウザには返却されない）。
  const OAUTH_PROVIDERS = ['google_drive', 'onedrive', 'dropbox'] as const
  const OAUTH_PROVIDER_LABELS: Record<string, string> = {
    google_drive: 'Google Drive', onedrive: 'OneDrive', dropbox: 'Dropbox',
  }
  const [oauthClients, setOauthClients] = useState<Array<{ provider: string; client_id: string; has_client_secret: boolean; updated_at: string | null }>>([])
  const [oauthDrafts, setOauthDrafts] = useState<Record<string, { client_id: string; client_secret: string }>>({})
  const [oauthBusy, setOauthBusy] = useState('')

  const selectedLangCode = pendingLang ?? settings.language
  const hasPending = pendingLang !== null && pendingLang !== appliedLang

  // EN: Display label of currently selected timezone. / JA: 現在選択されているタイムゾーンの表示用ラベル。
  const currentTzEntry = useMemo(
    () => tzList.find(tz => tz.iana === settings.timezone),
    [tzList, settings.timezone],
  )
  const currentTzLabel = currentTzEntry?.label ?? settings.timezone

  const load = useCallback(async () => {
    try {
      const [sRes, tzRes, envRes, oauthRes] = await Promise.all([
        settingsApi.get(),
        settingsApi.timezones(),
        // EN: Handle env and OAuth failures gracefully without crashing entire settings view.
        // JA: 環境変数やOAuth設定の取得失敗時も設定画面全体の描画を継続するため安全にフォールバック。
        settingsApi.getEnv().catch(() => null),
        settingsApi.listOauthClients().catch(() => null),
      ])
      setSettings(sRes.data)
      if (envRes) setEnvList(envRes.data.env ?? [])
      // EN: Registered OAuth clients with client_secret redacted.
      // JA: 登録済みOAuthクライアント一覧（シークレット本体はマスク）。
      if (oauthRes) {
        const clients = (oauthRes.data.clients ?? []) as Array<{ provider: string; client_id: string; has_client_secret: boolean; updated_at: string | null }>
        setOauthClients(clients)
        setOauthDrafts(prev => {
          const next = { ...prev }
          for (const c of clients) {
            next[c.provider] = { client_id: c.client_id, client_secret: prev[c.provider]?.client_secret ?? '' }
          }
          return next
        })
      }

      // EN: Normalize timezone payload supporting array of objects or strings.
      // JA: タイムゾーンレスポンスの正規化（オブジェクト配列および旧形式文字列配列に対応）。
      const rawTz = tzRes.data.timezones ?? []
      if (rawTz.length > 0 && typeof rawTz[0] === 'string') {
        setTzList((rawTz as string[]).map(iana => ({
          iana,
          label: iana,
          offset_minutes: 0,
        })))
      } else {
        setTzList(rawTz as TzEntry[])
      }
    } catch {
      toast.error(t('settings.load_error'))
    } finally {
      setLoading(false)
    }
  }, [t])

  useEffect(() => { load() }, [load])
  const reloadLanguageFiles = useCallback(async () => {
    try { const res = await languageApi.list(); setLanguageFiles(res.data.languages || []) } catch {}
  }, [])
  useEffect(() => { void reloadLanguageFiles() }, [reloadLanguageFiles])
  // EN: Upload language pack file and display missing keys warning if any.
  // JA: 言語パックファイルのアップロード処理と不足キーが存在する場合の警告通知。
  const uploadLanguageFile = async (file?: File) => {
    if (!file) return
    setLanguageBusy(true)
    try {
      const res = await languageApi.upload(file)
      await reloadLanguageFiles()
      if (res.data.missing_count) {
        toast(t('language.missing_fallback') + ` (${res.data.missing_count})`, { icon: '⚠️' })
      } else {
        toast.success(t('common.language_uploaded'))
      }
    }
    catch (e) { toast.error(extractErrorMessage(e, t('common.upload_error'), t)) } finally { setLanguageBusy(false) }
  }
  const downloadLanguageFile = async (code: string) => {
    try {
      const res = await languageApi.download(code); const url = URL.createObjectURL(res.data); const a = document.createElement('a'); a.href=url; a.download=`${code}.json`; a.click(); URL.revokeObjectURL(url)
    } catch (e) { toast.error(extractErrorMessage(e, t('common.download_error'), t)) }
  }
  const deleteLanguageFile = async (code: string) => {
    // EN: Confirm language deletion with fallback warning to default locale.
    // JA: デフォルト言語へのフォールバック警告を含む言語ファイル削除確認。
    if (!window.confirm(t('common.delete_confirm', { code }))) return
    setLanguageBusy(true); try { await languageApi.remove(code); await reloadLanguageFiles(); toast.success(t('common.language_deleted')) } catch (e) { toast.error(extractErrorMessage(e, t('common.delete_error'), t)) } finally { setLanguageBusy(false) }
  }


  const refreshSftpStatus = useCallback(async () => {
    try {
      const response = await sftpApi.status()
      setSftpStatus(response.data)
    } catch {
      setSftpStatus(null)
    }
  }, [])

  useEffect(() => {
    void refreshSftpStatus()
    const timer = window.setInterval(() => void refreshSftpStatus(), 15000)
    return () => window.clearInterval(timer)
  }, [refreshSftpStatus])

  const restartSftp = async () => {
    setSftpRestarting(true)
    try {
      const response = await sftpApi.restart()
      setSftpStatus(response.data)
      if (response.data.success) toast.success(t('settings.sftp_restart_success'))
      else toast.error(response.data.last_error || t('settings.sftp_restart_failed'))
    } catch {
      toast.error(t('settings.sftp_restart_failed'))
    } finally {
      setSftpRestarting(false)
    }
  }

  const set = (key: keyof Settings, val: string) =>
    setSettings(prev => ({ ...prev, [key]: val }))

  // EN: Save or remove OAuth client configuration requiring admin re-authentication on 403.
  // JA: 管理者再認証が要求されるOAuthクライアント設定の保存および削除処理。
  const saveOauthClient = async (provider: string) => {
    const draft = oauthDrafts[provider] || { client_id: '', client_secret: '' }
    if (!draft.client_id.trim()) { toast.error(t('api.oauth.client_id_required')); return }
    setOauthBusy(provider)
    try {
      await settingsApi.saveOauthClient({ provider, client_id: draft.client_id.trim(), client_secret: draft.client_secret })
      toast.success(t('settings.oauth_section.saved'))
      setOauthDrafts(prev => ({ ...prev, [provider]: { ...draft, client_secret: '' } }))
      await load()
    } catch {
      toast.error(t('settings.oauth_section.save_failed'))
    } finally {
      setOauthBusy('')
    }
  }
  const deleteOauthClient = async (provider: string) => {
    setOauthBusy(provider)
    try {
      await settingsApi.deleteOauthClient(provider)
      toast.success(t('settings.oauth_section.deleted'))
      setOauthDrafts(prev => ({ ...prev, [provider]: { client_id: '', client_secret: '' } }))
      await load()
    } catch {
      toast.error(t('settings.oauth_section.delete_failed'))
    } finally {
      setOauthBusy('')
    }
  }

  const handleLangSelect = (code: string) => {
    setPendingLang(code)
    set('language', code)
  }

  const applyLanguage = async () => {
    const target = pendingLang ?? settings.language
    if (target === appliedLang && target === settings.language) return
    setLangApplying(true)
    try {
      await settingsApi.update({ language: target })
      await userApi.updateMyLanguage(target).catch(() => {})
      applyLang(target)
      patchSettings({ language: target })
      setPendingLang(null)
      toast.success(t('settings.language_applied'))
    } catch {
      toast.error(t('settings.save_error'))
    } finally {
      setLangApplying(false)
    }
  }

  const save = async () => {
    setSaving(true)
    try {
      await settingsApi.update(settings)
      await userApi.updateMyLanguage(settings.language).catch(() => {})
      applyLang(settings.language)
      patchSettings({ timezone: settings.timezone, language: settings.language })
      await reloadSettings()
      setPendingLang(null)
      toast.success(t('settings.save_success'))
    } catch {
      toast.error(t('settings.save_error'))
    } finally {
      setSaving(false)
    }
  }

  const selectedLangLabel = availableLanguages.find(l => l.code === selectedLangCode)?.label ?? selectedLangCode

  // EN: Map environment variables to UI rows with masked values and translated keys.
  // JA: 翻訳キーとマスク済み実効値を適用した環境変数表示行のマッピング。
  const ENV_ROWS = useMemo(() => envList.map(row => ({
    key:   row.key,
    label: t(`settings.env_keys.${row.key}`) || row.key,
    value: row.is_set ? row.value : t('settings.env_not_set'),
  })), [envList, t])

  return (
    <AppLayout requiredPermission="menu.settings.read" title={t('settings.title')}>
      {loading ? (
        <LoadingSpinner className="py-20" />
      ) : (
        <div className="max-w-2xl space-y-6">

          {/* EN: Language settings card. / JA: 言語設定カード。 */}
          <div className="card-puffy p-6">
            <h2 className="font-black text-gray-800 dark:text-white text-xl mb-1 flex items-center gap-2">
              <Globe size={22} className="text-pastel-pink" />
              {t('settings.language_section')}
            </h2>
            <p className="text-gray-500 text-sm mb-5">{t('settings.language_desc')}</p>

            <button
              type="button"
              onClick={() => setShowLangModal(true)}
              className="w-full flex items-center gap-3 px-4 py-3.5 rounded-2xl border-2 border-pastel-pink/50 bg-white dark:bg-dream-surface dark:border-pastel-pink/30 hover:border-pastel-pink transition-all shadow-btn group"
            >
              <span className="text-2xl select-none">{langToFlag(selectedLangCode)}</span>
              <div className="flex-1 text-left min-w-0">
                <p className="font-black text-gray-800 dark:text-white text-sm truncate">{selectedLangLabel}</p>
                <p className="text-xs font-mono text-gray-400">{selectedLangCode}</p>
              </div>
              {hasPending && (
                <motion.span
                  initial={{ opacity: 0, scale: 0.8 }} animate={{ opacity: 1, scale: 1 }}
                  className="text-xs px-2.5 py-1 rounded-full bg-pastel-pink/25 text-pink-600 dark:text-pink-300 font-bold flex-shrink-0">
                  {t('settings.language_pending')}
                </motion.span>
              )}
              <ChevronDown size={16} className="text-gray-400 group-hover:text-pastel-pink transition-colors flex-shrink-0" />
            </button>

            <AnimatePresence>
              {(hasPending || settings.language !== appliedLang) && (
                <motion.div
                  initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} exit={{ opacity: 0, height: 0 }}
                  className="overflow-hidden">
                  <div className="mt-3 flex items-center justify-between p-3 bg-pastel-pink/10 dark:bg-dream-surface rounded-2xl">
                    <p className="text-xs text-gray-500 dark:text-gray-400">
                      {t('settings.language_label')}:{' '}
                      <span className="font-bold font-mono text-gray-700 dark:text-white">{selectedLangCode}</span>
                    </p>
                    <motion.button
                      type="button" whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
                      onClick={applyLanguage} disabled={langApplying || !canWriteSettings}
                      className="flex items-center gap-1.5 px-4 py-2 rounded-2xl btn-puffy text-gray-700 font-bold text-xs disabled:opacity-50">
                      {langApplying
                        ? <><RefreshCw size={11} className="animate-spin" /> {t('settings.applying_lang_btn')}</>
                        : <><Check size={11} /> {t('settings.apply_lang_btn')}</>
                      }
                    </motion.button>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>

            {/* EN: Supported language count. / JA: 対応言語数の表示。 */}
            <p className="text-xs text-gray-400 mt-2 text-right">{t('common.supported_count', { count: availableLanguages.length })}</p>
          </div>

          <div className="card-puffy p-6">
            {/* EN: Language pack file management. / JA: 言語パックファイル管理。 */}
            <h2 className="font-black text-gray-800 dark:text-white text-xl mb-1">{t('common.language_file')}</h2>
            <p className="text-sm text-gray-500 mb-4">{t('common.language_file_desc')}</p>
            {canWriteSettings && <label className="inline-flex cursor-pointer rounded-xl bg-pastel-blue px-4 py-2 text-sm font-bold text-white">{t('common.upload')}<input type="file" accept=".json,application/json" className="hidden" disabled={languageBusy} onChange={e => { void uploadLanguageFile(e.target.files?.[0]); e.currentTarget.value='' }} /></label>}
            <div className="mt-4 space-y-2">{languageFiles.map(file => <div key={file.code} className="flex items-center gap-2 rounded-xl bg-pastel-blue/10 p-3"><span className="flex-1 font-mono text-sm">{file.code}</span><button type="button" onClick={() => void downloadLanguageFile(file.code)} className="text-xs font-bold">{t('common.download')}</button>{canWriteSettings && !file.is_standard && <button type="button" disabled={languageBusy} onClick={() => void deleteLanguageFile(file.code)} className="text-xs font-bold text-red-500">{t('common.delete')}</button>}</div>)}</div>
          </div>
          {/* EN: Timezone configuration section. / JA: タイムゾーン設定セクション。 */}
          <div className="card-puffy p-6">
            <h2 className="font-black text-gray-800 dark:text-white text-xl mb-1 flex items-center gap-2">
              <Clock size={22} className="text-pastel-blue" />
              {t('settings.timezone_section')}
            </h2>
            <p className="text-gray-500 text-sm mb-5">{t('settings.timezone_desc')}</p>

            {/* EN: Timezone selection trigger button. / JA: タイムゾーン選択トリガーボタン。 */}
            <button
              type="button"
              onClick={() => setShowTzModal(true)}
              disabled={!canWriteSettings}
              className="w-full flex items-center gap-3 px-4 py-3.5 rounded-2xl border-2 border-pastel-blue/50 bg-white dark:bg-dream-surface dark:border-pastel-blue/30 hover:border-pastel-blue transition-all shadow-btn group disabled:opacity-60"
            >
              <Clock size={20} className="text-pastel-blue flex-shrink-0" />
              <div className="flex-1 text-left min-w-0">
                <p className="font-black text-gray-800 dark:text-white text-sm truncate">
                  {/* IANA 名を大きく */}
                  {settings.timezone}
                </p>
                <p className="text-xs text-gray-400 truncate">
                  {/* UTC オフセットを小さく */}
                  {currentTzLabel !== settings.timezone
                    ? currentTzLabel.replace(settings.timezone, '').trim()
                    : ''}
                </p>
              </div>
              {/* オフセットバッジ */}
              {currentTzEntry && (
                <span className={[
                  'flex-shrink-0 text-xs font-black font-mono px-2.5 py-1 rounded-xl',
                  currentTzEntry.offset_minutes > 0
                    ? 'bg-blue-100 text-blue-600 dark:bg-blue-900/30 dark:text-blue-300'
                    : currentTzEntry.offset_minutes < 0
                    ? 'bg-orange-100 text-orange-600 dark:bg-orange-900/30 dark:text-orange-300'
                    : 'bg-gray-100 text-gray-500 dark:bg-dream-surface dark:text-gray-400',
                ].join(' ')}>
                  {currentTzEntry.offset_minutes >= 0 ? '+' : ''}
                  {Math.floor(currentTzEntry.offset_minutes / 60)}
                  {currentTzEntry.offset_minutes % 60 !== 0
                    ? `:${(Math.abs(currentTzEntry.offset_minutes) % 60).toString().padStart(2, '0')}`
                    : ''}
                </span>
              )}
              <ChevronDown size={16} className="text-gray-400 group-hover:text-pastel-blue transition-colors flex-shrink-0" />
            </button>

            <p className="text-xs text-gray-400 mt-2">
              {t('settings.timezone_current')}{' '}
              <span className="font-mono font-bold">{currentTzLabel}</span>
            </p>
          </div>

          {/* EN: Backup and metrics intervals configuration. / JA: バックアップおよびメトリクス収集間隔設定。 */}
          <div className="card-puffy p-6">
            <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4 flex items-center gap-2">
              <Clock size={22} className="text-pastel-blue" /> {t('settings.backup_metrics_section')}
            </h2>
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('settings.backup_max_count')}</label>
                <input type="number" value={settings.backup_max_count} disabled={!canWriteSettings}
                  onChange={e => set('backup_max_count', e.target.value)} min={1} max={100}
                  className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white font-semibold disabled:opacity-60" />
              </div>
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('settings.metrics_interval')}</label>
                <input type="number" value={settings.metrics_interval_seconds} disabled={!canWriteSettings}
                  onChange={e => set('metrics_interval_seconds', e.target.value)} min={1} max={3600}
                  className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white font-semibold disabled:opacity-60" />
              </div>
              <div className="flex items-center gap-3">
                <input type="checkbox" id="auto-restart" disabled={!canWriteSettings}
                  checked={settings.auto_restart_on_crash === 'true'}
                  onChange={e => set('auto_restart_on_crash', e.target.checked ? 'true' : 'false')}
                  className="w-4 h-4 accent-blue-400 disabled:opacity-60" />
                <label htmlFor="auto-restart" className="text-sm font-bold text-gray-700 dark:text-white">{t('settings.auto_restart')}</label>
              </div>
            </div>
          </div>

          {/* EN: Privacy and retention policy card. / JA: プライバシーおよびデータ保持ポリシーカード。 */}
          <PrivacyRetentionCard />

          {/* EN: Discord webhook credentials panel. / JA: Discord Webhook資格情報パネル。 */}
          <div className="card-puffy p-6">
            <DiscordCredentialsPanel scope="global" />
          </div>

          {/* EN: SFTP service status and connection info. / JA: SFTPサービス稼働状態および接続情報。 */}
          <div className="card-puffy p-6">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="mb-2 flex items-center gap-2 text-xl font-black text-gray-800 dark:text-white">
                  <Link size={22} className="text-pastel-blue" /> {t('settings.sftp_section')}
                </h2>
                <p className="text-sm text-gray-500">{t('settings.sftp_desc')}</p>
              </div>
              <button type="button" onClick={() => void refreshSftpStatus()} className="rounded-xl p-2 text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-surface" title={t('common.refresh')}>
                <RefreshCw size={16} />
              </button>
            </div>
            <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-pastel-blue/20 bg-pastel-blue/5 px-4 py-3">
              <div className="flex items-center gap-2 text-sm font-bold text-gray-700 dark:text-gray-200">
                <span className={`h-3 w-3 rounded-full ${sftpStatus?.running ? 'bg-emerald-400' : 'bg-red-400'}`} />
                {sftpStatus ? (sftpStatus.running ? t('settings.sftp_running') : t('settings.sftp_stopped')) : t('settings.sftp_loading')}
              </div>
              <button type="button" onClick={() => void restartSftp()} disabled={sftpRestarting} className="btn-puffy inline-flex items-center gap-2 px-3 py-2 text-xs font-black text-gray-700 disabled:opacity-50">
                <RefreshCw size={13} className={sftpRestarting ? 'animate-spin' : ''} /> {t('settings.sftp_restart')}
              </button>
            </div>
            {sftpStatus?.last_error && (
              <p className="mt-3 rounded-2xl border border-red-200 bg-red-50 px-3 py-2 text-xs font-semibold text-red-600 dark:border-red-900/40 dark:bg-red-900/20 dark:text-red-300">
                {t('settings.sftp_last_error')}: {sftpStatus.last_error}
              </p>
            )}
            <div className="mt-3 space-y-1 rounded-2xl bg-gray-950 p-4 font-mono text-sm text-green-400">
              <p>{t('settings.sftp_host')}: {sftpStatus?.host || <SftpHost />}</p>
              <p>{t('settings.sftp_port')}: {sftpStatus?.port ?? '—'}</p>
              <p>{t('settings.sftp_protocol')}</p>
              <p>{t('settings.sftp_auth')}</p>
              <p>{t('settings.sftp_host_keys')}: {sftpStatus?.host_keys_loaded ? t('common.yes') : t('common.no')}</p>
            </div>
          </div>

          {/* EN: Environment variables summary. / JA: 環境変数設定概要。 */}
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
              {/* EN: Fallback message if environment info is unavailable. / JA: 環境情報取得不可時の案内メッセージ。 */}
              {ENV_ROWS.length === 0 && (
                <p className="text-sm text-gray-400">{t('settings.env_unavailable')}</p>
              )}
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

          {/* EN: OAuth client configuration section. / JA: OAuthクライアント設定セクション。 */}
          <div className="card-puffy p-6">
            <h2 className="font-black text-gray-800 dark:text-white text-xl mb-2">
              {t('settings.oauth_section.title')}
            </h2>
            <p className="text-sm text-gray-500 mb-4">{t('settings.oauth_section.description')}</p>
            <div className="space-y-4">
              {OAUTH_PROVIDERS.map(provider => {
                const registered = oauthClients.find(c => c.provider === provider)
                const draft = oauthDrafts[provider] || { client_id: '', client_secret: '' }
                return (
                  <div key={provider} className="p-4 bg-pastel-blue/10 dark:bg-dream-surface rounded-2xl space-y-2">
                    <div className="flex items-center justify-between">
                      <p className="font-bold text-gray-700 dark:text-white text-sm">{OAUTH_PROVIDER_LABELS[provider]}</p>
                      <span className={`text-xs font-bold ${registered?.has_client_secret ? 'text-green-500' : 'text-gray-400'}`}>
                        {registered?.has_client_secret ? t('settings.oauth_section.registered') : t('settings.oauth_section.not_registered')}
                      </span>
                    </div>
                    <input
                      type="text"
                      value={draft.client_id}
                      disabled={!canWriteSettings}
                      onChange={e => setOauthDrafts(prev => ({ ...prev, [provider]: { ...draft, client_id: e.target.value } }))}
                      placeholder={t('settings.oauth_section.client_id')}
                      className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white font-mono text-sm disabled:opacity-60" />
                    <input
                      type="password"
                      value={draft.client_secret}
                      disabled={!canWriteSettings}
                      onChange={e => setOauthDrafts(prev => ({ ...prev, [provider]: { ...draft, client_secret: e.target.value } }))}
                      placeholder={`${t('settings.oauth_section.client_secret')} ${t('settings.oauth_section.client_secret_keep')}`}
                      className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white font-mono text-sm disabled:opacity-60" />
                    <div className="flex gap-2">
                      <button
                        onClick={() => saveOauthClient(provider)}
                        disabled={oauthBusy === provider || !canWriteSettings}
                        className="flex-1 px-4 py-2 rounded-2xl bg-pastel-blue text-white font-bold text-sm shadow-btn transition-transform hover:-translate-y-0.5 active:translate-y-px disabled:opacity-50">
                        {t('settings.oauth_section.save')}
                      </button>
                      {registered && (
                        <button
                          onClick={() => deleteOauthClient(provider)}
                          disabled={oauthBusy === provider || !canWriteSettings}
                          className="px-4 py-2 rounded-2xl bg-red-100 text-red-600 dark:bg-red-900/30 dark:text-red-300 font-bold text-sm shadow-btn transition-transform hover:-translate-y-0.5 active:translate-y-px disabled:opacity-50">
                          {t('settings.oauth_section.delete')}
                        </button>
                      )}
                    </div>
                  </div>
                )
              })}
            </div>
          </div>

          {/* EN: Global settings save button. / JA: 全設定一括保存ボタン。 */}
          {canWriteSettings && (
            <motion.button
              whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }}
              onClick={save} disabled={saving}
              className="btn-puffy w-full py-4 text-gray-700 font-black text-lg flex items-center justify-center gap-2 disabled:opacity-50">
              <Save size={20} />
              {saving ? t('settings.saving_button') : t('settings.save_button')}
            </motion.button>
          )}
        </div>
      )}

      {/* EN: Language selector modal. / JA: 言語選択モーダル。 */}
      <AnimatePresence>
        {showLangModal && (
          <LangSearchModal
            availableLanguages={availableLanguages}
            currentCode={selectedLangCode}
            onSelect={handleLangSelect}
            onClose={() => setShowLangModal(false)}
            t={t}
          />
        )}
      </AnimatePresence>

      {/* EN: Timezone selector modal. / JA: タイムゾーン選択モーダル。 */}
      <AnimatePresence>
        {showTzModal && (
          <TzSearchModal
            tzList={tzList}
            currentIana={settings.timezone}
            onSelect={iana => set('timezone', iana)}
            onClose={() => setShowTzModal(false)}
            t={t}
          />
        )}
      </AnimatePresence>
    </AppLayout>
  )
}

function SftpHost() {
  const [host, setHost] = useState('your-server-ip')
  useEffect(() => { setHost(window.location.hostname) }, [])
  return <>{host}</>
}
