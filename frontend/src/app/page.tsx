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
// [今回追加] MFA セットアップ / コード入力用ステップフォーム
import MfaStepForm from '@/components/auth/MfaStepForm'
// [改修②] 国旗付きリッチ言語セレクター (全体設定画面のデザインを共通化)
import LanguageSelector from '@/components/LanguageSelector'
// [改修⑥] ログインボタンの 🚀 絵文字の代わりに「扉に入る」アイコンを表示
import { DoorOpen, Info } from 'lucide-react'
// [今回追加: TSK-02/TSK-03] 「アプリについて」共通モーダル (ログイン前でも利用可能)
import AboutAppModal from '@/components/about/AboutAppModal'
import ThemeToggle from '@/components/ThemeToggle'
import { appInfo, resolveLocalizedText } from '@/lib/appInfo'

export default function LoginPage() {
  const { login, loginWithMfa, user, isLoading } = useAuth()
  const { t, lang, applyLang, availableLanguages } = useI18n()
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

  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [mounted, setMounted] = useState(false)
  const [mfaToken, setMfaToken] = useState<string | null>(null)
  const [mfaCode, setMfaCode] = useState('')
  const [mfaSetup, setMfaSetup] = useState<{ uri: string; secret: string } | null>(null)
  const [mfaSetupLoading, setMfaSetupLoading] = useState(false)
  const [mfaSuggested, setMfaSuggested] = useState(false)
  const [mfaDismiss, setMfaDismiss] = useState(false)
  // [今回追加: TSK-03] 「アプリについて」モーダルの開閉状態。
  // フォームの state は本ページ側に残るため、モーダル開閉で入力内容は消えない。
  const [aboutOpen, setAboutOpen] = useState(false)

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
      // [今回修正] ネットワーク接続障害 (バックエンド未起動・接続遮断) を検出し、
      // 誤認を招く「ユーザー名またはパスワードが間違っています」ではなく
      // 適切な接続エラーメッセージを表示する。
      const isNetworkError =
        e?.code === 'ERR_NETWORK' ||
        e?.message === 'Network Error' ||
        e?.name === 'TypeError' ||
        (!e?.response && Boolean(e?.request))
      const fallbackMsg = isNetworkError ? t('login.network_error') : t('login.error')
      toast.error(extractErrorMessage(e, fallbackMsg, t))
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
      <div className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark relative overflow-hidden">
        <div className="absolute right-4 top-4 z-20 flex items-center gap-2">
          <ThemeToggle />
          <LanguageSelector />
        </div>
        <div className="text-center">
          {/* [改修①] ロゴ背景 (グラデーション + 角丸 + 影) の表示領域を削除し、
              icon-pwa.svg をコンテナ (w-16 h-16) いっぱいに表示する。
              SVG 自体が rx=112 の角丸を持つため見た目の角丸は維持される。
              バウンスアニメーションはコンテナ側に残し挙動は変更しない。 */}
          <div className="w-16 h-16 mx-auto mb-4 animate-bounce">
            {/* [i18n] alt のハードコード英語を common.logo_alt キーに置き換え */}
            <img src={appInfo.logo} alt={t('common.logo_alt')} className="h-full w-full object-contain" />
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
      <div className="absolute right-4 top-4 z-20 flex items-center gap-2">
        <ThemeToggle />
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
              <img src={appInfo.logo} alt={t('common.logo_alt')} className="h-full w-full object-contain" />
            </div>
            <h1 className="text-3xl font-black text-gray-800 dark:text-white">
              {appInfo.name}
            </h1>
            <p className="text-gray-500 dark:text-gray-400 text-sm mt-1">
              {resolveLocalizedText(appInfo.tagline, lang)}
            </p>
          </div>

          {mfaToken ? (
            <MfaStepForm
              t={t}
              mfaCode={mfaCode}
              setMfaCode={setMfaCode}
              mfaSuggested={mfaSuggested}
              mfaSetup={mfaSetup}
              mfaSetupLoading={mfaSetupLoading}
              mfaDismiss={mfaDismiss}
              setMfaDismiss={setMfaDismiss}
              submitting={submitting}
              onSubmit={handleMfaSubmit}
              onSkip={handleMfaSkip}
              onCancel={() => {
                setMfaToken(null)
                setMfaCode('')
                setMfaSetup(null)
                setMfaSuggested(false)
                setMfaDismiss(false)
              }}
            />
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
          {/* [今回追加: TSK-03] ログインカード下部の「アプリについて」導線。
              MFA ステップフォーム表示中も常時表示する (作業コンテキスト維持)。 */}
          <div className="mt-6 pt-4 border-t border-pastel-blue/20 dark:border-dream-border text-center">
            <button
              type="button"
              onClick={() => setAboutOpen(true)}
              className="inline-flex items-center gap-1.5 text-sm font-bold text-gray-500 dark:text-gray-400 hover:text-blue-500 dark:hover:text-dream-neon-blue transition-colors"
            >
              <Info size={14} />
              {t('about.link')}
            </button>
          </div>
          {/* [改修⑤] 初期ログイン情報 (admin / admin) の画面表示を廃止。
              初期認証情報は README.md のクイックスタートに記載する。 */}
        </div>
      </motion.div>
      {/* [今回追加: TSK-03] 「アプリについて」共通モーダル。
          fixed 配置のため既存レイアウトへの影響はない。 */}
      <AboutAppModal open={aboutOpen} onClose={() => setAboutOpen(false)} />
    </div>
  )
}
