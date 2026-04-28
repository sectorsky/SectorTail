'use client'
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
    // 修正 (HTTPS 対応): cookie の secure 属性は HTTPS 配下でのみ立てる。
    //   localhost / ローカル IP の HTTP 開発環境では secure を立てると
    //   cookie が保存されずログインできなくなるため、setAuthCookie 側で分岐する。
    setAuthCookie(access_token)
    setToken(access_token)
    const meRes = await authApi.me()
    setUser(meRes.data as AuthUser)
  }

  const logout = () => {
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
