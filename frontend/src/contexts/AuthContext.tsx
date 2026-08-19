'use client'
/**
 * AuthContext
 *
 * [今回拡張]
 *   - AuthUser に is_active / status / permission_level を追加
 *     (拡張された /api/auth/me のレスポンスに対応。権限制御に利用)。
 *   - logout() でサーバー側の /auth/logout を呼び監査ログを記録するようにした。
 *     トークン破棄自体は従来通り Cookie 削除で行う (既存方式は壊さない)。
 */
import React, {
  createContext, useContext, useState,
  useEffect, useRef, ReactNode,
} from 'react'
import Cookies from 'js-cookie'
import { authApi, setAuthCookie, clearAuthCookie } from '@/lib/api'

export interface AuthUser {
  id: string
  username: string
  display_name: string
  role: string
  /** [今回追加] アカウント有効フラグ / 状態 / 権限レベル */
  is_active: boolean
  status: 'active' | 'disabled'
  permission_level: number
  /** DB に保存されたユーザーの言語設定。空文字はブラウザ言語自動検知を意味する */
  language_preference: string
}

interface AuthContextType {
  user: AuthUser | null
  token: string | null
  login: (username: string, password: string) => Promise<void>
  logout: () => void
  isLoading: boolean
  /** ログイン後に /auth/me を再取得して user を更新する（言語設定変更後に使用） */
  refreshUser: () => Promise<void>
}

const AuthContext = createContext<AuthContextType | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user,      setUser]      = useState<AuthUser | null>(null)
  const [token,     setToken]     = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const mounted = useRef(false)

  const refreshUser = async () => {
    try {
      const res = await authApi.me()
      setUser(res.data as AuthUser)
    } catch {}
  }

  useEffect(() => {
    if (mounted.current) return
    mounted.current = true

    const t = Cookies.get('token')
    if (t) {
      setToken(t)
      authApi.me()
        .then(res => { setUser(res.data as AuthUser) })
        .catch(() => {
          // 無効 / 失効済みトークン (disabled 化・パスワード変更による失効を含む)
          // は Cookie を破棄して未ログイン状態に戻す。
          clearAuthCookie()
          setToken(null)
          setUser(null)
        })
        .finally(() => setIsLoading(false))
    } else {
      setIsLoading(false)
    }
  }, [])

  const login = async (username: string, password: string) => {
    const res = await authApi.login(username, password)
    const { access_token } = res.data
    // cookie の secure 属性は HTTPS 配下でのみ立てる (setAuthCookie 側で分岐)。
    setAuthCookie(access_token)
    setToken(access_token)
    const meRes = await authApi.me()
    setUser(meRes.data as AuthUser)
  }

  const logout = () => {
    // [今回拡張] サーバー側にログアウトを通知して監査ログに記録する。
    // 失敗してもローカルのログアウト処理は必ず完了させる (安定動作優先)。
    try { authApi.logout().catch(() => {}) } catch {}
    clearAuthCookie()
    setToken(null)
    setUser(null)
    window.location.replace('/')
  }

  return (
    <AuthContext.Provider value={{ user, token, login, logout, isLoading, refreshUser }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
