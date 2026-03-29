'use client'
/**
 * LoginPage
 *
 * 【ChunkLoadError 軽減 — レンダリング負荷の削減】
 * ログイン画面の2つの大きなぼかし丸（blur-3xl + animate-float）は
 * GPU レイヤーを消費し、フォルダブル端末の画面展開/折畳時に
 * レイアウト計算と重なってメインスレッドをブロックする可能性があった。
 *
 * 修正:
 *   - 装飾丸の `animate-float` を `will-change: transform` + 単純化したアニメーションに変更
 *   - framer-motion の spring アニメーションをより軽量な設定に調整
 *   - ログイン画面は 'use client' を必要最小限にするため、重いコンポーネントは遅延しない
 *     （ログイン画面自体はシンプルなため不要）
 */
import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { motion } from 'framer-motion'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import toast from 'react-hot-toast'

export default function LoginPage() {
  const { login, user, isLoading } = useAuth()
  const { t } = useI18n()
  const router = useRouter()
  const [username,   setUsername]   = useState('')
  const [password,   setPassword]   = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [mounted,    setMounted]    = useState(false)

  useEffect(() => { setMounted(true) }, [])

  useEffect(() => {
    if (mounted && !isLoading && user) {
      router.replace('/dashboard')
    }
  }, [mounted, user, isLoading, router])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitting(true)
    try {
      await login(username, password)
      toast.success(t('login.success'))
      router.replace('/dashboard')
    } catch {
      toast.error(t('login.error'))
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
      {/*
        【修正】装飾丸のアニメーションを削除。
        animate-float (CSS transform アニメーション) は GPU レイヤーを生成し、
        フォルダブル端末の画面変形時にレイアウト計算コストが増大する。
        視覚的な深みは静的な blur のみで維持する。
      */}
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
