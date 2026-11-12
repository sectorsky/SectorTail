'use client'

/**
 * EN: Server player management page (/servers/[id]/players) for managing online players, whitelists, bans, and history inspection.
 * JA: オンラインプレイヤー一覧、ホワイトリスト、BANリスト、および履歴インベントリ閲覧を管理するサーバープレイヤー管理画面 (/servers/[id]/players)。
 */

import { useEffect, useState } from 'react'
import { useParams } from 'next/navigation'
import AppLayout from '@/components/layout/AppLayout'
import BackButton from '@/components/BackButton'
import PlayerInventoryModal from '@/components/player/PlayerInventoryModal'
import { playerApi } from '@/lib/api'
import { Users, ShieldBan, Star, History, Eye } from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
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
  const [historyList, setHistoryList] = useState<any[]>([])
  const [selectedPlayer, setSelectedPlayer] = useState<string | null>(null)
  const [tab,         setTab]         = useState<'online' | 'whitelist' | 'banned' | 'history'>('online')
  const [playerInput, setPlayerInput] = useState('')

  useEffect(() => {
    playerApi.online(serverId).then(r => setOnline(r.data.players)).catch(() => {})
    playerApi.whitelist(serverId).then(r => setWhitelist(r.data.whitelist)).catch(() => {})
    playerApi.banned(serverId).then(r => setBanned(r.data.banned)).catch(() => {})
    playerApi.history(serverId).then(r => setHistoryList(Array.isArray(r.data) ? r.data : [])).catch(() => {})
  }, [serverId])

  // EN: Execute player operation and display toast differentiating live vs offline application.
  // JA: プレイヤー操作を実行し、オンライン反映・オフライン反映・スキップに応じた適切なトーストを表示。
  const act = async (fn: () => Promise<any>, msg: string) => {
    try {
      const res = await fn()
      const applied: string | undefined = res?.data?.applied
      if (applied === 'offline') toast(t('players.applied_offline'), { icon: 'ℹ️' })
      else if (applied === 'offline_partial') toast(t('players.applied_offline_partial'), { icon: '⚠️' })
      else if (applied === 'skipped') toast(t('players.applied_skipped'), { icon: 'ℹ️' })
      else toast.success(msg)
    }
    catch { toast.error(t('players.error')) }
  }

  const TABS = [
    { key: 'online',    label: t('players.online'),            icon: Users,     count: online.length },
    { key: 'history',   label: t('player_detail.history_tab'), icon: History,   count: historyList.length },
    { key: 'whitelist', label: t('players.whitelist'),         icon: Star,      count: whitelist.length },
    { key: 'banned',    label: t('players.ban_list'),          icon: ShieldBan, count: banned.length },
  ] as const

  return (
    <AppLayout requiredPermission="server.player.read" title={pageTitle}>
      <div className="space-y-4">
        <BackButton serverId={serverId} />

        <div className="flex gap-2 flex-wrap">
          {TABS.map(tabItem => (
            <button key={tabItem.key} onClick={() => setTab(tabItem.key)}
              className={`flex items-center gap-2 px-4 py-2 rounded-xl font-bold text-sm transition-colors ${tab === tabItem.key ? 'bg-pastel-blue text-gray-700 shadow-btn' : 'bg-white dark:bg-dream-surface text-gray-500 hover:bg-pastel-blue/20'}`}>
              <tabItem.icon size={14} />
              <span>{tabItem.label}</span>
              {typeof tabItem.count === 'number' && (
                <span className={`text-[11px] px-1.5 py-0.5 rounded-full font-mono ${
                  tab === tabItem.key
                    ? 'bg-black/10 dark:bg-white/20 text-gray-800 dark:text-white font-bold'
                    : 'bg-black/5 dark:bg-white/10 text-gray-500 dark:text-gray-400'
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
              <p className="text-sm font-semibold text-gray-500 mb-3">
                {t('players.online_count', { count: online.length })}
              </p>
              {online.length === 0 ? (
                <div className="text-center py-10 text-gray-400 space-y-3">
                  <Users size={40} className="mx-auto opacity-30" />
                  <p>{t('players.no_online')}</p>
                  {historyList.length > 0 && (
                    <button
                      type="button"
                      onClick={() => setTab('history')}
                      className="btn-puffy px-4 py-2 text-xs font-bold text-gray-700 dark:text-white inline-flex items-center gap-2"
                    >
                      <History size={14} />
                      <span>{t('player_detail.history_tab')} ({historyList.length})</span>
                    </button>
                  )}
                </div>
              ) : (
                <div className="space-y-2">
                  {online.map(p => {
                    const matchedHist = historyList.find((h: any) => h.name === p)
                    const inspectId = matchedHist?.uuid || p
                    return (
                      <div key={p} className="flex items-center justify-between px-4 py-3 bg-pastel-blue/10 dark:bg-dream-surface rounded-xl">
                        <div className="flex items-center gap-3">
                          <div className="w-8 h-8 bg-gradient-to-br from-green-300 to-green-500 rounded-lg flex items-center justify-center text-white font-bold text-sm">
                            {p[0].toUpperCase()}
                          </div>
                          <span className="font-bold text-gray-700 dark:text-white">{p}</span>
                        </div>
                        {/* EN: Player kick, ban, op, and inventory inspect buttons rendered. / JA: キック・BAN・OP付与・所持品確認ボタンを表示。 */}
                        <div className="flex gap-2">
                          <button
                            type="button"
                            onClick={() => setSelectedPlayer(inspectId)}
                            className="text-xs px-2.5 py-1 rounded-lg bg-pastel-blue/20 text-gray-700 dark:text-white font-bold hover:bg-pastel-blue/30 flex items-center gap-1"
                          >
                            <Eye size={12} />
                            <span>{t('player_detail.inspect_btn')}</span>
                          </button>
                          {canKick && (
                            <button onClick={() => act(() => playerApi.kick(serverId, p), t('players.kicked', { name: p }))} className="text-xs px-3 py-1 rounded-lg bg-yellow-100 text-yellow-700 font-bold hover:bg-yellow-200">{t('players.kick')}</button>
                          )}
                          {canBan && (
                            <button onClick={() => act(() => playerApi.ban(serverId, p), t('players.banned_player', { name: p }))} className="text-xs px-3 py-1 rounded-lg bg-red-100 text-red-700 font-bold hover:bg-red-200">{t('players.ban_btn')}</button>
                          )}
                          {canOp && (
                            <button onClick={() => act(() => playerApi.op(serverId, p), t('players.opped', { name: p }))} className="text-xs px-3 py-1 rounded-lg bg-blue-100 text-blue-700 font-bold hover:bg-blue-200">{t('players.op')}</button>
                          )}
                        </div>
                      </div>
                    )
                  })}
                </div>
              )}
            </div>
          )}

          {tab === 'whitelist' && (
            <div>
              {/* EN: Whitelist controls rendered when user has whitelist permission. / JA: ホワイトリスト権限保持時のみ追加フォームを表示。 */}
              {canWhitelist && (
              <div className="flex gap-2 mb-4">
                <input value={playerInput} onChange={e => setPlayerInput(e.target.value)}
                  placeholder={t('players.player_placeholder')}
                  className="flex-1 px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none" />
                <button onClick={() => act(() => playerApi.whitelistAdd(serverId, playerInput), t('players.added'))}
                  className="btn-puffy px-4 py-2 text-gray-700 font-bold text-sm">{t('players.add')}</button>
              </div>
              )}
              {whitelist.length === 0 ? (
                <p className="text-center text-gray-400 py-6">{t('players.whitelist_empty')}</p>
              ) : (
                <div className="space-y-2">
                  {whitelist.map((p: any) => (
                    <div key={p.uuid || p.name} className="flex items-center justify-between px-4 py-3 bg-pastel-blue/10 dark:bg-dream-surface rounded-xl">
                      <span className="font-bold text-gray-700 dark:text-white">{p.name}</span>
                      {canWhitelist && (
                        <button onClick={() => act(() => playerApi.whitelistRemove(serverId, p.name), t('players.removed_player'))}
                          className="text-xs px-3 py-1 rounded-lg bg-red-100 text-red-700 font-bold">{t('players.remove')}</button>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {tab === 'banned' && (
            <div>
              {banned.length === 0 ? (
                <p className="text-center text-gray-400 py-6">{t('players.ban_empty')}</p>
              ) : (
                <div className="space-y-2">
                  {banned.map((p: any) => (
                    <div key={p.uuid || p.name} className="flex items-center justify-between px-4 py-3 bg-red-50 dark:bg-red-900/20 rounded-xl">
                      <div>
                        <span className="font-bold text-gray-700 dark:text-white">{p.name}</span>
                        {p.reason && <p className="text-xs text-gray-400">{t('players.ban_reason', { reason: p.reason })}</p>}
                      </div>
                      {/* EN: Unban button rendered when user has ban permission. / JA: BAN権限保持時のみBAN解除ボタンを表示。 */}
                      {canBan && (
                        <button onClick={() => act(() => playerApi.unban(serverId, p.name), t('players.unbanned'))}
                          className="text-xs px-3 py-1 rounded-lg bg-green-100 text-green-700 font-bold">{t('players.unban')}</button>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
          {tab === 'history' && (
            <div>
              {historyList.length === 0 ? (
                <div className="text-center py-10 text-gray-400">
                  <History size={40} className="mx-auto mb-2 opacity-30" />
                  <p>{t('players.no_players')}</p>
                </div>
              ) : (
                <div className="space-y-2">
                  {historyList.map((p: any) => (
                    <div
                      key={p.uuid || p.name}
                      className="flex items-center justify-between px-4 py-3 bg-pastel-blue/10 dark:bg-dream-surface rounded-xl"
                    >
                      <div className="flex items-center gap-3">
                        <div className="w-8 h-8 bg-pastel-blue/30 rounded-lg flex items-center justify-center text-pastel-blue font-bold text-sm">
                          {(p.name || 'P')[0]?.toUpperCase()}
                        </div>
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="font-bold text-gray-700 dark:text-white">{p.name}</span>
                            <span
                              className={`text-[9px] font-bold px-1.5 py-0.5 rounded-full ${
                                p.is_online
                                  ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border border-emerald-500/30'
                                  : 'bg-gray-200 dark:bg-gray-700 text-gray-500 dark:text-gray-400'
                              }`}
                            >
                              {p.is_online ? t('player_detail.online') : t('player_detail.offline')}
                            </span>
                          </div>
                          <p className="text-[10px] font-mono text-gray-400 dark:text-gray-500 truncate max-w-xs">
                            {p.uuid || 'Offline / Unknown UUID'}
                          </p>
                        </div>
                      </div>

                      <div className="flex items-center gap-3">
                        {p.last_seen && (
                          <span className="text-[11px] text-gray-400 hidden sm:inline">
                            {new Date(p.last_seen).toLocaleDateString()}
                          </span>
                        )}
                        <button
                          type="button"
                          onClick={() => setSelectedPlayer(p.uuid || p.name)}
                          className="btn-puffy px-3 py-1.5 text-xs font-bold text-gray-700 dark:text-white flex items-center gap-1"
                        >
                          <Eye size={12} />
                          <span>{t('player_detail.inspect_btn')}</span>
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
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
