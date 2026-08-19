'use client'
import { useEffect, useState } from 'react'
import { useParams } from 'next/navigation'
import AppLayout from '@/components/layout/AppLayout'
import BackButton from '@/components/BackButton'
import { playerApi } from '@/lib/api'
import { Users, ShieldBan, Star } from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { useServerPageTitle } from '@/hooks/useServerPageTitle'

export default function PlayersPage() {
  const { t } = useI18n()
  const params   = useParams()
  const serverId = params.id as string
  // [改修①] ページタイトルを「サーバー名 - ページ名」形式で表示する
  // (i18n キー common.server_page_title を使用)。
  const { title: pageTitle } = useServerPageTitle(serverId, 'players.title')
  const [online,      setOnline]      = useState<string[]>([])
  const [whitelist,   setWhitelist]   = useState<any[]>([])
  const [banned,      setBanned]      = useState<any[]>([])
  const [tab,         setTab]         = useState<'online' | 'whitelist' | 'banned'>('online')
  const [playerInput, setPlayerInput] = useState('')

  useEffect(() => {
    playerApi.online(serverId).then(r => setOnline(r.data.players)).catch(() => {})
    playerApi.whitelist(serverId).then(r => setWhitelist(r.data.whitelist)).catch(() => {})
    playerApi.banned(serverId).then(r => setBanned(r.data.banned)).catch(() => {})
  }, [serverId])

  const act = async (fn: () => Promise<any>, msg: string) => {
    try { await fn(); toast.success(msg) }
    catch { toast.error(t('players.error')) }
  }

  const TABS = [
    { key: 'online',    label: t('players.online'),    icon: Users },
    { key: 'whitelist', label: t('players.whitelist'), icon: Star },
    { key: 'banned',    label: t('players.ban_list'),  icon: ShieldBan },
  ] as const

  return (
    <AppLayout title={pageTitle}>
      <div className="space-y-4">
        <BackButton serverId={serverId} />

        <div className="flex gap-2 flex-wrap">
          {TABS.map(tabItem => (
            <button key={tabItem.key} onClick={() => setTab(tabItem.key)}
              className={`flex items-center gap-2 px-4 py-2 rounded-xl font-bold text-sm transition-colors ${tab === tabItem.key ? 'bg-pastel-blue text-gray-700 shadow-btn' : 'bg-white dark:bg-dream-surface text-gray-500 hover:bg-pastel-blue/20'}`}>
              <tabItem.icon size={14} /> {tabItem.label}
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
                <div className="text-center py-10 text-gray-400">
                  <Users size={40} className="mx-auto mb-2 opacity-30" />
                  <p>{t('players.no_online')}</p>
                </div>
              ) : (
                <div className="space-y-2">
                  {online.map(p => (
                    <div key={p} className="flex items-center justify-between px-4 py-3 bg-pastel-blue/10 dark:bg-dream-surface rounded-xl">
                      <div className="flex items-center gap-3">
                        <div className="w-8 h-8 bg-gradient-to-br from-green-300 to-green-500 rounded-lg flex items-center justify-center text-white font-bold text-sm">
                          {p[0].toUpperCase()}
                        </div>
                        <span className="font-bold text-gray-700 dark:text-white">{p}</span>
                      </div>
                      <div className="flex gap-2">
                        <button onClick={() => act(() => playerApi.kick(serverId, p), t('players.kicked', { name: p }))} className="text-xs px-3 py-1 rounded-lg bg-yellow-100 text-yellow-700 font-bold hover:bg-yellow-200">{t('players.kick')}</button>
                        <button onClick={() => act(() => playerApi.ban(serverId, p), t('players.banned_player', { name: p }))} className="text-xs px-3 py-1 rounded-lg bg-red-100 text-red-700 font-bold hover:bg-red-200">{t('players.ban_btn')}</button>
                        <button onClick={() => act(() => playerApi.op(serverId, p), t('players.opped', { name: p }))} className="text-xs px-3 py-1 rounded-lg bg-blue-100 text-blue-700 font-bold hover:bg-blue-200">{t('players.op')}</button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {tab === 'whitelist' && (
            <div>
              <div className="flex gap-2 mb-4">
                <input value={playerInput} onChange={e => setPlayerInput(e.target.value)}
                  placeholder={t('players.player_placeholder')}
                  className="flex-1 px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none" />
                <button onClick={() => act(() => playerApi.whitelistAdd(serverId, playerInput), t('players.added'))}
                  className="btn-puffy px-4 py-2 text-gray-700 font-bold text-sm">{t('players.add')}</button>
              </div>
              {whitelist.length === 0 ? (
                <p className="text-center text-gray-400 py-6">{t('players.whitelist_empty')}</p>
              ) : (
                <div className="space-y-2">
                  {whitelist.map((p: any) => (
                    <div key={p.uuid || p.name} className="flex items-center justify-between px-4 py-3 bg-pastel-blue/10 dark:bg-dream-surface rounded-xl">
                      <span className="font-bold text-gray-700 dark:text-white">{p.name}</span>
                      <button onClick={() => act(() => playerApi.whitelistRemove(serverId, p.name), t('players.removed_player'))}
                        className="text-xs px-3 py-1 rounded-lg bg-red-100 text-red-700 font-bold">{t('players.remove')}</button>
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
                      <button onClick={() => act(() => playerApi.unban(serverId, p.name), t('players.unbanned'))}
                        className="text-xs px-3 py-1 rounded-lg bg-green-100 text-green-700 font-bold">{t('players.unban')}</button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </AppLayout>
  )
}
