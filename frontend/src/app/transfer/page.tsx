'use client'
import { useState, useEffect, useCallback } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import { serverApi, transferApi } from '@/lib/api'
import { MinecraftServer } from '@/types'
import { ArrowRight, FolderInput, Copy, MoveRight } from 'lucide-react'
import toast from 'react-hot-toast'

export default function TransferPage() {
  const [servers, setServers] = useState<MinecraftServer[]>([])
  const [srcServerId, setSrcServerId] = useState('')
  const [dstServerId, setDstServerId] = useState('')
  const [srcPath, setSrcPath] = useState('')
  const [dstPath, setDstPath] = useState('')
  const [operation, setOperation] = useState<'copy' | 'move'>('copy')
  const [loading, setLoading] = useState(false)

  const load = useCallback(async () => {
    try {
      const res = await serverApi.list()
      setServers(res.data)
    } catch {
      toast.error('サーバー一覧の取得に失敗しました')
    }
  }, [])

  useEffect(() => { load() }, [load])

  const execute = async () => {
    if (!srcServerId || !dstServerId) { toast.error('転送元と転送先のサーバーを選択してください'); return }
    if (!srcPath.trim()) { toast.error('転送元パスを入力してください'); return }
    if (!dstPath.trim()) { toast.error('転送先パスを入力してください'); return }
    if (srcServerId === dstServerId && srcPath === dstPath) {
      toast.error('転送元と転送先が同じです')
      return
    }
    setLoading(true)
    try {
      await transferApi.transfer({
        source_server_id: srcServerId,
        destination_server_id: dstServerId,
        source_path: srcPath,
        destination_path: dstPath,
        operation,
      })
      toast.success(`${operation === 'copy' ? 'コピー' : '移動'}が完了しました`)
      setSrcPath('')
      setDstPath('')
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || '転送に失敗しました')
    } finally {
      setLoading(false)
    }
  }

  const srcServer = servers.find(s => s.id === srcServerId)
  const dstServer = servers.find(s => s.id === dstServerId)

  return (
    <AppLayout title="サーバー間ファイル転送">
      <div className="max-w-2xl space-y-6">
        <div className="card-puffy p-6">
          <div className="flex items-center gap-3 mb-6">
            <FolderInput size={22} className="text-pastel-blue" />
            <h2 className="font-black text-gray-800 dark:text-white text-xl">
              サーバー間ファイル転送
            </h2>
          </div>
          <p className="text-sm text-gray-500 mb-6">
            サーバー間でファイルやフォルダをコピー・移動できます。<br />
            ワールドデータ・プラグイン設定の共有に活用できます。
          </p>

          <div className="grid grid-cols-1 gap-6">
            {/* 転送元 */}
            <div className="space-y-3 p-4 bg-pastel-blue/10 dark:bg-dream-surface rounded-2xl">
              <h3 className="font-bold text-gray-700 dark:text-white text-sm">📦 転送元</h3>
              <div>
                <label className="block text-xs font-semibold text-gray-600 dark:text-gray-400 mb-1">サーバー</label>
                <select
                  value={srcServerId}
                  onChange={e => setSrcServerId(e.target.value)}
                  className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-bg dark:text-white focus:outline-none bg-white font-semibold"
                >
                  <option value="">サーバーを選択</option>
                  {servers.map(s => (
                    <option key={s.id} value={s.id}>{s.display_name || s.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-gray-600 dark:text-gray-400 mb-1">パス（サーバールートからの相対パス）</label>
                <input
                  value={srcPath}
                  onChange={e => setSrcPath(e.target.value)}
                  placeholder="例: world/region または plugins/MyPlugin"
                  className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-bg dark:text-white focus:outline-none bg-white font-mono text-sm"
                />
              </div>
              {srcServer && (
                <p className="text-xs text-gray-400 font-mono break-all">
                  {srcServer.name}/{srcPath}
                </p>
              )}
            </div>

            {/* 矢印 */}
            <div className="flex items-center justify-center gap-4">
              <div className="flex items-center gap-2">
                <button
                  onClick={() => setOperation('copy')}
                  className={`flex items-center gap-2 px-4 py-2 rounded-2xl font-bold text-sm transition-all ${operation === 'copy' ? 'bg-pastel-blue text-blue-800 shadow-puffy' : 'bg-gray-100 text-gray-500 dark:bg-dream-surface dark:text-gray-400'}`}
                >
                  <Copy size={16} /> コピー
                </button>
                <button
                  onClick={() => setOperation('move')}
                  className={`flex items-center gap-2 px-4 py-2 rounded-2xl font-bold text-sm transition-all ${operation === 'move' ? 'bg-pastel-pink text-pink-800 shadow-puffy-pink' : 'bg-gray-100 text-gray-500 dark:bg-dream-surface dark:text-gray-400'}`}
                >
                  <MoveRight size={16} /> 移動
                </button>
              </div>
              <ArrowRight size={24} className="text-gray-400" />
            </div>

            {/* 転送先 */}
            <div className="space-y-3 p-4 bg-pastel-pink/10 dark:bg-dream-surface rounded-2xl">
              <h3 className="font-bold text-gray-700 dark:text-white text-sm">📥 転送先</h3>
              <div>
                <label className="block text-xs font-semibold text-gray-600 dark:text-gray-400 mb-1">サーバー</label>
                <select
                  value={dstServerId}
                  onChange={e => setDstServerId(e.target.value)}
                  className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-pink/40 dark:border-dream-border dark:bg-dream-bg dark:text-white focus:outline-none bg-white font-semibold"
                >
                  <option value="">サーバーを選択</option>
                  {servers.map(s => (
                    <option key={s.id} value={s.id}>{s.display_name || s.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-gray-600 dark:text-gray-400 mb-1">パス（サーバールートからの相対パス）</label>
                <input
                  value={dstPath}
                  onChange={e => setDstPath(e.target.value)}
                  placeholder="例: world/region または plugins/MyPlugin"
                  className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-pink/40 dark:border-dream-border dark:bg-dream-bg dark:text-white focus:outline-none bg-white font-mono text-sm"
                />
              </div>
              {dstServer && (
                <p className="text-xs text-gray-400 font-mono break-all">
                  {dstServer.name}/{dstPath}
                </p>
              )}
            </div>
          </div>

          {/* 実行ボタン */}
          <button
            onClick={execute}
            disabled={loading || !srcServerId || !dstServerId || !srcPath || !dstPath}
            className={`mt-6 w-full py-4 font-black text-lg rounded-2xl flex items-center justify-center gap-2 disabled:opacity-50 transition-all ${
              operation === 'copy'
                ? 'btn-puffy text-gray-700'
                : 'btn-puffy btn-puffy-pink text-gray-700'
            }`}
          >
            {loading ? (
              '処理中...'
            ) : operation === 'copy' ? (
              <><Copy size={20} /> ファイルをコピー</>
            ) : (
              <><MoveRight size={20} /> ファイルを移動</>
            )}
          </button>
        </div>

        {/* 使い方ガイド */}
        <div className="card-puffy p-6">
          <h3 className="font-black text-gray-800 dark:text-white mb-3">💡 使い方ガイド</h3>
          <ul className="text-sm text-gray-600 dark:text-gray-400 space-y-2">
            <li>• パスはサーバーディレクトリのルートからの相対パスで指定します</li>
            <li>• ディレクトリ全体を転送する場合、パスにディレクトリ名を指定します（例: <code className="font-mono text-xs bg-gray-100 dark:bg-dream-surface px-1 rounded">world</code>）</li>
            <li>• 「移動」を選択した場合、転送元のファイルは削除されます</li>
            <li>• 同じサーバー内での移動もサポートしています</li>
            <li>• 転送先に同名のファイルが存在する場合は上書きされます</li>
          </ul>
        </div>
      </div>
    </AppLayout>
  )
}
