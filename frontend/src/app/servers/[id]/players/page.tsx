'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server player management page (/servers/[id]/players) with search, auto-refresh, OP levels, and IP bans.
 * JA: 検索・自動更新、Java OP レベル管理、オフライン直接操作、および IP BAN 管理を備えたプレイヤー管理画面。
 */

import { useState } from 'react'
import { useParams } from 'next/navigation'
import { Crown, Eye, RefreshCw, Search, ShieldBan, Star, Users, UserX, X } from 'lucide-react'

import BackButton from '@/components/BackButton'
import ConfirmActionModal, { type ConfirmModalInputConfig } from '@/components/ConfirmActionModal'
import AppLayout from '@/components/layout/AppLayout'
import PlayerInventoryModal from '@/components/player/PlayerInventoryModal'
import PlayerIpBanSection from '@/components/player/PlayerIpBanSection'
import PlayerOfflineTab from '@/components/player/PlayerOfflineTab'
import PlayerOpsTab from '@/components/player/PlayerOpsTab'
import { PlayerBannedTab, PlayerWhitelistTab } from '@/components/player/PlayerWhitelistBanTabs'
import PlayerWhitelistToggleBar from '@/components/player/PlayerWhitelistToggleBar'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { usePlayerManagement } from '@/hooks/usePlayerManagement'
import { useServerPageTitle } from '@/hooks/useServerPageTitle'
import { playerApi } from '@/lib/api'
import { PERM } from '@/lib/permissions'

export default function PlayersPage() {
  const { t } = useI18n()
  const params = useParams()
  const serverId = params.id as string
  const { title: pageTitle } = useServerPageTitle(serverId, 'players.title')
  const { hasServerPermission } = useAuth()

  const canKick = hasServerPermission(PERM.PLAYER_KICK, serverId)
  const canBan = hasServerPermission(PERM.PLAYER_BAN, serverId)
  const canOp = hasServerPermission(PERM.PLAYER_OP, serverId)
  const canWhitelist = hasServerPermission(PERM.PLAYER_WHITELIST, serverId)

  const mgr = usePlayerManagement(serverId, t)
  const [tab, setTab] = useState<'online' | 'offline' | 'whitelist' | 'ops' | 'banned'>('online')

  const modalProps = (() => {
    if (!mgr.pendingAction) return null
    const { kind, player } = mgr.pendingAction
    const reasonCfg: ConfirmModalInputConfig | undefined =
      kind === 'kick' || kind === 'ban'
        ? { label: t('players.reason_label'), placeholder: t('players.reason_placeholder'), maxLength: 100 }
        : undefined
    const tone: 'danger' | 'warning' | 'info' = kind === 'ban' || kind === 'deop' ? 'danger' : kind === 'unban' ? 'info' : 'warning'
    const labelMap = {
      kick: t('players.kick'),
      ban: t('players.ban_btn'),
      op: t('players.op'),
      deop: t('players.deop'),
      wl_remove: t('common.delete'),
      unban: t('players.unban'),
    }
    return {
      tone,
      inputConfig: reasonCfg,
      title: t(`players.confirm_${kind}_title`, { name: player }),
      description: t(`players.confirm_${kind}_desc`, { name: player }),
      confirmLabel: labelMap[kind],
    }
  })()

  const TABS = [
    { key: 'online', label: t('players.online'), icon: Users, count: mgr.filteredOnline.length },
    { key: 'offline', label: t('players.offline_tab'), icon: UserX, count: mgr.offlineList.length },
    { key: 'whitelist', label: t('players.whitelist'), icon: Star, count: mgr.whitelistCount },
    { key: 'ops', label: t('players.ops'), icon: Crown, count: mgr.opsCount },
    { key: 'banned', label: t('players.ban_list'), icon: ShieldBan, count: mgr.bannedCount },
  ] as const

  return (
    <AppLayout requiredPermission="server.player.read" title={pageTitle} maxWidth="form">
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <BackButton serverId={serverId} />
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative min-w-[200px]">
              <Search size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
              <input
                value={mgr.searchQuery}
                onChange={(e) => mgr.setSearchQuery(e.target.value)}
                placeholder={t('players.search_placeholder')}
                className="w-full rounded-xl border border-pastel-blue/40 bg-white py-1.5 pl-8 pr-7 text-xs font-semibold text-gray-700 focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
              />
              {mgr.searchQuery && (
                <button type="button" onClick={() => mgr.setSearchQuery('')} aria-label={t('common.clear')} className="absolute right-2 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600">
                  <X size={12} />
                </button>
              )}
            </div>
            <button
              type="button"
              onClick={() => mgr.setAutoRefresh((v) => !v)}
              className={`rounded-xl border px-3 py-1.5 text-xs font-bold transition-colors ${
                mgr.autoRefresh
                  ? 'border-pastel-green bg-pastel-green/40 text-green-800 dark:border-dream-neon-green/60 dark:bg-green-900/30 dark:text-green-200'
                  : 'border-pastel-blue/35 bg-white text-gray-600 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300'
              }`}
            >
              {mgr.autoRefresh ? t('players.auto_refresh_on') : t('players.auto_refresh_off')}
            </button>
            <button
              type="button"
              onClick={() => void mgr.refreshLists(true)}
              disabled={mgr.refreshing}
              className="btn-puffy inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold text-gray-700 disabled:opacity-45"
            >
              <RefreshCw size={13} className={mgr.refreshing ? 'animate-spin' : ''} />
              <span>{t('common.refresh')}</span>
            </button>
          </div>
        </div>

        <PlayerWhitelistToggleBar
          supported={mgr.wlConfig.supported}
          enabled={mgr.wlConfig.enabled}
          busy={mgr.wlBusy}
          canEdit={canWhitelist}
          onToggle={(next) => void mgr.handleWhitelistToggle(next)}
        />

        <div className="flex flex-wrap gap-2">
          {TABS.map((tabItem) => (
            <button
              key={tabItem.key}
              type="button"
              onClick={() => setTab(tabItem.key)}
              className={`flex items-center gap-2 whitespace-nowrap rounded-xl px-4 py-2 text-sm font-bold transition-colors ${
                tab === tabItem.key
                  ? 'bg-pastel-blue text-gray-700 shadow-btn dark:text-dream-bg'
                  : 'bg-white text-gray-500 hover:bg-pastel-blue/20 dark:bg-dream-surface dark:text-gray-300 dark:hover:bg-pastel-blue/20'
              }`}
            >
              <tabItem.icon size={14} className="shrink-0" />
              <span>{tabItem.label}</span>
              <span className={`rounded-full px-1.5 py-0.5 font-mono text-[11px] ${tab === tabItem.key ? 'bg-black/10 font-bold text-gray-800 dark:bg-black/15 dark:text-dream-bg' : 'bg-black/5 text-gray-500 dark:bg-white/10 dark:text-gray-300'}`}>
                {tabItem.count}
              </span>
            </button>
          ))}
        </div>

        <div className="card-puffy p-4">
          {tab === 'online' && (
            <div>
              <p className="mb-3 text-sm font-semibold text-gray-500 dark:text-gray-400">
                {t('players.online_count', { count: mgr.filteredOnline.length })}
              </p>
              {mgr.filteredOnline.length === 0 ? (
                <div className="space-y-3 py-10 text-center text-gray-400 dark:text-gray-500">
                  <Users size={40} className="mx-auto opacity-30" />
                  <p>{t('players.no_online')}</p>
                  {mgr.offlineList.length > 0 && (
                    <button type="button" onClick={() => setTab('offline')} className="btn-puffy inline-flex items-center gap-2 whitespace-nowrap rounded-xl! px-4! py-2! text-xs font-bold text-gray-700! dark:text-white!">
                      <UserX size={14} className="shrink-0" />
                      <span>{t('players.offline_tab')} ({mgr.offlineList.length})</span>
                    </button>
                  )}
                </div>
              ) : (
                <div className="space-y-2">
                  {mgr.filteredOnline.map((p) => {
                    const matchedHist = mgr.historyList.find((h) => h.name === p)
                    const inspectId = matchedHist?.uuid || p
                    const isOp = mgr.opNameSet.has(p.toLowerCase())
                    return (
                      <div key={p} className="flex flex-col gap-2.5 rounded-xl border border-pastel-blue/25 bg-pastel-blue/10 px-4 py-3 shadow-sm transition hover:bg-pastel-blue/15 dark:border-dream-border/50 dark:bg-dream-surface dark:hover:bg-dream-bg/60 sm:flex-row sm:items-center sm:justify-between">
                        <div className="flex min-w-0 flex-1 items-center gap-3">
                          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-green-300 to-green-500 text-sm font-bold text-white">{p[0]?.toUpperCase() || 'P'}</div>
                          <span className="min-w-0 break-words font-bold text-gray-700 dark:text-white">{p}</span>
                        </div>
                        <div className="flex shrink-0 flex-wrap items-center justify-end gap-2">
                          <button type="button" onClick={() => mgr.setSelectedPlayer(inspectId)} className="inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded-xl border border-pastel-blue/30 bg-pastel-blue/20 px-2.5 py-1.5 text-xs font-bold text-gray-700 shadow-sm transition hover:bg-pastel-blue/30 dark:border-dream-border/60 dark:bg-dream-bg/50 dark:text-white dark:hover:bg-dream-bg/80">
                            <Eye size={12} className="shrink-0" /><span>{t('player_detail.inspect_btn')}</span>
                          </button>
                          {canKick && <button type="button" onClick={() => mgr.setPendingAction({ kind: 'kick', player: p })} className="shrink-0 whitespace-nowrap rounded-xl bg-yellow-100 px-3 py-1.5 text-xs font-bold text-yellow-700 shadow-sm transition hover:bg-yellow-200 dark:bg-yellow-900/40 dark:text-yellow-300">{t('players.kick')}</button>}
                          {canBan && <button type="button" onClick={() => mgr.setPendingAction({ kind: 'ban', player: p })} className="shrink-0 whitespace-nowrap rounded-xl bg-red-100 px-3 py-1.5 text-xs font-bold text-red-700 shadow-sm transition hover:bg-red-200 dark:bg-red-900/40 dark:text-red-300">{t('players.ban_btn')}</button>}
                          {canOp && (
                            <button type="button" onClick={() => mgr.setPendingAction({ kind: isOp ? 'deop' : 'op', player: p })} className={`shrink-0 whitespace-nowrap rounded-xl px-3 py-1.5 text-xs font-bold shadow-sm transition ${isOp ? 'bg-red-100 text-red-700 hover:bg-red-200 dark:bg-red-900/40 dark:text-red-300' : 'bg-blue-100 text-blue-700 hover:bg-blue-200 dark:bg-blue-900/40 dark:text-blue-300'}`}>
                              {isOp ? t('players.deop') : t('players.op')}
                            </button>
                          )}
                        </div>
                      </div>
                    )
                  })}
                </div>
              )}
            </div>
          )}

          {tab === 'offline' && (
            <PlayerOfflineTab
              players={mgr.offlineList}
              onInspect={(identifier) => mgr.setSelectedPlayer(identifier)}
              canBan={canBan}
              canOp={canOp}
              canWhitelist={canWhitelist}
              opNameSet={mgr.opNameSet}
              onBan={(name) => mgr.setPendingAction({ kind: 'ban', player: name })}
              onOp={(name) => mgr.setPendingAction({ kind: 'op', player: name })}
              onDeop={(name) => mgr.setPendingAction({ kind: 'deop', player: name })}
              onWhitelistAdd={(name) => void mgr.act(() => playerApi.whitelistAdd(serverId, name), t('players.added'))}
            />
          )}

          {tab === 'ops' && (
            <PlayerOpsTab
              ops={mgr.filteredOps}
              canOp={canOp}
              isBedrock={mgr.isBedrock}
              onGrantOp={async (name, level) => { mgr.setPendingAction({ kind: 'op', player: name, opLevel: level }) }}
              onUpdateLevel={mgr.updateOpLevel}
              onRevokeOp={async (name) => { mgr.setPendingAction({ kind: 'deop', player: name }) }}
            />
          )}

          {tab === 'whitelist' && (
            <PlayerWhitelistTab
              whitelist={mgr.filteredWhitelist}
              canWhitelist={canWhitelist}
              onAdd={(name) => mgr.act(() => playerApi.whitelistAdd(serverId, name), t('players.added'))}
              onRemove={async (name) => { mgr.setPendingAction({ kind: 'wl_remove', player: name }) }}
            />
          )}

          {tab === 'banned' && (
            <div>
              <PlayerBannedTab
                banned={mgr.filteredBanned}
                canBan={canBan}
                onUnban={async (name) => { mgr.setPendingAction({ kind: 'unban', player: name }) }}
              />
              <PlayerIpBanSection
                supported={mgr.ipBanSupported}
                bannedIps={mgr.filteredBannedIps}
                canBan={canBan}
                onBanIp={mgr.banIp}
                onUnbanIp={mgr.unbanIp}
              />
            </div>
          )}
        </div>
      </div>

      {mgr.selectedPlayer && (
        <PlayerInventoryModal
          isOpen={Boolean(mgr.selectedPlayer)}
          onClose={() => mgr.setSelectedPlayer(null)}
          serverId={serverId}
          playerIdentifier={mgr.selectedPlayer}
        />
      )}

      <ConfirmActionModal
        open={Boolean(modalProps)}
        tone={modalProps?.tone ?? 'warning'}
        title={modalProps?.title ?? ''}
        description={modalProps?.description ?? ''}
        confirmLabel={modalProps?.confirmLabel ?? t('common.confirm')}
        inputConfig={modalProps?.inputConfig}
        loading={mgr.actionBusy}
        onCancel={() => mgr.setPendingAction(null)}
        onConfirm={mgr.executePendingAction}
      />
    </AppLayout>
  )
}
