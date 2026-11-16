'use client'

/**
 * EN: Server player management page (/servers/[id]/players) for managing online players, offline players, whitelists, and bans.
 * JA: オンライン・オフラインプレイヤー一覧、ホワイトリスト、BANリスト、および所持品インベントリ閲覧を管理するサーバープレイヤー管理画面 (/servers/[id]/players)。
 */

import { useCallback, useEffect, useState } from 'react'
import { useParams } from 'next/navigation'
import AppLayout from '@/components/layout/AppLayout'
import BackButton from '@/components/BackButton'
import PlayerInventoryModal from '@/components/player/PlayerInventoryModal'
import PlayerOfflineTab, { type OfflinePlayerSummary } from '@/components/player/PlayerOfflineTab'
import PlayerOpsTab, { type OpEntry } from '@/components/player/PlayerOpsTab'
import { PlayerBannedTab, PlayerWhitelistTab } from '@/components/player/PlayerWhitelistBanTabs'
import { playerApi } from '@/lib/api'
import { Users, ShieldBan, Star, UserX, Eye, Crown } from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { toastInfo, toastWarning } from '@/components/icons/yumekawaToast'
import { useServerPageTitle } from '@/hooks/useServerPageTitle'
// EN: Evaluate server-scoped player action permissions (kick, ban, op, whitelist).
// JA: サーバー単位のプレイヤー操作権限（キック、BAN、OP付与、ホワイトリスト）を評価。
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'

/**
 * EN: Server player management page component.
 * JA: サーバープレイヤー管理ページコンポーネント。
 */
export default function PlayersPage() {
  const { t } = useI18n()
  const params   = useParams()
  const serverId = params.id as string
  // EN: Generate dynamic page title using server name.
  // JA: サーバー名を含む動的ページタイトルを生成。
  const { title: pageTitle } = useServerPageTitle(serverId, 'players.title')
  // EN: Evaluate server-scoped permissions prioritizing server overrides.
  // JA: サーバー個別設定を優先したサーバー単位の権限評価。
  const { hasServerPermission } = useAuth()
  const canKick      = hasServerPermission(PERM.PLAYER_KICK, serverId)
  const canBan       = hasServerPermission(PERM.PLAYER_BAN, serverId)
  const canOp        = hasServerPermission(PERM.PLAYER_OP, serverId)
  const canWhitelist = hasServerPermission(PERM.PLAYER_WHITELIST, serverId)
  const [online,      setOnline]      = useState<string[]>([])
  const [whitelist,   setWhitelist]   = useState<any[]>([])
  const [banned,      setBanned]      = useState<any[]>([])
  const [ops,         setOps]         = useState<OpEntry[]>([])
  const [historyList, setHistoryList] = useState<OfflinePlayerSummary[]>([])
  const [selectedPlayer, setSelectedPlayer] = useState<string | null>(null)
  const [tab,         setTab]         = useState<'online' | 'offline' | 'whitelist' | 'ops' | 'banned'>('online')

  const refreshLists = useCallback(() => {
    playerApi.online(serverId).then(r => setOnline(r.data.players)).catch(() => {})
    playerApi.whitelist(serverId).then(r => setWhitelist(r.data.whitelist)).catch(() => {})
    playerApi.banned(serverId).then(r => setBanned(r.data.banned)).catch(() => {})
    playerApi.ops(serverId).then(r => setOps(Array.isArray(r.data.ops) ? r.data.ops : [])).catch(() => {})
    playerApi.history(serverId).then(r => setHistoryList(Array.isArray(r.data) ? r.data : [])).catch(() => {})
  }, [serverId])

  useEffect(() => {
    refreshLists()
  }, [refreshLists])

  // EN: Execute player operation and display toast differentiating live vs offline application.
  // JA: プレイヤー操作を実行し、オンライン反映・オフライン反映・スキップに応じた適切なトーストを表示。
  const act = async (fn: () => Promise<any>, msg: string) => {
    try {
      const res = await fn()
      const applied: string | undefined = res?.data?.applied
      if (applied === 'offline') toastInfo(t('players.applied_offline'))
      else if (applied === 'offline_partial') toastWarning(t('players.applied_offline_partial'))
      else if (applied === 'skipped') toastInfo(t('players.applied_skipped'))
      else toast.success(msg)
      refreshLists()
    }
    catch { toast.error(t('players.error')) }
  }

  // EN: Filter out currently active players using both backend flags and the live online list to avoid duplicate entries across Online and Offline tabs.
  // JA: オンラインタブとオフラインタブでプレイヤーが重複しないよう、履歴側フラグとライブオンライン一覧の双方で現在未接続のプレイヤーのみを抽出する。
  const onlineNameSet = new Set(online.map((name) => name.toLowerCase()))
  const opNameSet = new Set(ops.map((entry) => (entry.name || '').toLowerCase()).filter(Boolean))
  const offlineList = historyList.filter(
    (p) => !p.is_online && !(p.name && onlineNameSet.has(p.name.toLowerCase())),
  )

  const TABS = [
    { key: 'online',    label: t('players.online'),      icon: Users,     count: online.length },
    { key: 'offline',   label: t('players.offline_tab'), icon: UserX,     count: offlineList.length },
    { key: 'whitelist', label: t('players.whitelist'),   icon: Star,      count: whitelist.length },
    { key: 'ops',       label: t('players.ops'),         icon: Crown,     count: ops.length },
    { key: 'banned',    label: t('players.ban_list'),    icon: ShieldBan, count: banned.length },
  ] as const

  return (
    <AppLayout requiredPermission="server.player.read" title={pageTitle}>
      <div className="space-y-4">
        <BackButton serverId={serverId} />

        <div className="flex gap-2 flex-wrap">
          {TABS.map(tabItem => (
            <button key={tabItem.key} onClick={() => setTab(tabItem.key)}
              className={`flex items-center gap-2 px-4 py-2 rounded-xl font-bold text-sm transition-colors whitespace-nowrap ${
                tab === tabItem.key
                  ? 'bg-pastel-blue text-gray-700 dark:text-dream-bg shadow-btn'
                  : 'bg-white dark:bg-dream-surface text-gray-500 dark:text-gray-300 hover:bg-pastel-blue/20 dark:hover:bg-pastel-blue/20'
              }`}>
              <tabItem.icon size={14} className="shrink-0" />
              <span>{tabItem.label}</span>
              {typeof tabItem.count === 'number' && (
                <span className={`text-[11px] px-1.5 py-0.5 rounded-full font-mono ${
                  tab === tabItem.key
                    ? 'bg-black/10 dark:bg-black/15 text-gray-800 dark:text-dream-bg font-bold'
                    : 'bg-black/5 dark:bg-white/10 text-gray-500 dark:text-gray-300'
                }`}>
                  {tabItem.count}
                </span>
              )}
            </button>
          ))}
        </div>

        <div className="card-puffy p-4">
          {tab === 'online' && (
            <div>
              <p className="text-sm font-semibold text-gray-500 dark:text-gray-400 mb-3">
                {t('players.online_count', { count: online.length })}
              </p>
              {online.length === 0 ? (
                <div className="text-center py-10 text-gray-400 dark:text-gray-500 space-y-3">
                  <Users size={40} className="mx-auto opacity-30" />
                  <p>{t('players.no_online')}</p>
                  {offlineList.length > 0 && (
                    <button
                      type="button"
                      onClick={() => setTab('offline')}
                      className="btn-puffy px-4! py-2! rounded-xl! text-xs font-bold text-gray-700! dark:text-white! inline-flex items-center gap-2 whitespace-nowrap"
                    >
                      <UserX size={14} className="shrink-0" />
                      <span>{t('players.offline_tab')} ({offlineList.length})</span>
                    </button>
                  )}
                </div>
              ) : (
                <div className="space-y-2">
                  {online.map(p => {
                    const matchedHist = historyList.find((h) => h.name === p)
                    const inspectId = matchedHist?.uuid || p
                    const isOp = opNameSet.has(p.toLowerCase())
                    return (
                      <div
                        key={p}
                        className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2.5 px-4 py-3 bg-pastel-blue/10 dark:bg-dream-surface rounded-xl border border-pastel-blue/25 dark:border-dream-border/50 shadow-sm"
                      >
                        <div className="flex items-center gap-3 min-w-0">
                          <div className="w-8 h-8 bg-gradient-to-br from-green-300 to-green-500 rounded-xl flex items-center justify-center text-white font-bold text-sm shrink-0">
                            {p[0]?.toUpperCase() || 'P'}
                          </div>
                          <span className="font-bold text-gray-700 dark:text-white break-words min-w-0">{p}</span>
                        </div>
                        {/* EN: Stack and wrap action buttons cleanly on mobile so the inspect button never stretches vertically. / JA: モバイル幅では操作ボタン群を折り返し整列させ、詳細確認ボタンの縦伸びを防止する。 */}
                        <div className="flex flex-wrap items-center justify-end gap-2 shrink-0">
                          <button
                            type="button"
                            onClick={() => setSelectedPlayer(inspectId)}
                            className="text-xs px-2.5 py-1.5 rounded-xl bg-pastel-blue/20 dark:bg-dream-bg/50 text-gray-700 dark:text-white font-bold hover:bg-pastel-blue/30 dark:hover:bg-dream-bg/80 border border-pastel-blue/30 dark:border-dream-border/60 shadow-sm inline-flex items-center gap-1 whitespace-nowrap shrink-0 transition"
                          >
                            <Eye size={12} className="shrink-0" />
                            <span>{t('player_detail.inspect_btn')}</span>
                          </button>
                          {canKick && (
                            <button
                              type="button"
                              onClick={() => act(() => playerApi.kick(serverId, p), t('players.kicked', { name: p }))}
                              className="text-xs px-3 py-1.5 rounded-xl bg-yellow-100 dark:bg-yellow-900/40 text-yellow-700 dark:text-yellow-300 font-bold hover:bg-yellow-200 dark:hover:bg-yellow-900/60 shadow-sm whitespace-nowrap shrink-0 transition"
                            >
                              {t('players.kick')}
                            </button>
                          )}
                          {canBan && (
                            <button
                              type="button"
                              onClick={() => act(() => playerApi.ban(serverId, p), t('players.banned_player', { name: p }))}
                              className="text-xs px-3 py-1.5 rounded-xl bg-red-100 dark:bg-red-900/40 text-red-700 dark:text-red-300 font-bold hover:bg-red-200 dark:hover:bg-red-900/60 shadow-sm whitespace-nowrap shrink-0 transition"
                            >
                              {t('players.ban_btn')}
                            </button>
                          )}
                          {canOp && (
                            <button
                              type="button"
                              onClick={() =>
                                isOp
                                  ? act(() => playerApi.deop(serverId, p), t('players.deopped', { name: p }))
                                  : act(() => playerApi.op(serverId, p), t('players.opped', { name: p }))
                              }
                              className={`text-xs px-3 py-1.5 rounded-xl font-bold shadow-sm whitespace-nowrap shrink-0 transition ${
                                isOp
                                  ? 'bg-red-100 dark:bg-red-900/40 text-red-700 dark:text-red-300 hover:bg-red-200 dark:hover:bg-red-900/60'
                                  : 'bg-blue-100 dark:bg-blue-900/40 text-blue-700 dark:text-blue-300 hover:bg-blue-200 dark:hover:bg-blue-900/60'
                              }`}
                            >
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
              players={offlineList}
              onInspect={(identifier) => setSelectedPlayer(identifier)}
            />
          )}

          {tab === 'ops' && (
            <PlayerOpsTab
              ops={ops}
              canOp={canOp}
              onGrantOp={(name) => act(() => playerApi.op(serverId, name), t('players.opped', { name }))}
              onRevokeOp={(name) => act(() => playerApi.deop(serverId, name), t('players.deopped', { name }))}
            />
          )}

          {tab === 'whitelist' && (
            <PlayerWhitelistTab
              whitelist={whitelist}
              canWhitelist={canWhitelist}
              onAdd={(name) => act(() => playerApi.whitelistAdd(serverId, name), t('players.added'))}
              onRemove={(name) => act(() => playerApi.whitelistRemove(serverId, name), t('players.removed_player'))}
            />
          )}

          {tab === 'banned' && (
            <PlayerBannedTab
              banned={banned}
              canBan={canBan}
              onUnban={(name) => act(() => playerApi.unban(serverId, name), t('players.unbanned'))}
            />
          )}
        </div>
      </div>

      {selectedPlayer && (
        <PlayerInventoryModal
          isOpen={Boolean(selectedPlayer)}
          onClose={() => setSelectedPlayer(null)}
          serverId={serverId}
          playerIdentifier={selectedPlayer}
        />
      )}
    </AppLayout>
  )
}
