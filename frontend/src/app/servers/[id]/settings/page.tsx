'use client'
/**
 * サーバー単体の設定画面。
 *
 * [今回修正]
 *  ・「タグ管理」セクションを追加し、サーバーごとに手動タグの新規追加 /
 *    編集 / 削除ができるようにする。
 *  ・既存の「サーバー作成時に自動でタグを作る機能」(server_type / status を
 *    自動タグとして扱う層) は壊さず、ServerTagManager 側で読み取り専用の
 *    「自動タグ」グループとして表示する。
 *  ・追加したユーザー定義タグはスケジューラの対象/除外サーバータグ候補に
 *    そのまま反映される (バックエンド共通)。
 */
import { useState, useEffect, useCallback, useMemo } from 'react'
import { useParams } from 'next/navigation'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import BackButton from '@/components/BackButton'
import ServerTagManager from '@/components/server/ServerTagManager'
import DiscordCredentialsPanel from '@/components/discord/DiscordCredentialsPanel'
import { serverApi } from '@/lib/api'
import { MinecraftServer } from '@/types'
import { Save, Bell, Globe, Zap, Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'

export default function ServerSettingsPage() {
  const { t } = useI18n()
  const params   = useParams()
  const serverId = params.id as string
  const [server,        setServer]        = useState<MinecraftServer | null>(null)
  const [loading,       setLoading]       = useState(true)
  const [saving,        setSaving]        = useState(false)
  const [showDelete,    setShowDelete]    = useState(false)
  const [deleteFiles,   setDeleteFiles]   = useState(false)
  const [deleteConfirm, setDeleteConfirm] = useState('')
  const [form, setForm] = useState({
    display_name: '', motd: '',
    max_memory: '2G', min_memory: '1G', jvm_args: '',
    auto_restart: false,
    discord_bot_token: '', discord_channel_id: '', dynmap_url: '',
  })
  const [webhookUrl, setWebhookUrl] = useState('')

  const load = useCallback(async () => {
    try {
      const res = await serverApi.get(serverId)
      const s   = res.data as MinecraftServer
      setServer(s)
      setForm({
        display_name: s.display_name, motd: s.motd,
        max_memory: s.max_memory, min_memory: s.min_memory,
        jvm_args: s.jvm_args, auto_restart: s.auto_restart,
        discord_bot_token: '', discord_channel_id: s.discord_channel_id,
        dynmap_url: s.dynmap_url,
      })
    } catch { toast.error(t('server_settings.fetch_error')) }
    finally   { setLoading(false) }
  }, [serverId, t])

  useEffect(() => { load() }, [load])

  const save = async () => {
    setSaving(true)
    try {
      const payload: any = { ...form }
      if (!payload.discord_bot_token) delete payload.discord_bot_token
      await serverApi.update(serverId, payload)
      toast.success(t('server_settings.save_success'))
    } catch { toast.error(t('server_settings.save_error')) }
    finally   { setSaving(false) }
  }

  const handleDelete = async () => {
    if (deleteConfirm !== server?.name) {
      toast.error(t('server_settings.danger_confirm_error', { name: server?.name || '' }))
      return
    }
    try {
      await serverApi.delete(serverId, deleteFiles)
      toast.success(t('server_settings.danger_delete_success'))
      window.location.href = '/servers'
    } catch { toast.error(t('server_settings.danger_delete_error')) }
  }

  const testWebhook = async () => {
    if (!webhookUrl) return
    try {
      const res = await fetch(`/api/discord/${serverId}/webhook-test`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json',
                   Authorization: `Bearer ${document.cookie.match(/token=([^;]+)/)?.[1] || ''}` },
        body: JSON.stringify({ webhook_url: webhookUrl }),
      })
      res.ok ? toast.success(t('server_settings.webhook_test_success')) : toast.error(t('server_settings.webhook_test_error'))
    } catch { toast.error(t('server_settings.webhook_test_error')) }
  }

  const INPUT_CLS = 'w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white'

  // [今回追加] 自動タグ表示用の値 (server_type / status)。
  //   ServerTagManager に表示専用で渡す。空文字は除外。
  const autoTags = useMemo<string[]>(() => {
    if (!server) return []
    const out: string[] = []
    if (server.server_type) out.push(String(server.server_type))
    if (server.status) out.push(String(server.status))
    return Array.from(new Set(out))
  }, [server])

  if (loading) return <AppLayout title={t('server_settings.title')}><LoadingSpinner className="py-20" /></AppLayout>
  if (!server) return <AppLayout title={t('server_settings.title')}><div className="text-center py-20 text-red-400">{t('server_settings.not_found')}</div></AppLayout>

  return (
    <AppLayout title={`${server.display_name || server.name} - ${t('server_settings.title')}`}>
      <div className="max-w-2xl space-y-6">
        <BackButton serverId={serverId} />

        {/* 基本設定 */}
        <div className="card-puffy p-6">
          <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4 flex items-center gap-2">
            <Zap size={20} className="text-pastel-blue" /> {t('server_settings.basic_title')}
          </h2>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('server_settings.display_name')}</label>
              <input value={form.display_name} onChange={e => setForm(f => ({ ...f, display_name: e.target.value }))} className={INPUT_CLS} />
            </div>
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('server_settings.motd')}</label>
              <input value={form.motd} onChange={e => setForm(f => ({ ...f, motd: e.target.value }))} className={INPUT_CLS} />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('server_settings.max_memory')}</label>
                <input value={form.max_memory} onChange={e => setForm(f => ({ ...f, max_memory: e.target.value }))} placeholder="4G" className={INPUT_CLS + ' font-mono'} />
              </div>
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('server_settings.min_memory')}</label>
                <input value={form.min_memory} onChange={e => setForm(f => ({ ...f, min_memory: e.target.value }))} placeholder="1G" className={INPUT_CLS + ' font-mono'} />
              </div>
            </div>
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('server_settings.jvm_args')}</label>
              <input value={form.jvm_args} onChange={e => setForm(f => ({ ...f, jvm_args: e.target.value }))}
                placeholder={t('server_settings.jvm_placeholder')} className={INPUT_CLS + ' font-mono text-sm'} />
            </div>
            <div className="flex items-center gap-3">
              <input type="checkbox" id="auto-restart" checked={form.auto_restart}
                onChange={e => setForm(f => ({ ...f, auto_restart: e.target.checked }))} className="w-4 h-4 accent-blue-400" />
              <label htmlFor="auto-restart" className="text-sm font-bold text-gray-700 dark:text-white">{t('server_settings.auto_restart')}</label>
            </div>
          </div>
        </div>

        {/* [今回追加] タグ管理 */}
        <ServerTagManager serverId={serverId} autoTags={autoTags} />

        {/* Discord */}
        <div className="card-puffy p-6">
          <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4 flex items-center gap-2">
            <Bell size={20} className="text-pastel-pink" /> {t('server_settings.discord_title')}
          </h2>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('server_settings.discord_bot_token')}</label>
              <input type="password" value={form.discord_bot_token}
                onChange={e => setForm(f => ({ ...f, discord_bot_token: e.target.value }))}
                placeholder={t('server_settings.discord_bot_placeholder')}
                className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-pink/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-pink bg-white font-mono text-sm" />
            </div>
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('server_settings.discord_channel')}</label>
              <input value={form.discord_channel_id} onChange={e => setForm(f => ({ ...f, discord_channel_id: e.target.value }))}
                placeholder="123456789012345678"
                className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-pink/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-pink bg-white font-mono" />
            </div>
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('server_settings.discord_webhook')}</label>
              <div className="flex gap-2">
                <input value={webhookUrl} onChange={e => setWebhookUrl(e.target.value)}
                  placeholder="https://discord.com/api/webhooks/..."
                  className="flex-1 px-4 py-2.5 rounded-2xl border-2 border-pastel-pink/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-pink bg-white font-mono text-sm" />
                <button onClick={testWebhook} className="px-4 py-2 btn-puffy btn-puffy-pink text-gray-700 font-bold text-sm rounded-2xl">{t('server_settings.webhook_test')}</button>
              </div>
            </div>
          </div>
        </div>

        {/* [第3回追加] Discord 資格情報セット (サーバー単位) */}
        <div className="card-puffy p-6">
          <DiscordCredentialsPanel scope="server" serverId={serverId} />
        </div>

        {/* Dynmap */}
        <div className="card-puffy p-6">
          <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4 flex items-center gap-2">
            <Globe size={20} className="text-pastel-blue" /> {t('server_settings.dynmap_title')}
          </h2>
          <div>
            <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('server_settings.dynmap_url')}</label>
            <input value={form.dynmap_url} onChange={e => setForm(f => ({ ...f, dynmap_url: e.target.value }))}
              placeholder="http://your-server:8123" className={INPUT_CLS} />
            {form.dynmap_url && (
              <a href={form.dynmap_url} target="_blank" rel="noopener noreferrer"
                className="text-xs text-blue-400 hover:underline mt-1 inline-block">{t('server_settings.dynmap_open')}</a>
            )}
          </div>
        </div>

        {/* 保存 */}
        <button onClick={save} disabled={saving}
          className="btn-puffy w-full py-4 text-gray-700 font-black text-lg flex items-center justify-center gap-2 disabled:opacity-50">
          <Save size={20} />
          {saving ? t('server_settings.saving') : t('server_settings.save_btn')}
        </button>

        {/* 危険ゾーン */}
        <div className="card-puffy p-6 border-2 border-red-200 dark:border-red-900">
          <h2 className="font-black text-red-500 text-xl mb-4 flex items-center gap-2">
            <Trash2 size={20} /> {t('server_settings.danger_title')}
          </h2>
          {!showDelete ? (
            <button onClick={() => setShowDelete(true)} className="btn-puffy btn-puffy-danger px-6 py-3 text-white font-bold rounded-2xl">
              {t('server_settings.danger_delete_btn')}
            </button>
          ) : (
            <div className="space-y-4">
              <p className="text-sm text-red-500 font-semibold">{t('server_settings.danger_warning')}</p>
              <div className="flex items-center gap-3">
                <input type="checkbox" id="delete-files" checked={deleteFiles}
                  onChange={e => setDeleteFiles(e.target.checked)} className="w-4 h-4 accent-red-400" />
                <label htmlFor="delete-files" className="text-sm font-bold text-red-500">{t('server_settings.danger_delete_files')}</label>
              </div>
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                  {t('server_settings.danger_confirm_label', { name: server.name })}
                </label>
                <input value={deleteConfirm} onChange={e => setDeleteConfirm(e.target.value)} placeholder={server.name}
                  className="w-full px-4 py-2.5 rounded-2xl border-2 border-red-300 dark:border-red-800 dark:bg-dream-surface dark:text-white focus:outline-none focus:border-red-500 bg-white" />
              </div>
              <div className="flex gap-3">
                <button onClick={handleDelete} disabled={deleteConfirm !== server.name}
                  className="btn-puffy btn-puffy-danger px-6 py-3 text-white font-bold rounded-2xl disabled:opacity-50">{t('server_settings.danger_execute')}</button>
                <button onClick={() => { setShowDelete(false); setDeleteConfirm('') }}
                  className="px-6 py-3 rounded-2xl border-2 border-gray-300 text-gray-600 font-bold hover:bg-gray-50">{t('server_settings.danger_cancel')}</button>
              </div>
            </div>
          )}
        </div>
      </div>
    </AppLayout>
  )
}
