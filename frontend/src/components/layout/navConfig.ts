// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Single definition of the app's navigation: five main destinations, the pages behind "Settings", and the tabs
 *     of the notifications and server areas. The sidebar, mobile tab bar, settings hub, and command palette all read
 *     from here, so a page added once appears everywhere.
 * JA: アプリのナビゲーション定義。5 つの主要な行き先、「設定」の先にある画面、お知らせとサーバー内のタブをまとめる。
 *     サイドバー・スマホのタブバー・設定の入口・コマンドパレットはすべてここを参照するため、画面の追加は 1 か所で済む。
 */
import type { ComponentType } from 'react'
import {
  Archive,
  ArrowUpCircle,
  Award,
  BarChart3,
  Bell,
  BellRing,
  ClipboardList,
  FileText,
  FolderOpen,
  Globe,
  Heart,
  History,
  Home,
  KeyRound,
  MonitorCog,
  Package,
  Server,
  Settings,
  ShieldAlert,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Terminal,
  UserCog,
  UserPlus,
  UserRound,
  Users,
  Workflow,
} from 'lucide-react'
import { JavaCupIcon } from '@/components/icons/JavaCupIcon'
import { PERM } from '@/lib/permissions'
import { isPluginCapableProxy, isProxyServerType } from '@/lib/serverTypes'

export type NavIcon = ComponentType<{ size?: number; className?: string }>

export interface NavItem {
  href: string
  labelKey: string
  icon: NavIcon
  descKey?: string
  adminOnly?: boolean
  requiredPermission?: string
  /** EN: Earlier names of the page, matched by the command palette only. JA: 以前の画面名。コマンドパレットの検索だけに使う。 */
  aliasKey?: string
}

export type NoticeTabKey = 'inbox' | 'rules' | 'incidents'

export const NOTICE_TABS: Array<NavItem & { key: NoticeTabKey }> = [
  { key: 'inbox', href: '/notifications', labelKey: 'nav.notifications', icon: Bell, requiredPermission: 'menu.notifications.read' },
  { key: 'incidents', href: '/alerts/incidents', labelKey: 'nav.alert_incidents', icon: History, requiredPermission: 'menu.alerts.read', aliasKey: 'nav.alias.alert_incidents' },
  { key: 'rules', href: '/alerts', labelKey: 'nav.alerts', icon: BellRing, requiredPermission: 'menu.alerts.read', aliasKey: 'nav.alias.alerts' },
]

export type PrimaryNavKey = 'home' | 'servers' | 'notices' | 'analytics' | 'settings'

export interface PrimaryNavItem extends NavItem {
  key: PrimaryNavKey
  /** EN: Path prefixes that belong to this destination. JA: この行き先に属するパスの接頭辞。 */
  sections: string[]
  /** EN: Shorter label for the mobile tab bar. JA: スマホのタブバー用の短い表示名。 */
  shortLabelKey?: string
}

export const PRIMARY_NAV: PrimaryNavItem[] = [
  { key: 'home', href: '/dashboard', labelKey: 'nav.dashboard', icon: Home, requiredPermission: 'menu.dashboard.read', sections: ['/dashboard'], aliasKey: 'nav.alias.dashboard' },
  { key: 'servers', href: '/servers', labelKey: 'nav.servers', icon: Server, requiredPermission: 'menu.servers.read', sections: ['/servers', '/server-groups', '/files'], aliasKey: 'nav.alias.servers' },
  { key: 'notices', href: '/notifications', labelKey: 'nav.notices', shortLabelKey: 'nav.notices_short', icon: Bell, sections: ['/notifications', '/alerts'] },
  { key: 'analytics', href: '/analytics', labelKey: 'nav.analytics', icon: BarChart3, requiredPermission: 'menu.metrics.read', sections: ['/analytics'], aliasKey: 'nav.alias.analytics' },
  { key: 'settings', href: '/settings', labelKey: 'nav.settings_hub', icon: Settings, sections: ['/settings', '/security', '/admin', '/support', '/contributors'] },
]

export type SettingsGroupKey = 'personal' | 'shared' | 'people' | 'system' | 'records' | 'about'

/** EN: Colour family that tells the groups apart at a glance. JA: グループを一目で見分けるための色の系統。 */
export type SettingsGroupTone = 'pink' | 'blue' | 'purple' | 'green' | 'yellow' | 'gray'

export interface SettingsGroup {
  key: SettingsGroupKey
  labelKey: string
  icon: NavIcon
  tone: SettingsGroupTone
  items: NavItem[]
}

export const SETTINGS_GROUPS: SettingsGroup[] = [
  {
    key: 'personal',
    labelKey: 'settings_hub.group_personal',
    icon: UserRound,
    tone: 'pink',
    items: [{ href: '/security', labelKey: 'nav.personal_security', descKey: 'settings_hub.desc_security', aliasKey: 'nav.alias.personal_security', icon: KeyRound }],
  },
  {
    key: 'shared',
    labelKey: 'settings_hub.group_shared',
    icon: Server,
    tone: 'blue',
    items: [
      { href: '/admin/network', labelKey: 'nav.network', descKey: 'settings_hub.desc_network', icon: Globe, adminOnly: true },
      { href: '/admin/automation', labelKey: 'nav.automation_all', descKey: 'settings_hub.desc_automation', icon: Workflow, adminOnly: true, requiredPermission: 'menu.automation.read' },
      { href: '/admin/java', labelKey: 'nav.java', descKey: 'settings_hub.desc_java', aliasKey: 'nav.alias.java', icon: JavaCupIcon, adminOnly: true, requiredPermission: 'menu.settings.read' },
    ],
  },
  {
    key: 'people',
    labelKey: 'nav.admin_group_access',
    icon: Users,
    tone: 'purple',
    items: [
      { href: '/admin/users', labelKey: 'nav.users', descKey: 'settings_hub.desc_users', aliasKey: 'nav.alias.users', icon: Users, adminOnly: true, requiredPermission: 'user.read' },
      { href: '/admin/roles', labelKey: 'nav.roles', descKey: 'settings_hub.desc_roles', aliasKey: 'nav.alias.roles', icon: ShieldCheck, adminOnly: true, requiredPermission: 'role.read' },
      { href: '/admin/groups', labelKey: 'nav.groups', descKey: 'settings_hub.desc_groups', aliasKey: 'nav.alias.groups', icon: UserPlus, adminOnly: true, requiredPermission: 'group.read' },
      { href: '/admin/delegation', labelKey: 'nav.delegation', descKey: 'settings_hub.desc_delegation', aliasKey: 'nav.alias.delegation', icon: UserCog, adminOnly: true, requiredPermission: 'delegation.read' },
      { href: '/admin/security', labelKey: 'nav.security', descKey: 'settings_hub.desc_admin_security', aliasKey: 'nav.alias.security', icon: ShieldAlert, adminOnly: true },
    ],
  },
  {
    key: 'system',
    labelKey: 'settings_hub.group_system',
    icon: MonitorCog,
    tone: 'green',
    items: [
      { href: '/admin/settings', labelKey: 'nav.settings', descKey: 'settings_hub.desc_settings', icon: SlidersHorizontal, adminOnly: true, requiredPermission: 'menu.settings.read' },
      { href: '/admin/update', labelKey: 'nav.system_update', descKey: 'settings_hub.desc_update', aliasKey: 'nav.alias.system_update', icon: ArrowUpCircle, adminOnly: true },
    ],
  },
  {
    key: 'records',
    labelKey: 'nav.admin_group_audit',
    icon: ClipboardList,
    tone: 'yellow',
    items: [
      { href: '/admin/audit', labelKey: 'nav.audit', descKey: 'settings_hub.desc_audit', aliasKey: 'nav.alias.audit', icon: ClipboardList, adminOnly: true, requiredPermission: 'menu.audit.read' },
      { href: '/admin/logs', labelKey: 'nav.admin_logs', descKey: 'settings_hub.desc_logs', icon: FileText, adminOnly: true },
    ],
  },
  {
    key: 'about',
    labelKey: 'settings_hub.group_about',
    icon: Sparkles,
    tone: 'gray',
    items: [
      { href: '/support', labelKey: 'nav.support', descKey: 'settings_hub.desc_support', icon: Heart },
      { href: '/contributors', labelKey: 'nav.contributors', descKey: 'settings_hub.desc_contributors', icon: Award },
    ],
  },
]

/**
 * EN: Pages reached from inside another area, listed so the command palette can still find them.
 * JA: 他の画面の中から開く画面。コマンドパレットで見つけられるように列挙する。
 */
export const SECONDARY_PAGES: NavItem[] = [
  { href: '/files', labelKey: 'nav.files', icon: FolderOpen, requiredPermission: 'menu.files.read' },
]

export type ServerTabKey = 'overview' | 'console' | 'players' | 'mods' | 'backup' | 'automation' | 'files' | 'settings'

export interface ServerTab {
  key: ServerTabKey
  suffix: string
  labelKey: string
  /** EN: Name with a line break, for phones. JA: スマホ用に、改行位置を決めた名前。 */
  compactLabelKey?: string
  icon: NavIcon
  permission: string
  /** EN: Further sub-paths shown under this tab. JA: このタブに含める他の下位パス。 */
  also?: string[]
}

export const SERVER_TABS: ServerTab[] = [
  { key: 'overview', suffix: '', labelKey: 'server_tabs.overview', icon: Server, permission: PERM.SERVER_READ },
  { key: 'console', suffix: '/console', labelKey: 'server_tabs.console', icon: Terminal, permission: PERM.CONSOLE_READ, also: ['/logs'] },
  { key: 'players', suffix: '/players', labelKey: 'server_tabs.players', icon: Users, permission: PERM.PLAYER_READ },
  { key: 'mods', suffix: '/mods', labelKey: 'server_tabs.mods', compactLabelKey: 'server_tabs.mods_compact', icon: Package, permission: PERM.FILE_READ },
  { key: 'backup', suffix: '/backup', labelKey: 'server_tabs.backup', compactLabelKey: 'server_tabs.backup_compact', icon: Archive, permission: PERM.BACKUP_READ },
  { key: 'automation', suffix: '/automation', labelKey: 'server_tabs.automation', compactLabelKey: 'server_tabs.automation_compact', icon: Workflow, permission: PERM.AUTOMATION_READ },
  { key: 'files', suffix: '/files', labelKey: 'server_tabs.files', icon: FolderOpen, permission: PERM.FILE_READ },
  { key: 'settings', suffix: '/settings', labelKey: 'server_tabs.settings', icon: Settings, permission: PERM.SERVER_SETTINGS_READ },
]

export interface ServerDestination {
  suffix: string
  labelKey: string
  icon: NavIcon
  permission?: string
  requiredPermission?: string
  buildHref?: (serverId: string) => string
}

/**
 * EN: Every per-server destination offered by the command palette.
 * JA: コマンドパレットで提示する、サーバーごとの行き先の一覧。
 */
export const SERVER_DESTINATIONS: ServerDestination[] = [
  ...SERVER_TABS,
  { suffix: '/logs', labelKey: 'server_tabs.logs', icon: FileText, permission: PERM.CONSOLE_READ },
  {
    suffix: '/analytics',
    labelKey: 'nav.analytics',
    icon: BarChart3,
    requiredPermission: 'menu.metrics.read',
    buildHref: (serverId) => `/analytics?server=${encodeURIComponent(serverId)}`,
  },
]

export function serverHref(serverId: string, suffix = ''): string {
  return `/servers/${encodeURIComponent(serverId)}${suffix}`
}

export function resolveServerDestinationHref(destination: ServerDestination, serverId: string): string {
  return destination.buildHref ? destination.buildHref(serverId) : serverHref(serverId, destination.suffix)
}

/**
 * EN: Filter a navigation item based on admin role or required permission.
 * JA: 管理者ロールまたは保有権限に基づいてナビゲーション項目の表示可否を判定。
 */
export function canViewNavItem(item: NavItem, isAdmin: boolean, hasPermission: (perm: string) => boolean): boolean {
  if (isAdmin) return true
  if (item.adminOnly && !item.requiredPermission) return false
  if (!item.requiredPermission) return true
  return hasPermission(item.requiredPermission)
}

/**
 * EN: Main destinations this user can open. "Notifications" leads to the first of its tabs the user may see.
 * JA: このユーザーが開ける主要な行き先。「お知らせ」は、閲覧できる最初のタブへ移動する。
 */
export function visiblePrimaryNav(isAdmin: boolean, hasPermission: (perm: string) => boolean): PrimaryNavItem[] {
  return PRIMARY_NAV.flatMap((item) => {
    if (item.key !== 'notices') return canViewNavItem(item, isAdmin, hasPermission) ? [item] : []
    const first = NOTICE_TABS.find((tab) => canViewNavItem(tab, isAdmin, hasPermission))
    return first ? [{ ...item, href: first.href }] : []
  })
}

export function visibleSettingsGroups(isAdmin: boolean, hasPermission: (perm: string) => boolean): SettingsGroup[] {
  return SETTINGS_GROUPS.map((group) => ({
    ...group,
    items: group.items.filter((item) => canViewNavItem(item, isAdmin, hasPermission)),
  })).filter((group) => group.items.length > 0)
}

export function findActivePrimary(pathname: string): PrimaryNavKey | null {
  const inSection = (section: string) => pathname === section || pathname.startsWith(`${section}/`)
  return PRIMARY_NAV.find((item) => item.sections.some(inSection))?.key ?? null
}

/**
 * EN: Tabs for one server, limited to what its edition supports and the user may open.
 * JA: 1 台のサーバーに表示するタブ。種別が対応し、ユーザーが開けるものに限る。
 */
export function visibleServerTabs(
  serverId: string,
  serverType: string | undefined,
  hasPermission: (perm: string) => boolean,
  hasServerPermission: (perm: string, serverId: string) => boolean,
): ServerTab[] {
  return SERVER_TABS.filter((tab) => {
    if (tab.key === 'mods') {
      if (isProxyServerType(serverType) && !isPluginCapableProxy(serverType)) return false
      if (!hasPermission(PERM.MENU_MODS_READ)) return false
    }
    return hasServerPermission(tab.permission, serverId)
  })
}

export function findActiveServerTab(pathname: string, serverId: string): ServerTabKey {
  const rest = pathname.slice(serverHref(serverId).length)
  const matches = (suffix: string) => rest === suffix || rest.startsWith(`${suffix}/`)
  return SERVER_TABS.find((tab) => tab.suffix && [tab.suffix, ...(tab.also ?? [])].some(matches))?.key ?? 'overview'
}
