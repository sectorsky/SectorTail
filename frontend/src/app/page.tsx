'use client'
import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { motion } from 'framer-motion'
import { useAuth } from '@/contexts/AuthContext'
import toast from 'react-hot-toast'

export default function LoginPage() {
  const { login, user, isLoading } = useAuth()
  const router = useRouter()
  const [username, setUsername]   = useState('')
  const [password, setPassword]   = useState('')
  const [submitting, setSubmitting] = useState(false)
  // ⑤修正: クライアント側でマウントされたかどうかを追跡し、
  //         SSR 時にフォームを描画しないようにする（ハイドレーションエラー回避）
  const [mounted, setMounted] = useState(false)

  useEffect(() => {
    setMounted(true)
  }, [])

  // ⑤修正: ログイン済みなら /dashboard へ。
  //         isLoading 中はリダイレクトしない（ホワイトスクリーン防止）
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
      toast.success('ログイン成功！🎉')
      router.replace('/dashboard')
    } catch {
      toast.error('ユーザー名またはパスワードが間違っています')
    } finally {
      setSubmitting(false)
    }
  }

  // ⑤修正: マウント前またはローディング中はスプラッシュ表示（ホワイトスクリーン防止）
  if (!mounted || isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark">
        <div className="text-center">
          <div className="w-16 h-16 mx-auto mb-4 bg-gradient-to-br from-pastel-blue to-pastel-pink rounded-3xl shadow-puffy flex items-center justify-center text-3xl animate-bounce">
            🌿
          </div>
          <p className="font-bold text-gray-500">読み込み中...</p>
        </div>
      </div>
    )
  }

  // ログイン済みならリダイレクト待ち（フォームを見せない）
  if (user) return null

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark relative overflow-hidden">
      {/* Decorative blobs */}
      <div className="absolute top-20 left-20 w-64 h-64 bg-pastel-pink/40 rounded-full blur-3xl animate-float" />
      <div className="absolute bottom-20 right-20 w-80 h-80 bg-pastel-blue/40 rounded-full blur-3xl animate-float" style={{ animationDelay: '1.5s' }} />

      <motion.div
        initial={{ opacity: 0, y: 40, scale: 0.95 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ type: 'spring', stiffness: 200, damping: 20 }}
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
                ユーザー名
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
                パスワード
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
              {submitting ? '🔄 ログイン中...' : '🚀 ログイン'}
            </motion.button>
          </form>

          <p className="text-center text-xs text-gray-400 mt-6">
            初期ログイン情報: admin / admin
          </p>
        </div>
      </motion.div>
    </div>
  )
}
