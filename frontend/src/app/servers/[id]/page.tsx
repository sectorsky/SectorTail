'use client'
import { useEffect, useState, useCallback } from 'react'
import { useParams } from 'next/navigation'
import Link from 'next/link'
import { motion } from 'framer-motion'
import AppLayout from '@/components/layout/AppLayout'
import { serverApi, backupApi, metricsApi } from '@/lib/api'
import { MinecraftServer } from '@/types'
import {
  Terminal, FolderOpen, Archive, Settings,
  Users, Play, Square, RotateCcw,
  CheckSquare, Download, RefreshCw,
} from 'lucide-react'
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, Legend,
} from 'recharts'
import { cn, STATUS_LABELS, STATUS_COLORS, SERVER_TYPE_LABELS, SERVER_TYPE_COLORS, formatBytes, formatDate } from '@/lib/utils'
import toast from 'react-hot-toast'

// ③ JST ラベル生成（グラフ用）
function toJstLabel(iso: string): string {
  try {
    return new Date(iso).toLocaleString('ja-JP', {
      timeZone: 'Asia/Tokyo',
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return iso.slice(11, 16)
  }
}

export default function ServerDetailPage() {
  const params   = useParams()
  const serverId = params.id as string

  const [server,         setServer]         = useState<MinecraftServer | null>(null)
  const [metrics,        setMetrics]        = useState<any[]>([])
  const [backups,        setBackups]        = useState<any[]>([])
  const [loadingServer,  setLoadingServer]  = useState(true)
  const [loadingBackups, setLoadingBackups] = useState(true)
  const [eulaChecked,    setEulaChecked]    = useState(false)
  const [eulaAccepting,  setEulaAccepting]  = useState(false)
  const [creatingBackup, setCreatingBackup] = useState(false)
  const [downloading,    setDownloading]    = useState(false)

  const loadServer = useCallback(async () => {
    try {
      const res = await serverApi.get(serverId)
      setServer(res.data)
    } catch {
      toast.error('サーバー情報の取得に失敗しました')
    } finally {
      setLoadingServer(false)
    }
  }, [serverId])

  const loadMetrics = useCallback(async () => {
    try {
      const res = await metricsApi.get(serverId, 1)
      setMetrics(res.data.metrics.map((m: any) => ({
        ...m,
        time: toJstLabel(m.timestamp),
      })))
    } catch {}
  }, [serverId])

  const loadBackups = useCallback(async () => {
    try {
      const res = await backupApi.list(serverId)
      setBackups(res.data.backups ?? [])
    } catch {} finally {
      setLoadingBackups(false)
    }
  }, [serverId])

  useEffect(() => {
    loadServer()
    loadMetrics()
    loadBackups()
    const t = setInterval(() => { loadServer(); loadMetrics() }, 10000)
    return () => clearInterval(t)
  }, [loadServer, loadMetrics, loadBackups])

  const handleAcceptEula = async () => {
    if (!eulaChecked) { toast.error('チェックボックスにチェックを入れてください'); return }
    setEulaAccepting(true)
    try {
      await serverApi.acceptEula(serverId)
      toast.success('EULAに同意しました！サーバーを起動できます。')
      loadServer()
    } catch (e: any) {
      toast.error(e.response?.data?.detail || 'EULA同意に失敗しました')
    } finally { setEulaAccepting(false) }
  }

  const handleDownloadJar = async () => {
    setDownloading(true)
    try {
      await serverApi.downloadJar(serverId)
      toast.success(
        server?.server_type === 'bedrock'
          ? 'Bedrockバイナリのダウンロードを開始しました'
          : 'JARのダウンロードを開始しました'
      )
      setTimeout(loadServer, 3000)
    } catch (e: any) {
      toast.error(e.response?.data?.detail || 'ダウンロードに失敗しました')
    } finally { setDownloading(false) }
  }

  const serverAction = async (fn: () => Promise<any>, msg: string) => {
    try {
      await fn()
      toast.success(msg)
      setTimeout(loadServer, 1500)
    } catch (e: any) {
      toast.error(e.response?.data?.detail || 'エラーが発生しました')
    }
  }

  const createBackup = async () => {
    setCreatingBackup(true)
    try {
      await backupApi.create(serverId)
      toast.success('バックアップを開始しました')
      setTimeout(loadBackups, 2000)
    } catch {
      toast.error('バックアップに失敗しました')
    } finally { setCreatingBackup(false) }
  }

  const restoreBackup = async (path: string) => {
    if (!confirm('このバックアップからリストアしますか？サーバーを停止してから実行してください。')) return
    try {
      await backupApi.restore(serverId, path)
      toast.success('リストアが完了しました')
    } catch { toast.error('リストアに失敗しました') }
  }

  if (loadingServer) {
    return (
      <AppLayout title="サーバー詳細">
        <div className="flex items-center justify-center py-20 text-gray-400">読み込み中...</div>
      </AppLayout>
    )
  }

  if (!server) {
    return (
      <AppLayout title="サーバー詳細">
        <div className="card-puffy p-10 text-center text-gray-400">サーバーが見つかりません</div>
      </AppLayout>
    )
  }

  const isRunning    = server.status === 'running'
  const isStopped    = server.status === 'stopped' || server.status === 'crashed'
  const isProcessing = ['starting', 'stopping'].includes(server.status)
  const isBedrock    = server.server_type === 'bedrock'

  // ② 情報グリッドのアイテムを組み立て
  const infoItems = [
    { label: 'ポート',    value: `:${server.port}` },
    { label: '最大メモリ', value: server.max_memory },
    // Bedrock は Java バージョンの代わりにバイナリバージョンを表示
    isBedrock
      ? { label: 'Bedrock バージョン', value: server.bedrock_version ? `v${server.bedrock_version}` : '取得中...' }
      : { label: 'Java',              value: `JDK ${server.java_version}` },
    { label: 'EULA', value: server.eula_accepted ? '✅ 同意済み' : '❌ 未同意' },
  ]

  return (
    <AppLayout title={server.display_name || server.name}>
      <div className="space-y-6">

        {/* ── ステータスカード ─────────────────────────────── */}
        <div className="card-puffy p-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-center gap-4">
              <div className="w-14 h-14 rounded-3xl bg-gradient-to-br from-pastel-blue to-pastel-pink flex items-center justify-center text-3xl shadow-puffy">
                {isBedrock ? '🪨'
                  : server.server_type === 'paper'  ? '📄'
                  : server.server_type === 'forge'  ? '⚙️'
                  : server.server_type === 'fabric' ? '🧵' : '🌿'}
              </div>
              <div>
                <h2 className="text-xl font-black text-gray-800 dark:text-white">
                  {server.display_name || server.name}
                </h2>
                <div className="flex items-center gap-2 mt-1 flex-wrap">
                  <span className={cn('text-xs font-bold px-2 py-0.5 rounded-full', SERVER_TYPE_COLORS[server.server_type])}>
                    {SERVER_TYPE_LABELS[server.server_type]}
                  </span>
                  {/* Bedrock はバイナリバージョン、Java 系は mc_version を表示 */}
                  {isBedrock
                    ? server.bedrock_version
                      ? <span className="text-xs text-gray-400 font-mono">v{server.bedrock_version}</span>
                      : <span className="text-xs text-gray-400">Bedrock 最新版</span>
                    : <span className="text-xs text-gray-400">{server.mc_version}</span>
                  }
                  <span className={cn('text-xs font-bold', STATUS_COLORS[server.status])}>
                    ● {STATUS_LABELS[server.status] ?? server.status}
                  </span>
                </div>
              </div>
            </div>

            {/* 操作ボタン群 */}
            <div className="flex gap-2 flex-wrap">
              {isStopped && (
                <motion.button
                  whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
                  disabled={!server.eula_accepted || !server.jar_ready}
                  onClick={() => serverAction(() => serverApi.start(serverId), '起動しました！')}
                  className="flex items-center gap-1.5 px-4 py-2 rounded-2xl bg-green-400 text-white font-bold text-sm shadow-btn disabled:opacity-40 disabled:cursor-not-allowed"
                  title={!server.eula_accepted ? 'EULAに同意してください' : !server.jar_ready ? 'バイナリをダウンロードしてください' : ''}
                >
                  <Play size={14} fill="currentColor" /> 起動
                </motion.button>
              )}
              {isRunning && (
                <>
                  <motion.button
                    whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
                    onClick={() => serverAction(() => serverApi.stop(serverId), '停止しました')}
                    className="flex items-center gap-1.5 px-4 py-2 rounded-2xl bg-red-400 text-white font-bold text-sm shadow-btn"
                  >
                    <Square size={14} fill="currentColor" /> 停止
                  </motion.button>
                  <motion.button
                    whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
                    onClick={() => serverAction(() => serverApi.restart(serverId), '再起動しました')}
                    className="flex items-center gap-1.5 px-4 py-2 rounded-2xl bg-yellow-400 text-white font-bold text-sm shadow-btn"
                  >
                    <RotateCcw size={14} /> 再起動
                  </motion.button>
                </>
              )}
              {isProcessing && (
                <span className="flex items-center gap-1.5 px-4 py-2 rounded-2xl bg-gray-100 dark:bg-dream-surface text-gray-500 font-bold text-sm">
                  <RefreshCw size={14} className="animate-spin" /> 処理中...
                </span>
              )}
            </div>
          </div>

          {/* サーバー情報グリッド（Bedrock はバイナリバージョン表示） */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mt-5">
            {infoItems.map(({ label, value }) => (
              <div key={label} className="bg-pastel-blue/10 dark:bg-dream-surface rounded-2xl px-4 py-3 text-center">
                <p className="text-xs text-gray-400 font-semibold">{label}</p>
                <p className="text-sm font-black text-gray-700 dark:text-white mt-0.5">{value}</p>
              </div>
            ))}
          </div>
        </div>

        {/* ── EULA 同意セクション ──────────────────────────── */}
        {!server.eula_accepted && (
          <div className="card-puffy p-6 border-2 border-pink-200 dark:border-pink-800/40">
            <h3 className="font-black text-gray-800 dark:text-white text-lg mb-3 flex items-center gap-2">
              <CheckSquare size={20} className="text-pink-400" />
              Minecraft EULA への同意が必要です
            </h3>
            <p className="text-sm text-gray-500 dark:text-gray-400 mb-4 leading-relaxed">
              Minecraftサーバーを起動するには、
              <a href="https://aka.ms/MinecraftEULA" target="_blank" rel="noopener noreferrer"
                className="text-blue-500 underline mx-1 font-semibold">
                Minecraft EULA (エンドユーザーライセンス契約)
              </a>
              に同意する必要があります。
              同意すると <code className="bg-gray-100 dark:bg-dream-surface px-1 rounded text-xs">eula.txt</code> が自動生成されます。
            </p>
            <label className="flex items-start gap-3 cursor-pointer group mb-4">
              <div className="relative mt-0.5">
                <input type="checkbox" checked={eulaChecked}
                  onChange={e => setEulaChecked(e.target.checked)} className="sr-only" />
                <div className={cn(
                  'w-6 h-6 rounded-lg border-2 flex items-center justify-center transition-all shadow-btn',
                  eulaChecked
                    ? 'bg-gradient-to-br from-pastel-blue to-pastel-pink border-transparent'
                    : 'border-gray-300 dark:border-dream-border bg-white dark:bg-dream-surface group-hover:border-pink-300'
                )}>
                  {eulaChecked && <span className="text-white text-sm font-black">✓</span>}
                </div>
              </div>
              <span className="text-sm font-semibold text-gray-700 dark:text-gray-200 leading-relaxed">
                Minecraft EULAを読み、内容に同意します。これにより
                <code className="mx-1 bg-gray-100 dark:bg-dream-surface px-1 rounded text-xs">eula=true</code>
                が書き込まれます。
              </span>
            </label>
            <motion.button
              whileHover={{ scale: eulaChecked ? 1.03 : 1 }}
              whileTap={{ scale: eulaChecked ? 0.97 : 1 }}
              disabled={!eulaChecked || eulaAccepting}
              onClick={handleAcceptEula}
              className="btn-puffy px-6 py-2.5 text-gray-700 font-black text-sm disabled:opacity-40 disabled:cursor-not-allowed flex items-center gap-2"
            >
              <CheckSquare size={16} />
              {eulaAccepting ? '処理中...' : 'EULAに同意してeula.txtを生成する'}
            </motion.button>
          </div>
        )}

        {/* ── バイナリ / JAR 未ダウンロードバナー ─────────── */}
        {!server.jar_ready && (
          <div className="card-puffy p-5 border-2 border-yellow-200 dark:border-yellow-800/40 flex items-center gap-4">
            <div className="flex-1">
              <p className="font-black text-gray-800 dark:text-white text-sm">
                {isBedrock ? '📦 Bedrock バイナリが未ダウンロードです' : '📦 サーバー JAR が未ダウンロードです'}
              </p>
              <p className="text-xs text-gray-500 mt-0.5">
                {isBedrock
                  ? '公式サイトから最新バイナリを自動ダウンロードします'
                  : '起動前にサーバー JAR をダウンロードしてください'}
              </p>
            </div>
            <motion.button
              whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
              disabled={downloading}
              onClick={handleDownloadJar}
              className="btn-puffy px-4 py-2 text-gray-700 font-bold text-sm flex items-center gap-2 disabled:opacity-50"
            >
              <Download size={14} />
              {downloading ? 'DL中...' : 'ダウンロード'}
            </motion.button>
          </div>
        )}

        {/* ── クイックアクセスリンク ────────────────────────── */}
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
          {[
            { href: `/servers/${serverId}/console`,  icon: Terminal,   label: 'コンソール',   color: 'from-blue-400 to-cyan-400' },
            { href: `/servers/${serverId}/files`,    icon: FolderOpen, label: 'ファイル管理', color: 'from-yellow-400 to-orange-400' },
            { href: `/servers/${serverId}/backup`,   icon: Archive,    label: 'バックアップ', color: 'from-purple-400 to-pink-400' },
            { href: `/servers/${serverId}/players`,  icon: Users,      label: 'プレイヤー',   color: 'from-green-400 to-teal-400' },
            { href: `/servers/${serverId}/settings`, icon: Settings,   label: '設定',        color: 'from-gray-400 to-slate-400' },
          ].map(({ href, icon: Icon, label, color }) => (
            <Link key={href} href={href}>
              <motion.div
                whileHover={{ y: -3, scale: 1.03 }}
                whileTap={{ scale: 0.97 }}
                className="card-puffy p-4 flex flex-col items-center gap-2 cursor-pointer text-center"
              >
                <div className={cn('w-10 h-10 rounded-2xl bg-gradient-to-br flex items-center justify-center shadow-btn', color)}>
                  <Icon size={18} className="text-white" />
                </div>
                <span className="text-xs font-black text-gray-600 dark:text-gray-300">{label}</span>
              </motion.div>
            </Link>
          ))}
        </div>

        {/* ── バックアップクイックパネル ───────────────────── */}
        <div className="card-puffy p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-black text-gray-800 dark:text-white flex items-center gap-2">
              <Archive size={18} className="text-purple-400" />
              バックアップ / リストア
            </h3>
            <div className="flex gap-2">
              <motion.button
                whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
                onClick={createBackup} disabled={creatingBackup}
                className="btn-puffy px-3 py-2 text-gray-700 font-bold text-xs flex items-center gap-1.5 disabled:opacity-70"
              >
                <Archive size={13} />
                {creatingBackup ? '作成中...' : 'バックアップ作成'}
              </motion.button>
              <Link href={`/servers/${serverId}/backup`}>
                <motion.button
                  whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
                  className="px-3 py-2 rounded-2xl border-2 border-pastel-blue/40 text-gray-500 font-bold text-xs hover:bg-pastel-blue/10 transition-colors"
                >
                  全履歴を見る →
                </motion.button>
              </Link>
            </div>
          </div>

          {loadingBackups ? (
            <div className="text-center py-6 text-gray-400 text-sm">読み込み中...</div>
          ) : backups.length === 0 ? (
            <div className="text-center py-8 text-gray-400">
              <Archive size={32} className="mx-auto mb-2 opacity-30" />
              <p className="text-sm font-semibold">バックアップがありません</p>
            </div>
          ) : (
            <div className="space-y-2">
              {backups.slice(0, 3).map(b => (
                <div key={b.path} className="flex items-center justify-between px-4 py-3 bg-pastel-blue/10 dark:bg-dream-surface rounded-2xl">
                  <div className="flex items-center gap-3 min-w-0">
                    <Archive size={16} className="text-blue-400 flex-shrink-0" />
                    <div className="min-w-0">
                      <p className="font-bold text-sm text-gray-700 dark:text-white truncate">{b.name}</p>
                      <p className="text-xs text-gray-400">{formatDate(b.created_at)} · {formatBytes(b.size_bytes)}</p>
                    </div>
                  </div>
                  <motion.button
                    whileHover={{ scale: 1.08 }} whileTap={{ scale: 0.95 }}
                    onClick={() => restoreBackup(b.path)}
                    className="flex-shrink-0 flex items-center gap-1 px-3 py-1.5 rounded-xl bg-blue-50 dark:bg-blue-900/30 text-blue-500 text-xs font-bold hover:bg-blue-100 transition-colors ml-2"
                  >
                    <RotateCcw size={12} /> リストア
                  </motion.button>
                </div>
              ))}
              {backups.length > 3 && (
                <p className="text-center text-xs text-gray-400 pt-1">
                  他 {backups.length - 3} 件 ―
                  <Link href={`/servers/${serverId}/backup`} className="text-blue-400 underline ml-1">全て表示</Link>
                </p>
              )}
            </div>
          )}
        </div>

        {/* ── メトリクスグラフ ─────────────────────────────── */}
        <div className="card-puffy p-6">
          <h3 className="font-black text-gray-800 dark:text-white mb-4">📊 CPU / メモリ使用率（直近1時間）</h3>
          {metrics.length === 0 ? (
            <div className="text-center py-10 text-gray-400 text-sm">
              データがありません（サーバーが稼働中に収集されます）
            </div>
          ) : (
            <ResponsiveContainer width="100%" height={240}>
              <LineChart data={metrics}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis dataKey="time" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip contentStyle={{ borderRadius: '12px', border: '1px solid #BDE0FE' }} />
                <Legend />
                <Line type="monotone" dataKey="cpu_percent"  name="CPU%"      stroke="#BDE0FE" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="memory_mb"    name="メモリ(MB)" stroke="#FFC8DD" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="player_count" name="プレイヤー" stroke="#CDB4DB" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </div>

      </div>
    </AppLayout>
  )
}
