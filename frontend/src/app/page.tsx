'use client'
/**
 * LoginPage
 *
 * [Fix③] GET / の無限ループ修正
 *
 * 旧実装の問題:
 *   useEffect([mounted, user, isLoading, router]) の依存配列に `router` が含まれており、
 *   Next.js 16 + React 19 では useRouter() が毎レンダリングで新しい参照を返す場合がある。
 *   また、layout.tsx の SW 登録で controllerchange → location.reload() のループが起きており、
 *   リロードのたびに / への GET が繰り返されていた（そちらは layout.tsx で修正済み）。
 *
 * 修正:
 *   - `router` を依存配列から除外し、useRef で参照を安定化する。
 *     これにより router 参照の変化で effect が再実行されなくなる。
 *   - `mounted` も依存から除外（mount 後に一度だけ確認すれば十分）。
 *   - 実際にリダイレクトを起こす条件（user 確定 + isLoading 完了）のみを依存に残す。
 *   - [追加修正] ダッシュボードのレンダリング停止を防ぐため、`router.replace` ではなく
 *     `window.location.replace` を使用し、コンテキストをクリーンな状態で再初期化させる。
 */
import { useState, useEffect, useRef } from 'react'
import { useRouter } from 'next/navigation'
import { motion } from 'framer-motion'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { authApi, setAuthCookie } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import toast from 'react-hot-toast'
// [今回追加] MFA セットアップ用 QR コード表示コンポーネント (②)
import QrCode from '@/components/security/QrCode'
// [改修②] 国旗付きリッチ言語セレクター (全体設定画面のデザインを共通化)
import LanguageSelector from '@/components/LanguageSelector'
// [改修⑥] ログインボタンの 🚀 絵文字の代わりに「扉に入る」アイコンを表示
import { DoorOpen } from 'lucide-react'

export default function LoginPage() {
  const { login, loginWithMfa, user, isLoading } = useAuth()
  const { t, applyLang, availableLanguages } = useI18n()
  const router = useRouter()
  //[Fix③] router を ref で安定化する。useRouter() は毎レンダリングで
  // 同一オブジェクトを返すとは限らないため、依存配列には含めない。
  const routerRef = useRef(router)
  useEffect(() => { routerRef.current = router }, [router])
  useEffect(() => {
    if (user?.language_preference && availableLanguages.some(item => item.code === user.language_preference)) {
      applyLang(user.language_preference)
    }
  }, [user, availableLanguages, applyLang])

  const [username,   setUsername]   = useState('')
  const [password,   setPassword]   = useState('')
  const[submitting, setSubmitting] = useState(false)
  const [mounted,    setMounted]    = useState(false)
  // [今回追加] MFA (TOTP) 第 2 段階の状態。mfaToken は /auth/login が返す
  // scope=mfa_pending の短期トークン (通常 API には使えない)。
  const [mfaToken, setMfaToken] = useState<string | null>(null)
  const [mfaCode, setMfaCode] = useState('')
  // 管理者の初回セットアップ時のみ、発行されたシークレット / URI を保持する。
  const [mfaSetup, setMfaSetup] = useState<{ uri: string; secret: string } | null>(null)
  const [mfaSetupLoading, setMfaSetupLoading] = useState(false)
  // [今回追加] 運用区分「任意」の案内モード (セットアップをスキップしてログイン可能)。
  const [mfaSuggested, setMfaSuggested] = useState(false)
  // [今回追加] 「次回から表示しない」チェック。ON で MFA 案内を抑止する
  // (セキュリティ設定画面から再度表示できる)。
  const [mfaDismiss, setMfaDismiss] = useState(false)

  useEffect(() => { setMounted(true) }, [])

  // [Fix③] 依存配列から router を除外し、user と isLoading の変化のみを監視する。
  // router は routerRef 経由で安定して参照する。
  useEffect(() => {
    if (!mounted) return
    if (!isLoading && user) {
      // [追加修正] クライアントサイドナビゲーションによる状態の不整合を防ぐため、
      // ブラウザレベルでリロードを伴う遷移を行う
      window.location.replace('/dashboard')
    }
  }, [mounted, user, isLoading])
  // 意図的に router/routerRef を依存から外している（ref の変化は副作用を引き起こさない）
  // eslint-disable-next-line react-hooks/exhaustive-deps

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitting(true)
    try {
      await login(username, password)
      toast.success(t('login.success'))
      // [追加修正] クライアントサイドナビゲーションによる状態の不整合を防ぐため、
      // ブラウザレベルでリロードを伴う遷移を行う
      window.location.replace('/dashboard')
    } catch (e: any) {
      // [今回改修] MFA 第 2 段階への遷移 (コード入力 / 初回セットアップ [必須] /
      // セットアップ案内 [任意・スキップ可能])。旧「管理者限定の初回必須登録」は廃止。
      if (e?.code === 'MFA_REQUIRED' || e?.code === 'MFA_SETUP_REQUIRED' || e?.code === 'MFA_SUGGESTED') {
        setMfaToken(e.mfaToken)
        setMfaSuggested(e.code === 'MFA_SUGGESTED')
        setMfaDismiss(false)
        if (e.code === 'MFA_SETUP_REQUIRED' || e.code === 'MFA_SUGGESTED') {
          setMfaSetupLoading(true)
          try {
            const res = await authApi.mfaBootstrap(e.mfaToken)
            setMfaSetup(res.data)
          } catch (be: any) {
            toast.error(extractErrorMessage(be, t('mfa.setup_load_error'), t))
            setMfaToken(null)
            setMfaSuggested(false)
            setMfaDismiss(false)
          } finally {
            setMfaSetupLoading(false)
          }
        }
        setSubmitting(false)
        return
      }
      // [今回修正] disabled アカウント等、サーバーが返す i18n キーを翻訳して表示する。
      // 従来どおり汎用エラーは login.error にフォールバックする。
      toast.error(extractErrorMessage(e, t('login.error'), t))
    } finally {
      setSubmitting(false)
    }
  }

  // [今回追加] MFA コード送信 (ログイン第 2 段階)。成功時はダッシュボードへ遷移する。
  // 「次回から表示しない」が ON の場合は、コード検証前に案内抑止フラグを保存する。
  const handleMfaSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!mfaToken) return
    setSubmitting(true)
    try {
      if (mfaDismiss) {
        try { await authApi.mfaDismiss(mfaToken) } catch {}
      }
      await loginWithMfa(mfaToken, mfaCode)
      toast.success(t('login.success'))
      window.location.replace('/dashboard')
    } catch (err: any) {
      toast.error(extractErrorMessage(err, t('mfa.invalid_code'), t))
    } finally {
      setSubmitting(false)
    }
  }

  // [今回追加] 運用区分「任意」の案内をスキップしてログインを完了する。
  // 「次回から表示しない」が ON の場合は、ログイン完了前に案内抑止フラグを保存する。
  const handleMfaSkip = async () => {
    if (!mfaToken || submitting) return
    setSubmitting(true)
    try {
      if (mfaDismiss) {
        try { await authApi.mfaDismiss(mfaToken) } catch {}
      }
      const res = await authApi.mfaSkip(mfaToken)
      setAuthCookie(res.data.access_token)
      toast.success(t('login.success'))
      // AuthContext をクリーンに再初期化させるためブラウザレベルで遷移する
      window.location.replace('/dashboard')
    } catch (err: any) {
      toast.error(extractErrorMessage(err, t('login.error'), t))
      setSubmitting(false)
    }
  }

  if (!mounted || isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark">
        <div className="text-center">
          {/* [改修①] ロゴ背景 (グラデーション + 角丸 + 影) の表示領域を削除し、
              icon-pwa.svg をコンテナ (w-16 h-16) いっぱいに表示する。
              SVG 自体が rx=112 の角丸を持つため見た目の角丸は維持される。
              バウンスアニメーションはコンテナ側に残し挙動は変更しない。 */}
          <div className="w-16 h-16 mx-auto mb-4 animate-bounce">
            {/* [i18n] alt のハードコード英語を common.logo_alt キーに置き換え */}
            <img src="/images/icon-pwa.svg" alt={t('common.logo_alt')} className="h-full w-full" />
          </div>
          <p className="font-bold text-gray-500">{t('common.loading')}</p>
        </div>
      </div>
    )
  }

  if (user) return null

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark relative overflow-hidden">
      {/* [改修②] 言語切替を全体設定と同デザインのリッチセレクター (国旗付き) に変更。
          ログイン / MFA 両画面で共通表示される。 */}
      <div className="absolute right-4 top-4 z-20">
        <LanguageSelector />
      </div>
      <div className="absolute top-20 left-20 w-64 h-64 bg-pastel-pink/30 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute bottom-20 right-20 w-80 h-80 bg-pastel-blue/30 rounded-full blur-3xl pointer-events-none" />

      <motion.div
        initial={{ opacity: 0, y: 30 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, ease: 'easeOut' }}
        className="relative z-10 w-full max-w-md mx-4"
      >
        <div className="card-puffy p-10">
          {/* ロゴ */}
          <div className="text-center mb-8">
            {/* [改修①] ログイン / MFA 認証画面共通ヘッダーのロゴ背景
                (グラデーション + 角丸 + 影) の表示領域を削除し、
                icon-pwa.svg をコンテナ (w-20 h-20) いっぱいに表示する。 */}
            <div className="w-20 h-20 mx-auto mb-4">
              {/* [i18n] alt のハードコード英語を common.logo_alt キーに置き換え */}
              <img src="/images/icon-pwa.svg" alt={t('common.logo_alt')} className="h-full w-full" />
            </div>
            <h1 className="text-3xl font-black text-gray-800 dark:text-white">
              Sector<span className="text-pink-400">-</span>Tail
            </h1>
            <p className="text-gray-500 dark:text-gray-400 text-sm mt-1">
              {t('app_tagline')}
            </p>
          </div>

          {mfaToken ? (
            // [今回追加] MFA 第 2 段階フォーム (TOTP コード入力 / 管理者の初回セットアップ)
            <form onSubmit={handleMfaSubmit} className="space-y-5">
              <div>
                <p className="mb-2 text-sm font-bold text-gray-600 dark:text-gray-300">
                  {t(mfaSuggested
                    ? 'mfa.setup_suggested_title'
                    : mfaSetup || mfaSetupLoading ? 'mfa.setup_title' : 'mfa.code_title')}
                </p>
                <p className="mb-3 text-xs text-gray-400">
                  {t(mfaSuggested
                    ? 'mfa.setup_suggested_desc'
                    : mfaSetup || mfaSetupLoading ? 'mfa.setup_desc' : 'mfa.code_desc')}
                </p>
                {mfaSetupLoading && (
                  <p className="mb-3 text-xs text-gray-400">{t('common.loading')}</p>
                )}
                {mfaSetup && (
                  <div className="mb-4 space-y-2 rounded-2xl bg-pastel-blue/10 p-4 dark:bg-dream-surface">
                    {/* [今回追加] ② セットアップキー (手動入力) に加えて QR コードを表示する */}
                    <p className="text-xs font-bold text-gray-500 dark:text-gray-300">{t('mfa.setup_qr_label')}</p>
                    <div className="flex justify-center py-1">
                      <QrCode value={mfaSetup.uri} />
                    </div>
                    <p className="text-xs font-bold text-gray-500 dark:text-gray-300">{t('mfa.setup_secret_label')}</p>
                    <p className="break-all font-mono text-sm font-black tracking-widest text-gray-800 dark:text-white">
                      {mfaSetup.secret}
                    </p>
                    <p className="break-all font-mono text-[10px] text-gray-400">{mfaSetup.uri}</p>
                    <p className="text-[11px] font-bold text-amber-500">{t('mfa.save_hint')}</p>
                  </div>
                )}
                <label className="block text-sm font-bold text-gray-600 dark:text-gray-300 mb-2">
                  {t('mfa.code_label')}
                </label>
                <input
                  type="text"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  value={mfaCode}
                  onChange={e => setMfaCode(e.target.value)}
                  placeholder={t('mfa.code_placeholder')}
                  required
                  className="w-full px-4 py-3 rounded-2xl border-2 border-pastel-blue/50 bg-white/80 text-gray-800 dark:bg-dream-surface dark:border-dream-border dark:text-white focus:outline-none focus:border-pastel-blue font-semibold tracking-[0.5em] text-center text-lg"
                />
              </div>
              <motion.button
                type="submit"
                disabled={submitting || mfaSetupLoading}
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                className="w-full btn-puffy py-4 text-lg text-gray-700 font-black rounded-2xl disabled:opacity-70 disabled:cursor-not-allowed"
              >
                {submitting ? t('mfa.verifying') : t('mfa.verify_btn')}
              </motion.button>
              {/* [今回改修] ① 「次回から表示しない」チェックボックスは運用区分「任意」
                  (スキップ可能) の案内画面でのみ表示する。運用区分「必須」かつ未設定の
                  強制登録画面では非表示とし、必須ユーザーが案内を抑止できないようにする。
                  セキュリティ設定から再表示できる。 */}
              {mfaSuggested && (
                <label className="flex cursor-pointer items-center gap-2 rounded-xl border border-pastel-blue/30 px-3 py-2 text-xs font-bold text-gray-500 hover:bg-pastel-blue/10 dark:border-dream-border dark:text-gray-300">
                  <input
                    type="checkbox"
                    checked={mfaDismiss}
                    onChange={(e) => setMfaDismiss(e.target.checked)}
                    className="h-4 w-4 accent-pastel-blue"
                  />
                  {t('mfa.setup_dont_show_again')}
                </label>
              )}
              {/* [今回追加] 運用区分「任意」のみスキップ可能 (必須は表示しない) */}
              {mfaSuggested && (
                <button
                  type="button"
                  onClick={handleMfaSkip}
                  disabled={submitting}
                  className="w-full rounded-2xl border-2 border-pastel-blue/40 py-3 text-sm font-bold text-gray-500 hover:bg-pastel-blue/10 disabled:opacity-60 dark:border-dream-border dark:text-gray-300"
                >
                  {t('mfa.setup_skip_btn')}
                </button>
              )}
              <button
                type="button"
                onClick={() => { setMfaToken(null); setMfaCode(''); setMfaSetup(null); setMfaSuggested(false); setMfaDismiss(false) }}
                className="w-full text-xs font-bold text-gray-400 hover:text-gray-600"
              >
                {t('mfa.back_to_login')}
              </button>
            </form>
          ) : (
          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label className="block text-sm font-bold text-gray-600 dark:text-gray-300 mb-2">
                {t('login.username')}
              </label>
              <input
                type="text"
                value={username}
                onChange={e => setUsername(e.target.value)}
                placeholder={t('login.username_placeholder')}
                required
                autoComplete="username"
                className="w-full px-4 py-3 rounded-2xl border-2 border-pastel-blue/50 bg-white/80 text-gray-800 dark:bg-dream-surface dark:border-dream-border dark:text-white focus:outline-none focus:border-pastel-blue dark:focus:border-dream-neon-blue font-semibold transition-colors"
              />
            </div>
            <div>
              <label className="block text-sm font-bold text-gray-600 dark:text-gray-300 mb-2">
                {t('login.password')}
              </label>
              <input
                type="password"
                value={password}
                onChange={e => setPassword(e.target.value)}
                placeholder="••••••••"
                required
                autoComplete="current-password"
                className="w-full px-4 py-3 rounded-2xl border-2 border-pastel-blue/50 bg-white/80 text-gray-800 dark:bg-dream-surface dark:border-dream-border dark:text-white focus:outline-none focus:border-pastel-blue dark:focus:border-dream-neon-blue font-semibold transition-colors"
              />
            </div>

            <motion.button
              type="submit"
              disabled={submitting}
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              className="w-full btn-puffy py-4 text-lg text-gray-700 font-black rounded-2xl disabled:opacity-70 disabled:cursor-not-allowed"
            >
              {submitting
                ? t('login.submitting')
                : (
                  <span className="inline-flex items-center justify-center gap-2">
                    {/* [改修⑥] 🚀 絵文字の代わりに「扉に入る」DoorOpen アイコン */}
                    <DoorOpen size={20} strokeWidth={2.5} />
                    {t('login.submit_btn')}
                  </span>
                )}
            </motion.button>
          </form>
          )}
          {/* [改修⑤] 初期ログイン情報 (admin / admin) の画面表示を廃止。
              初期認証情報は README.md のクイックスタートに記載する。 */}
        </div>
      </motion.div>
    </div>
  )
}
