'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Players page (/servers/[id]/players): who is playing now, everyone who has joined, and who may join or manage.
 * JA: プレイヤー画面 (/servers/[id]/players)。参加中の人、参加したことがある人、参加や管理を許可した人を扱う。
 */
import { useState } from 'react'
import { useParams } from 'next/navigation'
import { Backpack, Crown, DoorOpen, History, RefreshCw, Search, ShieldBan, ShieldOff, Star, Trash2, Users } from 'lucide-react'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import PlayerAddForm from '@/components/player/PlayerAddForm'
import PlayerInventoryModal from '@/components/player/PlayerInventoryModal'
import PlayerIpBanSection from '@/components/player/PlayerIpBanSection'
import PlayerOpsTab from '@/components/player/PlayerOpsTab'
import PlayerRow, { PlayerBadge } from '@/components/player/PlayerRow'
import ActionMenu, { type ActionMenuItem } from '@/components/ui/ActionMenu'
import { INPUT_CLASS } from '@/components/ui/Field'
import SectionNav from '@/components/ui/SectionNav'
import Switch from '@/components/ui/Switch'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { usePlayerManagement } from '@/hooks/usePlayerManagement'
import { useServerPageTitle } from '@/hooks/useServerPageTitle'
import { playerApi } from '@/lib/api'
import { PERM } from '@/lib/permissions'
import { cn } from '@/lib/utils'

const CONFIRM = {
  kick: { tone: 'warning', label: 'players.kick', reason: true },
  ban: { tone: 'danger', label: 'players.ban_btn', reason: true },
  op: { tone: 'warning', label: 'players.op', reason: false },
  deop: { tone: 'danger', label: 'players.deop', reason: false },
  wl_remove: { tone: 'warning', label: 'players.remove', reason: false },
  unban: { tone: 'info', label: 'players.unban', reason: false },
} as const

type PlayersTab = 'online' | 'known' | 'whitelist' | 'ops' | 'banned'

export default function PlayersPage() {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const serverId = useParams().id as string
  const { title } = useServerPageTitle(serverId, 'players.title')
  const { hasServerPermission } = useAuth()
  const canKick = hasServerPermission(PERM.PLAYER_KICK, serverId)
  const canBan = hasServerPermission(PERM.PLAYER_BAN, serverId)
  const canOp = hasServerPermission(PERM.PLAYER_OP, serverId)
  const canWhitelist = hasServerPermission(PERM.PLAYER_WHITELIST, serverId)

  const mgr = usePlayerManagement(serverId, t)
  const [tab, setTab] = useState<PlayersTab>('online')
  const pending = mgr.pendingAction
  const confirm = pending && CONFIRM[pending.kind]
  const knownNames = [...new Set([...mgr.online, ...mgr.historyList.map((player) => player.name)].filter(Boolean))]

  const menuFor = (name: string, online: boolean): ActionMenuItem[] => {
    const isOp = mgr.opNameSet.has(name.toLowerCase())
    return [
      { key: 'whitelist', label: t('players.menu_whitelist'), icon: Star, onSelect: () => void mgr.act(() => playerApi.whitelistAdd(serverId, name), t('players.added')), hidden: !canWhitelist || mgr.whitelistNameSet.has(name.toLowerCase()) },
      { key: 'op', label: t('players.menu_op'), icon: Crown, onSelect: () => mgr.setPendingAction({ kind: 'op', player: name }), hidden: !canOp || isOp },
      { key: 'deop', label: t('players.deop'), icon: ShieldOff, onSelect: () => mgr.setPendingAction({ kind: 'deop', player: name }), hidden: !canOp || !isOp },
      { key: 'kick', label: t('players.menu_kick'), icon: DoorOpen, danger: true, onSelect: () => mgr.setPendingAction({ kind: 'kick', player: name }), hidden: !canKick || !online },
      { key: 'ban', label: t('players.menu_ban'), icon: ShieldBan, danger: true, onSelect: () => mgr.setPendingAction({ kind: 'ban', player: name }), hidden: !canBan },
    ]
  }
  const inspectButton = (id: string) => (
    <button type="button" onClick={() => mgr.setSelectedPlayer(id)} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
      <Backpack size={17} aria-hidden="true" /> {t('player_detail.inspect_btn')}
    </button>
  )
  const opBadge = (name: string) => mgr.opNameSet.has(name.toLowerCase()) && <PlayerBadge>{t('players.op_badge')}</PlayerBadge>
  const empty = (key: string) => (mgr.loaded ? (
    <p className="py-10 text-center text-sm font-semibold text-gray-600 dark:text-gray-300">{t(mgr.searchQuery.trim() ? 'players.no_match' : key)}</p>
  ) : <LoadingSpinner className="py-8" />)

  return (
    <AppLayout requiredPermission="server.player.read" title={title} maxWidth="form">
      <div className="space-y-4">
        <SectionNav
          fit="medium"
          label={t('players.title')}
          active={tab}
          onSelect={(key) => setTab(key as PlayersTab)}
          items={[
            { key: 'online', label: t('players.online'), icon: Users, count: mgr.loaded ? mgr.online.length : undefined },
            { key: 'known', label: t('players.offline_tab'), icon: History },
            { key: 'whitelist', label: t('players.whitelist'), icon: Star, count: mgr.loaded ? mgr.whitelistCount : undefined },
            { key: 'ops', label: t('players.ops'), icon: Crown, count: mgr.loaded ? mgr.opsCount : undefined },
            { key: 'banned', label: t('players.ban_list'), icon: ShieldBan, count: mgr.loaded ? mgr.bannedCount : undefined },
          ]}
        />
        <div className="card-puffy space-y-4 p-4 sm:p-5">
          <div className="flex items-center gap-2.5">
            <label className="relative min-w-0 flex-1">
              <span className="sr-only">{t('players.search_placeholder')}</span>
              <Search size={17} aria-hidden="true" className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-500 dark:text-gray-300" />
              <input type="search" value={mgr.searchQuery} onChange={(event) => mgr.setSearchQuery(event.target.value)} placeholder={t('players.search_placeholder')} className={cn(INPUT_CLASS, 'pl-10')} />
            </label>
            <ActionMenu
              items={[
                { key: 'refresh', label: t('common.refresh'), icon: RefreshCw, onSelect: () => void mgr.refreshLists(true), disabled: mgr.refreshing },
                { key: 'auto', label: t('players.auto_refresh'), icon: History, checked: mgr.autoRefresh, onSelect: () => mgr.setAutoRefresh((value) => !value) },
              ]}
            />
          </div>

          {tab === 'online' && (mgr.filteredOnline.length === 0 ? empty('players.no_online') : (
            <ul className="space-y-2.5">
              {mgr.filteredOnline.map((name) => (
                <PlayerRow key={name} name={name} online badges={opBadge(name)} action={inspectButton(mgr.historyList.find((player) => player.name === name)?.uuid || name)} menu={menuFor(name, true)} />
              ))}
            </ul>
          ))}

          {tab === 'known' && (mgr.offlineList.length === 0 ? empty('players.no_offline_players') : (
            <ul className="space-y-2.5">
              {mgr.offlineList.map((player) => (
                <PlayerRow
                  key={player.uuid || player.name}
                  name={player.name || t('players.unknown_name')}
                  badges={opBadge(player.name || '')}
                  detail={(
                    <>
                      {[player.last_seen && `${t('player_detail.last_seen')}: ${formatDateTZ(player.last_seen)}`, player.dimension].filter(Boolean).join(t('ui.list_separator'))}
                      <span className="block break-all font-mono text-xs">{player.uuid || t('players.unknown_uuid')}</span>
                    </>
                  )}
                  action={inspectButton(player.uuid || player.name)}
                  menu={player.name ? menuFor(player.name, false) : []}
                />
              ))}
            </ul>
          ))}

          {tab === 'whitelist' && (
            <div className="space-y-4">
              {mgr.wlConfig.supported && (
                <Switch checked={mgr.wlConfig.enabled} disabled={!canWhitelist || mgr.wlBusy} onChange={(next) => void mgr.handleWhitelistToggle(next)} label={t('players.whitelist_enforce_title')} description={t('players.whitelist_enforce_desc')} />
              )}
              {canWhitelist && <PlayerAddForm label={t('players.add')} suggestions={knownNames.filter((name) => !mgr.whitelistNameSet.has(name.toLowerCase()))} onAdd={(name) => mgr.act(() => playerApi.whitelistAdd(serverId, name), t('players.added'))} />}
              {mgr.filteredWhitelist.length === 0 ? empty('players.whitelist_empty') : (
                <ul className="space-y-2.5">
                  {mgr.filteredWhitelist.map((player) => (
                    <PlayerRow key={player.uuid || player.name} name={player.name} menu={[{ key: 'remove', label: t('players.remove'), icon: Trash2, danger: true, onSelect: () => mgr.setPendingAction({ kind: 'wl_remove', player: player.name }), hidden: !canWhitelist }]} />
                  ))}
                </ul>
              )}
            </div>
          )}

          {tab === 'ops' && (
            <PlayerOpsTab
              ops={mgr.filteredOps}
              canOp={canOp}
              isBedrock={mgr.isBedrock}
              suggestions={knownNames.filter((name) => !mgr.opNameSet.has(name.toLowerCase()))}
              onGrant={(name, level) => mgr.setPendingAction({ kind: 'op', player: name, opLevel: level })}
              onUpdateLevel={mgr.updateOpLevel}
              onRevoke={(name) => mgr.setPendingAction({ kind: 'deop', player: name })}
            />
          )}

          {tab === 'banned' && (
            <div className="space-y-4">
              {mgr.filteredBanned.length === 0 ? empty('players.ban_empty') : (
                <ul className="space-y-2.5">
                  {mgr.filteredBanned.map((player) => (
                    <PlayerRow
                      key={player.uuid || player.name}
                      name={player.name}
                      detail={player.reason && t('players.ban_reason', { reason: player.reason })}
                      action={canBan && <button type="button" onClick={() => mgr.setPendingAction({ kind: 'unban', player: player.name })} className="btn-plain min-h-11 px-4 text-sm">{t('players.unban')}</button>}
                    />
                  ))}
                </ul>
              )}
              <PlayerIpBanSection supported={mgr.ipBanSupported} bannedIps={mgr.filteredBannedIps} canBan={canBan} onBanIp={mgr.banIp} onUnbanIp={mgr.unbanIp} />
            </div>
          )}
        </div>
      </div>

      {mgr.selectedPlayer && <PlayerInventoryModal onClose={() => mgr.setSelectedPlayer(null)} serverId={serverId} playerIdentifier={mgr.selectedPlayer} />}
      <ConfirmActionModal
        open={Boolean(confirm)}
        tone={confirm?.tone ?? 'warning'}
        title={pending ? t(`players.confirm_${pending.kind}_title`, { name: pending.player }) : ''}
        description={pending ? t(`players.confirm_${pending.kind}_desc`, { name: pending.player }) : ''}
        confirmLabel={t(confirm?.label ?? 'common.confirm')}
        inputConfig={confirm?.reason ? { label: t('players.reason_label'), placeholder: t('players.reason_placeholder'), maxLength: 100 } : undefined}
        loading={mgr.actionBusy}
        onCancel={() => mgr.setPendingAction(null)}
        onConfirm={mgr.executePendingAction}
      />
    </AppLayout>
  )
}
