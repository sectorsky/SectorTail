'use client'
import { useState, useEffect, useCallback } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import { serverApi, transferApi } from '@/lib/api'
import { MinecraftServer } from '@/types'
import { ArrowRight, FolderInput, Copy, MoveRight } from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'

export default function TransferPage() {
  const { t } = useI18n()
  const [servers,     setServers]     = useState<MinecraftServer[]>([])
  const [srcServerId, setSrcServerId] = useState('')
  const [dstServerId, setDstServerId] = useState('')
  const [srcPath,     setSrcPath]     = useState('')
  const [dstPath,     setDstPath]     = useState('')
  const [operation,   setOperation]   = useState<'copy' | 'move'>('copy')
  const [loading,     setLoading]     = useState(false)

  const load = useCallback(async () => {
    try {
      const res = await serverApi.list()
      setServers(res.data)
    } catch { toast.error(t('transfer.load_error')) }
  }, [t])

  useEffect(() => { load() }, [load])

  const execute = async () => {
    if (!srcServerId || !dstServerId) { toast.error(t('transfer.no_servers_error')); return }
    if (!srcPath.trim()) { toast.error(t('transfer.no_src_path_error')); return }
    if (!dstPath.trim()) { toast.error(t('transfer.no_dst_path_error')); return }
    if (srcServerId === dstServerId && srcPath === dstPath) { toast.error(t('transfer.same_error')); return }
    setLoading(true)
    try {
      await transferApi.transfer({
        source_server_id: srcServerId, destination_server_id: dstServerId,
        source_path: srcPath, destination_path: dstPath, operation,
      })
      toast.success(operation === 'copy' ? t('transfer.copy_success') : t('transfer.move_success'))
      setSrcPath(''); setDstPath('')
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || t('transfer.transfer_error'))
    } finally { setLoading(false) }
  }

  const srcServer = servers.find(s => s.id === srcServerId)
  const dstServer = servers.find(s => s.id === dstServerId)

  const SELECT_CLS = 'w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-bg dark:text-white focus:outline-none bg-white font-semibold'
  const INPUT_CLS  = 'w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-bg dark:text-white focus:outline-none bg-white font-mono text-sm'

  const GUIDE_ITEMS = [
    t('transfer.guide_1'), t('transfer.guide_2'),
    t('transfer.guide_3'), t('transfer.guide_4'), t('transfer.guide_5'),
  ]

  return (
    <AppLayout title={t('transfer.page_title')}>
      <div className="max-w-2xl space-y-6">
        <div className="card-puffy p-6">
          <div className="flex items-center gap-3 mb-6">
            <FolderInput size={22} className="text-pastel-blue" />
            <h2 className="font-black text-gray-800 dark:text-white text-xl">{t('transfer.page_title')}</h2>
          </div>

          <div className="grid grid-cols-1 gap-6">
            {/* 転送元 */}
            <div className="space-y-3 p-4 bg-pastel-blue/10 dark:bg-dream-surface rounded-2xl">
              <h3 className="font-bold text-gray-700 dark:text-white text-sm">{t('transfer.src_label')}</h3>
              <div>
                <label className="block text-xs font-semibold text-gray-600 dark:text-gray-400 mb-1">{t('transfer.server_label')}</label>
                <select value={srcServerId} onChange={e => setSrcServerId(e.target.value)} className={SELECT_CLS}>
                  <option value="">{t('transfer.select_server')}</option>
                  {servers.map(s => <option key={s.id} value={s.id}>{s.display_name || s.name}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-gray-600 dark:text-gray-400 mb-1">{t('transfer.path_label')}</label>
                <input value={srcPath} onChange={e => setSrcPath(e.target.value)} placeholder={t('transfer.path_placeholder')} className={INPUT_CLS} />
              </div>
              {srcServer && <p className="text-xs text-gray-400 font-mono break-all">{srcServer.name}/{srcPath}</p>}
            </div>

            {/* 操作選択 */}
            <div className="flex items-center justify-center gap-4">
              <div className="flex items-center gap-2">
                <button onClick={() => setOperation('copy')}
                  className={`flex items-center gap-2 px-4 py-2 rounded-2xl font-bold text-sm transition-all ${operation === 'copy' ? 'bg-pastel-blue text-blue-800 shadow-puffy' : 'bg-gray-100 text-gray-500 dark:bg-dream-surface dark:text-gray-400'}`}>
                  <Copy size={16} /> {t('transfer.copy_btn_label')}
                </button>
                <button onClick={() => setOperation('move')}
                  className={`flex items-center gap-2 px-4 py-2 rounded-2xl font-bold text-sm transition-all ${operation === 'move' ? 'bg-pastel-pink text-pink-800 shadow-puffy-pink' : 'bg-gray-100 text-gray-500 dark:bg-dream-surface dark:text-gray-400'}`}>
                  <MoveRight size={16} /> {t('transfer.move_btn_label')}
                </button>
              </div>
              <ArrowRight size={24} className="text-gray-400" />
            </div>

            {/* 転送先 */}
            <div className="space-y-3 p-4 bg-pastel-pink/10 dark:bg-dream-surface rounded-2xl">
              <h3 className="font-bold text-gray-700 dark:text-white text-sm">{t('transfer.dst_label')}</h3>
              <div>
                <label className="block text-xs font-semibold text-gray-600 dark:text-gray-400 mb-1">{t('transfer.server_label')}</label>
                <select value={dstServerId} onChange={e => setDstServerId(e.target.value)}
                  className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-pink/40 dark:border-dream-border dark:bg-dream-bg dark:text-white focus:outline-none bg-white font-semibold">
                  <option value="">{t('transfer.select_server')}</option>
                  {servers.map(s => <option key={s.id} value={s.id}>{s.display_name || s.name}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-gray-600 dark:text-gray-400 mb-1">{t('transfer.path_label')}</label>
                <input value={dstPath} onChange={e => setDstPath(e.target.value)} placeholder={t('transfer.path_placeholder')}
                  className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-pink/40 dark:border-dream-border dark:bg-dream-bg dark:text-white focus:outline-none bg-white font-mono text-sm" />
              </div>
              {dstServer && <p className="text-xs text-gray-400 font-mono break-all">{dstServer.name}/{dstPath}</p>}
            </div>
          </div>

          <button onClick={execute} disabled={loading || !srcServerId || !dstServerId || !srcPath || !dstPath}
            className={`mt-6 w-full py-4 font-black text-lg rounded-2xl flex items-center justify-center gap-2 disabled:opacity-50 transition-all ${
              operation === 'copy' ? 'btn-puffy text-gray-700' : 'btn-puffy btn-puffy-pink text-gray-700'
            }`}>
            {loading ? t('transfer.processing')
              : operation === 'copy' ? <><Copy size={20} /> {t('transfer.execute_copy')}</>
              : <><MoveRight size={20} /> {t('transfer.execute_move')}</>
            }
          </button>
        </div>

        <div className="card-puffy p-6">
          <h3 className="font-black text-gray-800 dark:text-white mb-3">{t('transfer.guide_title')}</h3>
          <ul className="text-sm text-gray-600 dark:text-gray-400 space-y-2">
            {GUIDE_ITEMS.map((item, i) => <li key={i}>• {item}</li>)}
          </ul>
        </div>
      </div>
    </AppLayout>
  )
}
