import { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import { X, Download, AlertTriangle, Folder, FileText, CheckSquare, Square } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { backupApi } from '@/lib/api'
import LoadingSpinner from '@/components/LoadingSpinner'

interface Props {
  serverId: string
  backupPath: string
  backupName: string
  onRestore: (options: any) => void
  onClose: () => void
}

export default function RestoreModal({ serverId, backupPath, backupName, onRestore, onClose }: Props) {
  const { t } = useI18n()
  const[items, setItems] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [selectedPaths, setSelectedPaths] = useState<Set<string>>(new Set())
  const [overwrite, setOverwrite] = useState(true)
  const [autoStop, setAutoStop] = useState(false)
  const[force, setForce] = useState(false)

  useEffect(() => {
    backupApi.preview(serverId, backupPath)
      .then(res => setItems(res.data.items ||[]))
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [serverId, backupPath])

  const togglePath = (path: string) => {
    setSelectedPaths(prev => {
      const next = new Set(prev)
      if (next.has(path)) next.delete(path)
      else next.add(path)
      return next
    })
  }

  const submit = () => {
    onRestore({
      target_paths: Array.from(selectedPaths),
      overwrite,
      auto_stop: autoStop,
      force
    })
  }

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4" onClick={e => e.target === e.currentTarget && onClose()}>
      <motion.div initial={{ scale: 0.9, y: 20 }} animate={{ scale: 1, y: 0 }} exit={{ scale: 0.9, y: 20 }} className="card-puffy w-full max-w-2xl p-6 relative max-h-[90vh] flex flex-col">
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface"><X size={18} /></button>
        <h2 className="text-xl font-black text-gray-800 dark:text-white mb-2 flex items-center gap-2">
          <Download size={20} className="text-blue-500" /> {t('backup.restore_title')}
        </h2>
        <p className="text-sm text-gray-500 mb-4 truncate">{backupName}</p>

        <div className="flex-1 overflow-hidden flex flex-col gap-4">
          <div className="bg-pastel-blue/10 dark:bg-dream-surface rounded-2xl p-4 flex-1 overflow-y-auto">
            <h3 className="text-sm font-bold text-gray-700 dark:text-white mb-2">{t('backup.preview_files')}</h3>
            {loading ? <LoadingSpinner className="py-10" /> : (
              <div className="space-y-1">
                {items.slice(0, 100).map((item, i) => (
                  <div key={i} className="flex items-center gap-2 text-sm text-gray-600 dark:text-gray-300 cursor-pointer hover:bg-white/50 dark:hover:bg-black/20 p-1 rounded" onClick={() => togglePath(item.name)}>
                    {selectedPaths.has(item.name) ? <CheckSquare size={14} className="text-blue-500" /> : <Square size={14} className="text-gray-400" />}
                    {item.is_dir ? <Folder size={14} className="text-yellow-400" /> : <FileText size={14} className="text-gray-400" />}
                    <span className="truncate">{item.name}</span>
                  </div>
                ))}
                {items.length > 100 && <p className="text-xs text-gray-400 mt-2">... and {items.length - 100} more files</p>}
              </div>
            )}
            <p className="text-xs text-gray-400 mt-2">{t('backup.preview_hint')}</p>
          </div>

          <div className="space-y-3 bg-red-50 dark:bg-red-900/10 p-4 rounded-2xl border border-red-200 dark:border-red-900/30">
            <h3 className="text-sm font-bold text-red-600 dark:text-red-400 flex items-center gap-1"><AlertTriangle size={16}/> {t('backup.restore_options')}</h3>
            <label className="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={overwrite} onChange={e => setOverwrite(e.target.checked)} className="w-4 h-4 accent-red-500" />
              <span className="text-sm text-gray-700 dark:text-gray-300">{t('backup.opt_overwrite')}</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={autoStop} onChange={e => setAutoStop(e.target.checked)} className="w-4 h-4 accent-red-500" />
              <span className="text-sm text-gray-700 dark:text-gray-300">{t('backup.opt_auto_stop')}</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={force} onChange={e => setForce(e.target.checked)} className="w-4 h-4 accent-red-500" />
              <span className="text-sm text-red-600 dark:text-red-400 font-bold">{t('backup.opt_force')}</span>
            </label>
          </div>
        </div>

        <div className="pt-4 flex gap-3 mt-auto">
          <button onClick={onClose} className="flex-1 py-3 rounded-2xl border-2 border-gray-200 text-gray-500 font-bold hover:bg-gray-50">{t('common.cancel')}</button>
          <button onClick={submit} className="flex-1 btn-puffy btn-puffy-danger py-3 text-white font-bold flex items-center justify-center gap-2">
            <Download size={16} /> {t('backup.execute_restore')}
          </button>
        </div>
      </motion.div>
    </motion.div>
  )
}
