// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shared navigation configuration, group definitions, and active-route helpers for the sidebar.
 * JA: サイドバー向けの共有ナビゲーション定義、グループ構造、およびアクティブ判定ヘルパー。
 */
import type { ComponentType } from 'react'
import {
  LayoutDashboard,
  Server,
  BarChart3,
  Settings,
  Users,
  FileText,
  Workflow,
  FolderOpen,
  Bell,
  ShieldCheck,
  UserPlus,
  UserCog,
  KeyRound,
  BellRing,
  History,
  ArrowUpCircle,
  ShieldAlert,
  ClipboardList,
  Terminal,
  Package,
  Archive,
  Sliders,
  Activity,
  Globe,
} from 'lucide-react'
import { JavaCupIcon } from '@/components/icons/JavaCupIcon'

/**
 * EN: Sidebar navigation item definition with permission metadata.
 * JA: 権限メタデータを備えたサイドバーナビゲーション項目定義。
 */
export interface NavItem {
  href: string
  labelKey: string
  icon: ComponentType<{ size?: number; className?: string }>
  adminOnly?: boolean
  /**
   * EN: Required permission key to view this navigation item.
   * JA: 本ナビゲーション項目の表示に必要な権限キー。
   */
  requiredPermission?: string
  showTaskBadge?: boolean
  showUpdateBadge?: boolean
}

/**
 * EN: Collapsible group identifier for administrative navigation sections.
 * JA: 管理者ナビゲーションセクションの折りたたみグループ識別子。
 */
export type AdminNavGroupKey = 'operations' | 'access' | 'audit'

/**
 * EN: Grouped administrative navigation definition.
 * JA: グループ化された管理者ナビゲーション定義。
 */
export interface AdminNavGroup {
  key: AdminNavGroupKey
  labelKey: string
  items: NavItem[]
}

/**
 * EN: Primary user-level navigation menu items mapped to granular read permissions.
 * JA: 機能単位の閲覧権限に紐づけられた主要ナビゲーションメニュー項目。
 */
export const NAV_ITEMS: NavItem[] = [
  { href: '/dashboard', labelKey: 'nav.dashboard', icon: LayoutDashboard, requiredPermission: 'menu.dashboard.read' },
  { href: '/servers', labelKey: 'nav.servers', icon: Server, showTaskBadge: true, requiredPermission: 'menu.servers.read' },
  { href: '/analytics', labelKey: 'nav.analytics', icon: BarChart3, requiredPermission: 'menu.metrics.read' },
  { href: '/alerts', labelKey: 'nav.alerts', icon: BellRing, requiredPermission: 'menu.alerts.read' },
  { href: '/alerts/incidents', labelKey: 'nav.alert_incidents', icon: History, requiredPermission: 'menu.alerts.read' },
  { href: '/files', labelKey: 'nav.files', icon: FolderOpen, requiredPermission: 'menu.files.read' },
  { href: '/notifications', labelKey: 'nav.notifications', icon: Bell, requiredPermission: 'menu.notifications.read' },
  { href: '/security', labelKey: 'nav.personal_security', icon: KeyRound },
]

/**
 * EN: Administrative navigation items organized into logical operational groups with unique icons.
 * JA: 用途別の 3 グループと固有アイコンで整理された管理者ナビゲーション項目。
 */
export const ADMIN_NAV_GROUPS: AdminNavGroup[] = [
  {
    key: 'operations',
    labelKey: 'nav.admin_group_operations',
    items: [
      { href: '/admin/java', labelKey: 'nav.java', icon: JavaCupIcon, adminOnly: true, requiredPermission: 'menu.settings.read' },
      { href: '/admin/automation', labelKey: 'nav.automation', icon: Workflow, adminOnly: true, requiredPermission: 'menu.automation.read' },
      { href: '/admin/network', labelKey: 'nav.network', icon: Globe, adminOnly: true },
      { href: '/admin/settings', labelKey: 'nav.settings', icon: Settings, adminOnly: true, requiredPermission: 'menu.settings.read' },
      { href: '/admin/update', labelKey: 'nav.system_update', icon: ArrowUpCircle, adminOnly: true, showUpdateBadge: true },
    ],
  },
  {
    key: 'access',
    labelKey: 'nav.admin_group_access',
    items: [
      { href: '/admin/users', labelKey: 'nav.users', icon: Users, adminOnly: true, requiredPermission: 'user.read' },
      { href: '/admin/roles', labelKey: 'nav.roles', icon: ShieldCheck, adminOnly: true, requiredPermission: 'role.read' },
      { href: '/admin/groups', labelKey: 'nav.groups', icon: UserPlus, adminOnly: true, requiredPermission: 'group.read' },
      { href: '/admin/delegation', labelKey: 'nav.delegation', icon: UserCog, adminOnly: true, requiredPermission: 'delegation.read' },
      // EN: Security center is strictly restricted to administrator role accounts.
      // JA: 全体セキュリティ画面は管理者ロール専用としてアクセスを制御。
      { href: '/admin/security', labelKey: 'nav.security', icon: ShieldAlert, adminOnly: true },
    ],
  },
  {
    key: 'audit',
    labelKey: 'nav.admin_group_audit',
    items: [
      { href: '/admin/audit', labelKey: 'nav.audit', icon: ClipboardList, adminOnly: true, requiredPermission: 'menu.audit.read' },
      { href: '/admin/logs', labelKey: 'nav.admin_logs', icon: FileText, adminOnly: true },
    ],
  },
]

/**
 * EN: Per-server quick-jump sub-route metadata surfaced in the command palette.
 * JA: コマンドパレットに表示するサーバー個別サブルート項目の定義。
 */
export interface ServerSubroute {
  suffix: string
  labelKey: string
  icon: ComponentType<{ size?: number; className?: string }>
  requiredPermission?: string
  buildHref?: (serverId: string) => string
}

/**
 * EN: Resolve the destination App Router path for a per-server command palette entry.
 * JA: コマンドパレットのサーバー個別サブルート項目の遷移先パスを解決する。
 */
export function resolveServerSubrouteHref(sub: ServerSubroute, serverId: string): string {
  if (sub.buildHref) return sub.buildHref(serverId)
  return `/servers/${encodeURIComponent(serverId)}${sub.suffix}`
}

/**
 * EN: Per-server quick-jump sub-routes surfaced in the command palette.
 * JA: コマンドパレットから直接遷移可能なサーバー個別サブルート定義。
 */
export const SERVER_SUBROUTES: ServerSubroute[] = [
  { suffix: '', labelKey: 'command_palette.server_overview', icon: Server },
  { suffix: '/console', labelKey: 'command_palette.server_console', icon: Terminal },
  { suffix: '/logs', labelKey: 'command_palette.server_logs', icon: FileText },
  { suffix: '/files', labelKey: 'command_palette.server_files', icon: FolderOpen },
  { suffix: '/mods', labelKey: 'command_palette.server_mods', icon: Package },
  { suffix: '/backup', labelKey: 'command_palette.server_backups', icon: Archive },
  { suffix: '/settings', labelKey: 'command_palette.server_settings', icon: Sliders },
  {
    suffix: '/metrics',
    labelKey: 'command_palette.server_metrics',
    icon: Activity,
    requiredPermission: 'menu.metrics.read',
    buildHref: (serverId: string) => `/analytics?server=${encodeURIComponent(serverId)}`,
  },
]

/**
 * EN: Filter a navigation item based on admin role or required permission.
 * JA: 管理者ロールまたは保有権限に基づいてナビゲーション項目の表示可否を判定。
 */
export function canViewNavItem(
  item: NavItem,
  isAdmin: boolean,
  hasPermission: (perm: string) => boolean,
): boolean {
  if (isAdmin) return true
  if (item.adminOnly && !item.requiredPermission) return false
  if (!item.requiredPermission) return true
  return hasPermission(item.requiredPermission)
}

/**
 * EN: Determine whether a navigation item is active based on exact or longest prefix match.
 * JA: 完全一致または最長前方一致に基づいてナビゲーション項目がアクティブかを判定。
 */
export function isNavItemActive(itemHref: string, allHrefs: string[], pathname: string): boolean {
  if (pathname === itemHref) return true
  if (!pathname.startsWith(itemHref + '/')) return false

  const hasLongerMatch = allHrefs.some(other =>
    other !== itemHref &&
    (pathname === other || pathname.startsWith(other + '/')) &&
    other.length > itemHref.length
  )
  return !hasLongerMatch
}
