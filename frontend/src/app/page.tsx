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
import { extractErrorMessage } from '@/lib/utils'
import toast from 'react-hot-toast'

export default function LoginPage() {
  const { login, user, isLoading } = useAuth()
  const { t } = useI18n()
  const router = useRouter()
  //[Fix③] router を ref で安定化する。useRouter() は毎レンダリングで
  // 同一オブジェクトを返すとは限らないため、依存配列には含めない。
  const routerRef = useRef(router)
  useEffect(() => { routerRef.current = router }, [router])

  const [username,   setUsername]   = useState('')
  const [password,   setPassword]   = useState('')
  const[submitting, setSubmitting] = useState(false)
  const [mounted,    setMounted]    = useState(false)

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
      // [今回修正] disabled アカウント等、サーバーが返す i18n キーを翻訳して表示する。
      // 従来どおり汎用エラーは login.error にフォールバックする。
      toast.error(extractErrorMessage(e, t('login.error'), t))
    } finally {
      setSubmitting(false)
    }
  }

  if (!mounted || isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark">
        <div className="text-center">
          <div className="w-16 h-16 mx-auto mb-4 bg-gradient-to-br from-pastel-blue to-pastel-pink rounded-3xl shadow-puffy flex items-center justify-center text-3xl animate-bounce">
            🌿
          </div>
          <p className="font-bold text-gray-500">{t('common.loading')}</p>
        </div>
      </div>
    )
  }

  if (user) return null

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark relative overflow-hidden">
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
            <div className="w-20 h-20 mx-auto mb-4 bg-gradient-to-br from-pastel-blue to-pastel-pink rounded-3xl shadow-puffy flex items-center justify-center text-4xl">
              🌿
            </div>
            <h1 className="text-3xl font-black text-gray-800 dark:text-white">
              Sector<span className="text-pink-400">-</span>Tail
            </h1>
            <p className="text-gray-500 dark:text-gray-400 text-sm mt-1">
              Minecraft Server Manager
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label className="block text-sm font-bold text-gray-600 dark:text-gray-300 mb-2">
                {t('login.username')}
              </label>
              <input
                type="text"
                value={username}
                onChange={e => setUsername(e.target.value)}
                placeholder="admin"
                required
                autoComplete="username"
                className="w-full px-4 py-3 rounded-2xl border-2 border-pastel-blue/50 bg-white/80 dark:bg-dream-surface dark:border-dream-border dark:text-white focus:outline-none focus:border-pastel-blue dark:focus:border-dream-neon-blue font-semibold transition-colors"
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
                className="w-full px-4 py-3 rounded-2xl border-2 border-pastel-blue/50 bg-white/80 dark:bg-dream-surface dark:border-dream-border dark:text-white focus:outline-none focus:border-pastel-blue dark:focus:border-dream-neon-blue font-semibold transition-colors"
              />
            </div>

            <motion.button
              type="submit"
              disabled={submitting}
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              className="w-full btn-puffy py-4 text-lg text-gray-700 font-black rounded-2xl disabled:opacity-70 disabled:cursor-not-allowed"
            >
              {submitting ? t('login.submitting') : t('login.submit_btn')}
            </motion.button>
          </form>

          <p className="text-center text-xs text-gray-400 mt-6">
            {t('login.hint')}
          </p>
        </div>
      </motion.div>
    </div>
  )
}
