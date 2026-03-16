'use client'
import { useState, useEffect, useCallback } from 'react'
import { useParams } from 'next/navigation'
import AppLayout from '@/components/layout/AppLayout'
import { serverApi, discordApi } from '@/lib/api'
import { MinecraftServer } from '@/types'
import { Save, Bell, Globe, Zap, Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'

export default function ServerSettingsPage() {
  const params = useParams()
  const serverId = params.id as string
  const [server, setServer] = useState<MinecraftServer | null>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [showDelete, setShowDelete] = useState(false)
  const [deleteFiles, setDeleteFiles] = useState(false)
  const [deleteConfirm, setDeleteConfirm] = useState('')

  // フォーム状態
  const [form, setForm] = useState({
    display_name: '',
    motd: '',
    max_memory: '2G',
    min_memory: '1G',
    jvm_args: '',
    auto_restart: false,
    discord_bot_token: '',
    discord_channel_id: '',
    dynmap_url: '',
  })
  const [webhookUrl, setWebhookUrl] = useState('')

  const load = useCallback(async () => {
    try {
      const res = await serverApi.get(serverId)
      const s = res.data as MinecraftServer
      setServer(s)
      setForm({
        display_name: s.display_name,
        motd: s.motd,
        max_memory: s.max_memory,
        min_memory: s.min_memory,
        jvm_args: s.jvm_args,
        auto_restart: s.auto_restart,
        discord_bot_token: s.discord_channel_id ? '' : '', // token is not returned for security
        discord_channel_id: s.discord_channel_id,
        dynmap_url: s.dynmap_url,
      })
    } catch {
      toast.error('サーバー情報の取得に失敗しました')
    } finally {
      setLoading(false)
    }
  }, [serverId])

  useEffect(() => { load() }, [load])

  const save = async () => {
    setSaving(true)
    try {
      const payload: any = { ...form }
      if (!payload.discord_bot_token) delete payload.discord_bot_token
      await serverApi.update(serverId, payload)
      toast.success('設定を保存しました')
    } catch {
      toast.error('保存に失敗しました')
    } finally {
      setSaving(false)
    }
  }

  const handleDelete = async () => {
    if (deleteConfirm !== server?.name) {
      toast.error(`確認のためサーバー名「${server?.name}」を入力してください`)
      return
    }
    try {
      await serverApi.delete(serverId, deleteFiles)
      toast.success('サーバーを削除しました')
      window.location.href = '/servers'
    } catch {
      toast.error('削除に失敗しました')
    }
  }

  const testWebhook = async () => {
    if (!webhookUrl) return
    try {
      // 新しいwebhook-testエンドポイントを使用
      const res = await fetch(`/api/discord/${serverId}/webhook-test`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${document.cookie.match(/token=([^;]+)/)?.[1] || ''}`,
        },
        body: JSON.stringify({ webhook_url: webhookUrl }),
      })
      if (res.ok) toast.success('テスト送信しました')
      else toast.error('Webhookテストに失敗しました')
    } catch {
      toast.error('Webhookテストに失敗しました')
    }
  }

  if (loading) return <AppLayout title="サーバー設定"><div className="text-center py-20 text-gray-400">読み込み中...</div></AppLayout>
  if (!server) return <AppLayout title="サーバー設定"><div className="text-center py-20 text-red-400">サーバーが見つかりません</div></AppLayout>

  return (
    <AppLayout title={`${server.display_name || server.name} - 設定`}>
      <div className="max-w-2xl space-y-6">

        {/* 基本設定 */}
        <div className="card-puffy p-6">
          <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4 flex items-center gap-2">
            <Zap size={20} className="text-pastel-blue" /> 基本設定
          </h2>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">表示名</label>
              <input
                value={form.display_name}
                onChange={e => setForm(f => ({ ...f, display_name: e.target.value }))}
                className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white"
              />
            </div>
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">MOTD（サーバーの説明）</label>
              <input
                value={form.motd}
                onChange={e => setForm(f => ({ ...f, motd: e.target.value }))}
                className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">最大メモリ</label>
                <input
                  value={form.max_memory}
                  onChange={e => setForm(f => ({ ...f, max_memory: e.target.value }))}
                  placeholder="例: 4G"
                  className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white font-mono"
                />
              </div>
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">最小メモリ</label>
                <input
                  value={form.min_memory}
                  onChange={e => setForm(f => ({ ...f, min_memory: e.target.value }))}
                  placeholder="例: 1G"
                  className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white font-mono"
                />
              </div>
            </div>
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">JVM引数（オプション）</label>
              <input
                value={form.jvm_args}
                onChange={e => setForm(f => ({ ...f, jvm_args: e.target.value }))}
                placeholder="例: -XX:+UseG1GC -XX:+ParallelRefProcEnabled"
                className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white font-mono text-sm"
              />
            </div>
            <div className="flex items-center gap-3">
              <input
                type="checkbox"
                id="auto-restart"
                checked={form.auto_restart}
                onChange={e => setForm(f => ({ ...f, auto_restart: e.target.checked }))}
                className="w-4 h-4 accent-blue-400"
              />
              <label htmlFor="auto-restart" className="text-sm font-bold text-gray-700 dark:text-white">
                クラッシュ時に自動再起動
              </label>
            </div>
          </div>
        </div>

        {/* Discord連携 */}
        <div className="card-puffy p-6">
          <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4 flex items-center gap-2">
            <Bell size={20} className="text-pastel-pink" /> Discord連携
          </h2>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">Discord Bot Token</label>
              <input
                type="password"
                value={form.discord_bot_token}
                onChange={e => setForm(f => ({ ...f, discord_bot_token: e.target.value }))}
                placeholder="Bot Token（変更する場合のみ入力）"
                className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-pink/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-pink bg-white font-mono text-sm"
              />
            </div>
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">チャンネルID</label>
              <input
                value={form.discord_channel_id}
                onChange={e => setForm(f => ({ ...f, discord_channel_id: e.target.value }))}
                placeholder="123456789012345678"
                className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-pink/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-pink bg-white font-mono"
              />
            </div>
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">Webhook URL（Bot不要）</label>
              <div className="flex gap-2">
                <input
                  value={webhookUrl}
                  onChange={e => setWebhookUrl(e.target.value)}
                  placeholder="https://discord.com/api/webhooks/..."
                  className="flex-1 px-4 py-2.5 rounded-2xl border-2 border-pastel-pink/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-pink bg-white font-mono text-sm"
                />
                <button
                  onClick={testWebhook}
                  className="px-4 py-2 btn-puffy btn-puffy-pink text-gray-700 font-bold text-sm rounded-2xl"
                >
                  テスト
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Dynmap/BlueMap */}
        <div className="card-puffy p-6">
          <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4 flex items-center gap-2">
            <Globe size={20} className="text-pastel-blue" /> Dynmap / BlueMap
          </h2>
          <div>
            <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">マップURL</label>
            <input
              value={form.dynmap_url}
              onChange={e => setForm(f => ({ ...f, dynmap_url: e.target.value }))}
              placeholder="http://your-server:8123"
              className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white"
            />
            {form.dynmap_url && (
              <a
                href={form.dynmap_url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-xs text-blue-400 hover:underline mt-1 inline-block"
              >
                マップを開く →
              </a>
            )}
          </div>
        </div>

        {/* 保存ボタン */}
        <button
          onClick={save}
          disabled={saving}
          className="btn-puffy w-full py-4 text-gray-700 font-black text-lg flex items-center justify-center gap-2 disabled:opacity-50"
        >
          <Save size={20} />
          {saving ? '保存中...' : '設定を保存'}
        </button>

        {/* 危険ゾーン */}
        <div className="card-puffy p-6 border-2 border-red-200 dark:border-red-900">
          <h2 className="font-black text-red-500 text-xl mb-4 flex items-center gap-2">
            <Trash2 size={20} /> 危険ゾーン
          </h2>
          {!showDelete ? (
            <button
              onClick={() => setShowDelete(true)}
              className="btn-puffy btn-puffy-danger px-6 py-3 text-white font-bold rounded-2xl"
            >
              このサーバーを削除
            </button>
          ) : (
            <div className="space-y-4">
              <p className="text-sm text-red-500 font-semibold">
                ⚠️ この操作は取り消せません。サーバーの設定・データが失われます。
              </p>
              <div className="flex items-center gap-3">
                <input
                  type="checkbox"
                  id="delete-files"
                  checked={deleteFiles}
                  onChange={e => setDeleteFiles(e.target.checked)}
                  className="w-4 h-4 accent-red-400"
                />
                <label htmlFor="delete-files" className="text-sm font-bold text-red-500">
                  サーバーのファイルも削除する（復元不可）
                </label>
              </div>
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                  確認のためサーバー名「<span className="text-red-500">{server.name}</span>」を入力:
                </label>
                <input
                  value={deleteConfirm}
                  onChange={e => setDeleteConfirm(e.target.value)}
                  placeholder={server.name}
                  className="w-full px-4 py-2.5 rounded-2xl border-2 border-red-300 dark:border-red-800 dark:bg-dream-surface dark:text-white focus:outline-none focus:border-red-500 bg-white"
                />
              </div>
              <div className="flex gap-3">
                <button
                  onClick={handleDelete}
                  disabled={deleteConfirm !== server.name}
                  className="btn-puffy btn-puffy-danger px-6 py-3 text-white font-bold rounded-2xl disabled:opacity-50"
                >
                  削除を実行
                </button>
                <button
                  onClick={() => { setShowDelete(false); setDeleteConfirm('') }}
                  className="px-6 py-3 rounded-2xl border-2 border-gray-300 text-gray-600 font-bold hover:bg-gray-50"
                >
                  キャンセル
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </AppLayout>
  )
}
