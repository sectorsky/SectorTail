'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shared 4-tab access management bar and beginner guide across users, roles, groups, and delegation pages.
 * JA: ユーザー・ロール・グループ・委任管理の 4 画面を横断する共通タブバーと使い分けガイド。
 */
import { useState } from 'react'
import Link from 'next/link'
import { motion, AnimatePresence } from 'framer-motion'
import { Users, ShieldCheck, UserPlus, UserCog, HelpCircle, ChevronDown } from 'lucide-react'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'

export type AccessTabKey = 'users' | 'roles' | 'groups' | 'delegation'

interface AccessManagementTabsProps {
  active: AccessTabKey
}

const TABS: Array<{
  key: AccessTabKey
  href: string
  labelKey: string
  perm: string
  guideKey: string
  icon: typeof Users
}> = [
  { key: 'users', href: '/admin/users', labelKey: 'nav.users', perm: 'user.read', guideKey: 'rbac.guide_users', icon: Users },
  { key: 'roles', href: '/admin/roles', labelKey: 'nav.roles', perm: 'role.read', guideKey: 'rbac.guide_roles', icon: ShieldCheck },
  { key: 'groups', href: '/admin/groups', labelKey: 'nav.groups', perm: 'group.read', guideKey: 'rbac.guide_groups', icon: UserPlus },
  { key: 'delegation', href: '/admin/delegation', labelKey: 'nav.delegation', perm: 'delegation.read', guideKey: 'rbac.guide_delegation', icon: UserCog },
]

/**
 * EN: Renders permission-filtered navigation tabs linking the four RBAC administration routes.
 * JA: 保有権限に応じて 4 つの RBAC 管理画面への共通タブナビゲーションを描画する。
 */
export default function AccessManagementTabs({ active }: AccessManagementTabsProps) {
  const { user, hasPermission } = useAuth()
  const { t } = useI18n()
  const [guideOpen, setGuideOpen] = useState(false)
  const isAdmin = user?.role === 'admin'

  const visibleTabs = TABS.filter(tab => isAdmin || hasPermission(tab.perm))

  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <nav aria-label={t('rbac.tabs_aria')} className="flex flex-wrap items-center gap-1.5">
          {visibleTabs.map(tab => {
            const isActive = tab.key === active
            const Icon = tab.icon
            return (
              <Link
                key={tab.key}
                href={tab.href}
                className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-2xl text-xs font-black transition-all ${
                  isActive
                    ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-gray-800 shadow-puffy'
                    : 'bg-white/80 dark:bg-dream-surface/80 border border-pastel-blue/25 dark:border-dream-border text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/20 dark:hover:bg-dream-surface'
                }`}
              >
                <Icon size={14} className={isActive ? 'text-blue-700' : ''} />
                <span>{t(tab.labelKey)}</span>
              </Link>
            )
          })}
        </nav>

        <button
          type="button"
          onClick={() => setGuideOpen(prev => !prev)}
          aria-expanded={guideOpen}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold border border-pastel-blue/30 dark:border-dream-border bg-white/80 dark:bg-dream-surface/80 text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/15 transition-colors"
        >
          <HelpCircle size={14} className="text-blue-500 dark:text-dream-neon-blue" />
          <span>{t('rbac.guide_toggle')}</span>
          <ChevronDown
            size={13}
            className={`transition-transform duration-200 ${guideOpen ? 'rotate-180' : 'rotate-0'}`}
          />
        </button>
      </div>

      <AnimatePresence initial={false}>
        {guideOpen && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.18 }}
            className="overflow-hidden"
          >
            <div className="rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-pastel-blue/10 dark:bg-dream-surface/70 p-3.5 grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4 text-xs">
              {TABS.map(tab => {
                const Icon = tab.icon
                return (
                  <div
                    key={tab.key}
                    className="rounded-xl bg-white/80 dark:bg-dream-bg/70 border border-pastel-blue/20 dark:border-dream-border p-2.5 space-y-1"
                  >
                    <p className="font-black text-gray-800 dark:text-white flex items-center gap-1.5">
                      <Icon size={13} className="text-blue-500 dark:text-dream-neon-blue" />
                      {t(tab.labelKey)}
                    </p>
                    <p className="text-[11px] font-semibold text-gray-500 dark:text-gray-300 leading-relaxed">
                      {t(tab.guideKey)}
                    </p>
                  </div>
                )
              })}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
