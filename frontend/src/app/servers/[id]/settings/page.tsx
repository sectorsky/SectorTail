'use client'
import { useEffect, useState } from 'react'
import { useParams } from 'next/navigation'
import AppLayout from '@/components/layout/AppLayout'
import { serverApi } from '@/lib/api'
import toast from 'react-hot-toast'
import { motion } from 'framer-motion'
import { Save } from 'lucide-react'

export default function ServerSettingsPage() {
  const params = useParams()
  const serverId = params.id as string
  const [form, setForm] = useState<any>(null)
  const [saving, setSaving] = useState(false)
  const [eulaAccepted, setEulaAccepted] = useState(false)

  useEffect(() => {
    serverApi.get(serverId).then(res => {
      setForm(res.data)
      setEulaAccepted(res.data.eula_accepted)
    }).catch(() => toast.error('設定の読み込みに失敗しました'))
  }, [serverId])

  const save = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    try {
      await serverApi.update(serverId, form)
      toast.success('設定を保存しました')
    } catch {
      toast.error('保存に失敗しました')
    } finally {
      setSaving(false)
    }
  }

  const acceptEula = async () => {
    try {
      await serverApi.acceptEula(serverId)
      setEulaAccepted(true)
      toast.success('EULAに同意しました')
    } catch {
      toast.error('EULA同意に失敗しました')
    }
  }

  if (!form) return <AppLayout title="設定"><div className="text-center py-20 text-gray-400">読み込み中...</div></AppLayout>

  return (
    <AppLayout title="サーバー設定">
      <div className="max-w-2xl space-y-6">
        {!eulaAccepted && (
          <div className="card-puffy p-5 border-2 border-yellow-300 bg-yellow-50 dark:bg-yellow-900/20">
            <h3 className="font-black text-yellow-700 dark:text-yellow-400 mb-2">⚠️ EULA未同意</h3>
            <p className="text-sm text-yellow-600 dark:text-yellow-400 mb-3">
              Minecraft EULAに同意するとサーバーを起動できます。<br />
              <a href="https://aka.ms/MinecraftEULA" target="_blank" className="underline">Minecraft EULAを確認する</a>
            </p>
            <div className="flex items-center gap-3">
              <input type="checkbox" id="eula" onChange={e => { if (e.target.checked) acceptEula() }} className="w-4 h-4" />
              <label htmlFor="eula" className="text-sm font-bold text-yellow-700 dark:text-yellow-400">
                Minecraft EULAに同意する
              </label>
            </div>
          </div>
        )}

        <form onSubmit={save} className="card-puffy p-6 space-y-5">
          <h2 className="font-black text-gray-800 dark:text-white text-xl">基本設定</h2>
          
          {[
            { key: 'display_name', label: '表示名', type: 'text', placeholder: 'My Server' },
            { key: 'motd', label: 'MOTD', type: 'text', placeholder: 'A Minecraft Server' },
            { key: 'port', label: 'ポート', type: 'number', placeholder: '25565' },
            { key: 'mc_version', label: 'MCバージョン', type: 'text', placeholder: '1.20.4' },
            { key: 'max_memory', label: '最大メモリ', type: 'text', placeholder: '2G' },
            { key: 'min_memory', label: '最小メモリ', type: 'text', placeholder: '1G' },
            { key: 'jar_file', label: 'JARファイル名', type: 'text', placeholder: 'server.jar' },
          ].map(({ key, label, type, placeholder }) => (
            <div key={key}>
              <label className="block text-xs font-bold text-gray-500 mb-1">{label}</label>
              <input
                type={type}
                value={form[key] || ''}
                onChange={e => setForm({ ...form, [key]: e.target.value })}
                placeholder={placeholder}
                className="w-full px-4 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue"
              />
            </div>
          ))}

          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">JVM追加引数</label>
            <input
              value={form.jvm_args || ''}
              onChange={e => setForm({ ...form, jvm_args: e.target.value })}
              placeholder="-XX:+UseG1GC -XX:+ParallelRefProcEnabled"
              className="w-full px-4 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-mono text-sm focus:outline-none focus:border-pastel-blue"
            />
          </div>

          <div className="flex items-center gap-3 p-3 bg-pastel-blue/10 rounded-xl">
            <input
              type="checkbox"
              id="auto_restart"
              checked={form.auto_restart || false}
              onChange={e => setForm({ ...form, auto_restart: e.target.checked })}
              className="w-4 h-4"
            />
            <label htmlFor="auto_restart" className="text-sm font-bold text-gray-600 dark:text-gray-300">
              クラッシュ時に自動再起動
            </label>
          </div>

          <h3 className="font-black text-gray-700 dark:text-white pt-2">Discord連携</h3>
          {[
            { key: 'discord_channel_id', label: 'チャンネルID', placeholder: '1234567890' },
            { key: 'discord_bot_token', label: 'Bot Token', placeholder: 'Bot Token...' },
          ].map(({ key, label, placeholder }) => (
            <div key={key}>
              <label className="block text-xs font-bold text-gray-500 mb-1">{label}</label>
              <input
                value={form[key] || ''}
                onChange={e => setForm({ ...form, [key]: e.target.value })}
                placeholder={placeholder}
                className="w-full px-4 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue"
              />
            </div>
          ))}

          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">ワールドマップURL (Dynmap/BlueMap)</label>
            <input
              value={form.dynmap_url || ''}
              onChange={e => setForm({ ...form, dynmap_url: e.target.value })}
              placeholder="http://your-server:8123"
              className="w-full px-4 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue"
            />
          </div>

          <motion.button
            type="submit" disabled={saving}
            whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }}
            className="w-full btn-puffy py-3 text-gray-700 font-black flex items-center justify-center gap-2 disabled:opacity-70"
          >
            <Save size={16} /> {saving ? '保存中...' : '設定を保存'}
          </motion.button>
        </form>
      </div>
    </AppLayout>
  )
}
