'use client'
import React, {
  createContext, useContext, useState,
  useEffect, useRef, ReactNode,
} from 'react'
import Cookies from 'js-cookie'
import { authApi } from '@/lib/api'

interface AuthUser {
  id: string
  username: string
  display_name: string
  role: string
}

interface AuthContextType {
  user: AuthUser | null
  token: string | null
  login: (username: string, password: string) => Promise<void>
  logout: () => void
  isLoading: boolean
}

const AuthContext = createContext<AuthContextType | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser]       = useState<AuthUser | null>(null)
  const [token, setToken]     = useState<string | null>(null)
  // ⑤修正: 初期値を true にすることでサーバー側レンダリング時に
  //         「未確認」状態を維持し、クライアント hydration 後に正しく評価する
  const [isLoading, setIsLoading] = useState(true)
  // ⑤修正: マウント済みフラグで SSR → クライアント の二重実行を防ぐ
  const mounted = useRef(false)

  useEffect(() => {
    // 既にマウント済みなら二重実行しない
    if (mounted.current) return
    mounted.current = true

    const t = Cookies.get('token')
    if (t) {
      setToken(t)
      authApi.me()
        .then(res => { setUser(res.data) })
        .catch(() => {
          // トークン無効 → クリア
          Cookies.remove('token')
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
    // ⑤修正: sameSite='lax' で IP アクセス時のクッキー送信を保証
    Cookies.set('token', access_token, {
      expires: 1,
      sameSite: 'lax',
    })
    setToken(access_token)
    const meRes = await authApi.me()
    setUser(meRes.data)
  }

  const logout = () => {
    Cookies.remove('token')
    setToken(null)
    setUser(null)
    // ⑤修正: router.push ではなく location.replace でリダイレクトループを防ぐ
    window.location.replace('/')
  }

  return (
    <AuthContext.Provider value={{ user, token, login, logout, isLoading }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
