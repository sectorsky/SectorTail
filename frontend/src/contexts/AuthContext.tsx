'use client';

/**
 * EN: Authentication context providing user state, login/logout, MFA flows, and permission checks.
 * JA: ユーザー状態、ログイン/ログアウト、MFAフロー、および権限判定を提供する認証コンテキスト。
 */
import React, {
  createContext, useContext, useState,
  useEffect, useRef, ReactNode, useCallback,
} from 'react'
import Cookies from 'js-cookie'
import { authApi, setAuthCookie, clearAuthCookie } from '@/lib/api'
import type { RoleBrief } from '@/types'

export interface PermissionGrantBrief {
  permission_key: string
  effect: 'allow' | 'deny'
  server_id?: string | null
}

export interface AuthUser {
  id: string
  username: string
  display_name: string
  role: string
  is_active: boolean
  status: 'active' | 'disabled'
  permission_level: number
  language_preference: string
  /**
   * EN: Whether MFA (TOTP) is active on this account.
   * JA: アカウントでMFA (TOTP) が有効化されているかを示すフラグ。
   */
  mfa_enabled?: boolean
  /**
   * EN: Whether MFA is mandatory under policy but not yet configured.
   * JA: 運用方針上MFAが必須かつ未設定の状態であるかを示すフラグ。
   */
  mfa_required?: boolean
  /**
   * EN: MFA policy category (required, optional, disabled, or exempt).
   * JA: MFA運用区分（required=必須 / optional=任意 / disabled=不要 / exempt=免除）。
   */
  mfa_policy?: 'required' | 'optional' | 'disabled'
  /**
   * EN: Whether user chose to dismiss login-time MFA setup prompt.
   * JA: ログイン時のMFA設定案内を非表示にする設定フラグ。
   */
  mfa_setup_dismissed?: boolean
  /**
   * EN: Remaining count of unused one-time MFA recovery codes.
   * JA: 未使用の MFA ワンタイムリカバリーコード残数。
   */
  mfa_recovery_codes_remaining?: number
  /**
   * EN: Indicates whether the initial default administrator password is still in use.
   * JA: 初期管理者パスワードがそのまま使用されているかを示す警告フラグ。
   */
  default_password_active?: boolean
  /**
   * EN: Minimal role summaries assigned to this user.
   * JA: ユーザーに割り当てられたロールの最小情報。
   */
  roles?: RoleBrief[]
  /** EN: Aggregated permission keys derived from assigned roles. JA: ロール群から合算された permission key 配列。 */
  permissions?: string[]
  /**
   * EN: Active individual user-level permissions.
   * JA: 有効なユーザー個別権限（allow / deny および対象サーバー）。
   */
  permission_grants?: PermissionGrantBrief[]
  /**
   * EN: Group-derived permissions with lower priority than user grants.
   * JA: グループ由来の権限（優先度はユーザー個別権限より下位）。
   */
  group_permission_grants?: PermissionGrantBrief[]
  /**
   * EN: Server scope evaluation result (null=all servers allowed / string[]=allowed IDs only).
   * JA: サーバースコープ評価結果（null=全サーバー許可 / 配列=許可サーバーIDのみ）。
   */
  server_scope_allowed?: string[] | null
}

interface AuthContextType {
  user: AuthUser | null
  token: string | null
  login: (username: string, password: string) => Promise<void>
  /**
   * EN: Complete second-factor authentication with intermediate MFA token and TOTP or recovery code.
   * JA: 中間MFAトークンとTOTPまたはリカバリーコードを用いて2段階認証ログインを完了する。
   */
  loginWithMfa: (
    mfaToken: string,
    code: string,
    options?: { deferSetUser?: boolean },
  ) => Promise<{ access_token: string; recovery_codes?: string[] }>
  logout: () => void
  isLoading: boolean
  refreshUser: () => Promise<void>
  /**
   * EN: Update user state immediately following MFA configuration changes.
   * JA: MFA有効化時などにユーザー状態を即時更新するためのセッター。
   */
  setUser: React.Dispatch<React.SetStateAction<AuthUser | null>>
  /**
   * EN: Evaluate whether the authenticated user holds the specified permission key (fail-closed when missing).
   * JA: 指定された permission key を現在のユーザーが保持しているか判定する (未取得時は拒否 / admin は常に許可)。
   */
  hasPermission: (key: string) => boolean
  /**
   * EN: Evaluate server-scoped permission for a specific server instance.
   * JA: 対象サーバーインスタンス単位でサーバースコープ権限を評価する。
   */
  hasServerPermission: (key: string, serverId: string) => boolean
}

const AuthContext = createContext<AuthContextType | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user,      setUser]      = useState<AuthUser | null>(null)
  const [token,     setToken]     = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const mounted = useRef(false)

  const refreshUser = useCallback(async () => {
    try {
      const res = await authApi.me()
      setUser(res.data as AuthUser)
    } catch {}
  }, [])

  useEffect(() => {
    if (mounted.current) return
    mounted.current = true

    const t = Cookies.get('token')
    if (t) {
      setToken(t)
      authApi.me()
        .then(res => { setUser(res.data as AuthUser) })
        .catch((err: any) => {
          const status = err?.response?.status
          // EN: Clear auth token only on explicit rejection (401/403); preserve session during 502/network outages.
          // JA: 認証拒否 (401/403) の場合のみトークンを破棄し、502 等サーバー停止・起動待機時はセッションを維持する。
          if (status === 401 || status === 403) {
            clearAuthCookie()
            setToken(null)
            setUser(null)
          }
        })
        .finally(() => setIsLoading(false))
    } else {
      setIsLoading(false)
    }
  }, [])

  // EN: Re-sync user profile automatically when backend connectivity recovers from startup or outage.
  // JA: 起動完了やオフラインからの復帰検知時に保持していたトークンでユーザー情報を自動再同期する。
  useEffect(() => {
    const onRecovered = () => {
      const t = Cookies.get('token')
      if (t) {
        setToken(t)
        void refreshUser()
      }
    }
    window.addEventListener('sectortail:server-recovered', onRecovered)
    return () => window.removeEventListener('sectortail:server-recovered', onRecovered)
  }, [refreshUser])

  const login = async (username: string, password: string) => {
    const res = await authApi.login(username, password)
    const data = res.data
    //  MFA のログイン挙動はユーザーごとの運用区分 (mfa_policy) に従う。
    //   ・MFA 有効        → コード入力 (MFA_REQUIRED)
    //   ・必須かつ未設定  → 初回セットアップ強制 (MFA_SETUP_REQUIRED)
    //   ・任意かつ未設定  → セットアップ案内 (MFA_SUGGESTED。スキップ可能)
    //   ・不要            → 通常ログイン (案内なし)
    // 呼び出し側 (ログインページ) が code を検出して対応する UI へ遷移する。
    if (data?.mfa_required || data?.mfa_setup_required || data?.mfa_setup_suggested) {
      const err: any = new Error('mfa_required')
      err.code = data.mfa_setup_required
        ? 'MFA_SETUP_REQUIRED'
        : data.mfa_setup_suggested
          ? 'MFA_SUGGESTED'
          : 'MFA_REQUIRED'
      err.mfaToken = data.mfa_token
      throw err
    }
    const { access_token } = data
    setAuthCookie(access_token)
    setToken(access_token)
    const meRes = await authApi.me()
    setUser(meRes.data as AuthUser)
  }

  // EN: Step-2 login completion accepting either TOTP or backup recovery code.
  // JA: 中間 mfa_token と TOTP またはリカバリーコードでログイン第 2 段階を完了する。
  const loginWithMfa = async (
    mfaToken: string,
    code: string,
    options?: { deferSetUser?: boolean },
  ): Promise<{ access_token: string; recovery_codes?: string[] }> => {
    const res = await authApi.mfaVerify(mfaToken, code)
    const { access_token, recovery_codes } = res.data
    setAuthCookie(access_token)
    setToken(access_token)
    const hasIssuedCodes = Array.isArray(recovery_codes) && recovery_codes.length > 0
    if (!(options?.deferSetUser && hasIssuedCodes)) {
      const meRes = await authApi.me()
      setUser(meRes.data as AuthUser)
    }
    return { access_token, recovery_codes }
  }

  const logout = () => {
    try { authApi.logout().catch(() => {}) } catch {}
    clearAuthCookie()
    setToken(null)
    setUser(null)
    window.location.replace('/')
  }

  const hasPermission = useCallback((key: string) => {
    if (!user) return false
    // 優先順位 1: disabled ユーザーは一律拒否 (fail-safe)。
    if (!user.is_active) return false
    // 優先順位 2: 既存 admin 特権を尊重: role が admin なら常に許可。
    // (バックエンドの require_permission も同じ短絡経路を持つ)
    if (user.role === 'admin') return true
    // 優先順位 3〜8 (個別 deny / allow / グループ / ロール由来) は
    // バックエンド /auth/me の permissions 集合に合成済みのため、
    // ここではその集合の所属だけを見る (サーバー非依存キー)。
    if (!Array.isArray(user.permissions)) return false
    return user.permissions.includes(key)
  }, [user])

  //  グループ由来の個別権限評価。戻り値: 'allow' / 'deny' / undefined。
  // 対象サーバー限定 grant はグローバル grant より優先される。
  const hasGroupGrant = useCallback((key: string, serverId: string) => {
    if (!user || !key || !serverId) return undefined
    const grants = Array.isArray(user.group_permission_grants)
      ? user.group_permission_grants.filter((g) => g.permission_key === key)
      : []
    if (grants.some((g) => g.effect === 'deny' && (g.server_id === serverId || g.server_id === null || g.server_id === undefined))) {
      return 'deny'
    }
    if (grants.some((g) => g.effect === 'allow' && (g.server_id === serverId || g.server_id === null || g.server_id === undefined))) {
      return 'allow'
    }
    return undefined
  }, [user])

  //  サーバー依存 permission を「対象サーバー単位」で優先順位どおり評価する。
  //   (1) disabled → 拒否 / (2) admin → 許可
  //   (3) ユーザー個別 deny (対象 or グローバル) → 拒否
  //   (4) ユーザー個別 allow (対象 or グローバル) → 許可
  //   (5) グループ個別 deny → 拒否 (ユーザー個別 allow より弱い)
  //   (6) グループ個別 allow → 許可
  //   (7)(8) ユーザー直結 / グループ経由ロール由来 + サーバースコープ → 許可
  //   (9) サーバー限定 allow のみ → 許可 / (10) それ以外 → 拒否。
  // バックエンド permission_service.user_has_server_permission と 1:1 で一致させる。
  const hasServerPermission = useCallback((key: string, serverId: string) => {
    if (!user || !key || !serverId) return false
    if (!user.is_active) return false
    if (user.role === 'admin') return true
    const grants = Array.isArray(user.permission_grants)
      ? user.permission_grants.filter((g) => g.permission_key === key)
      : []
    // 個別 deny はあらゆる allow より優先 (対象サーバー限定 or グローバル)。
    if (grants.some((g) => g.effect === 'deny' && (g.server_id === serverId || g.server_id === null || g.server_id === undefined))) {
      return false
    }
    // 個別 allow (対象サーバー限定 or グローバル)。
    if (grants.some((g) => g.effect === 'allow' && (g.server_id === serverId || g.server_id === null || g.server_id === undefined))) {
      return true
    }
    // 優先順位 5: グループ個別 deny (ユーザー個別 allow より弱く、ロール由来より強い)。
    if (hasGroupGrant(key, serverId) === 'deny') return false
    // 優先順位 6: グループ個別 allow。
    if (hasGroupGrant(key, serverId) === 'allow') return true
    // ロール由来: permission key を保持し、かつ対象サーバーがスコープ内。
    if (!Array.isArray(user.permissions) || !user.permissions.includes(key)) return false
    if (user.server_scope_allowed === null) return true
    if (Array.isArray(user.server_scope_allowed)) return user.server_scope_allowed.includes(serverId)
    return false
  }, [user, hasGroupGrant])

  return (
    <AuthContext.Provider value={{ user, token, login, loginWithMfa, logout, isLoading, refreshUser, setUser, hasPermission, hasServerPermission }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
