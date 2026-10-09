'use client'

import { useState, useEffect, useCallback, useRef } from 'react'
import { useParams, useRouter } from 'next/navigation'
import { motion, AnimatePresence } from 'framer-motion'
import { Package, Upload, Trash2, Power, PowerOff, FileArchive, Search, Plus, CheckSquare, Square, RefreshCw, FileCode, RotateCcw, DownloadCloud } from 'lucide-react'
import toast from 'react-hot-toast'
import Cookies from 'js-cookie'
import axios from 'axios'

import AppLayout from '@/components/layout/AppLayout'
import BackButton from '@/components/BackButton'
import LoadingSpinner from '@/components/LoadingSpinner'
import ModSearchModal from '@/components/server/ModSearchModal'
import { useI18n } from '@/contexts/I18nContext'
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'
import { useServerPageTitle } from '@/hooks/useServerPageTitle'
import { getApiBase } from '@/lib/api'
import { formatBytes } from '@/lib/utils'

interface InstalledMod {
  filename: string
  status: 'enabled' | 'disabled' | 'old'
  size: number
  modified_at: number
  relative_path: string
}

interface UpdateInfo {
  status: 'latest' | 'update_available' | 'check_failed' | 'unknown'
  version?: string
  file_url?: string
  new_filename?: string
  provider?: string
}

export default function ServerModsPage() {
  const { id: serverId } = useParams() as { id: string }
  const router = useRouter()
  const { t } = useI18n()
  const { title: pageTitle } = useServerPageTitle(serverId, 'nav.mods')

  const { hasServerPermission } = useAuth()
  const canRead = hasServerPermission(PERM.FILE_READ, serverId)
  const canWrite = hasServerPermission(PERM.FILE_WRITE, serverId)
  const canDelete = hasServerPermission(PERM.FILE_DELETE, serverId)

  const [mods, setMods] = useState<InstalledMod[]>([])
  const [updates, setUpdates] = useState<Record<string, UpdateInfo>>({})
  const [loading, setLoading] = useState(true)
  const [checkingUpdates, setCheckingUpdates] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [uploadProgress, setUploadProgress] = useState<number | null>(null)
  const [uploadFilename, setUploadFilename] = useState<string>('')
  const [searchOpen, setSearchOpen] = useState(false)
  const [selectedMods, setSelectedMods] = useState<Set<string>>(new Set())
  const [activeTasks, setActiveTasks] = useState<any[]>([])
  const fileInputRef = useRef<HTMLInputElement>(null)

  const fetchTasks = useCallback(async () => {
    try {
      const res = await fetch(`${getApiBase()}/api/tasks/`, {
        headers: { Authorization: `Bearer ${Cookies.get('token')}` }
      })
      if (!res.ok) return
      const data = await res.json()
      // Filter tasks related to this server and type='install'
      const relevant = data.tasks.filter((t: any) => t.server_id === serverId && t.type === 'install' && t.status === 'running')
      setActiveTasks(relevant)
    } catch (e) {}
  }, [serverId])

  useEffect(() => {
    fetchTasks()
    const interval = setInterval(fetchTasks, 2000)
    const handleTaskStarted = () => {
      fetchTasks()
      setTimeout(fetchTasks, 500)
    }
    window.addEventListener('task-started', handleTaskStarted)
    return () => {
      clearInterval(interval)
      window.removeEventListener('task-started', handleTaskStarted)
    }
  }, [fetchTasks])

  const fetchMods = useCallback(async () => {
    if (!canRead || !serverId) return
    try {
      setLoading(true)
      const res = await fetch(`${getApiBase()}/api/servers/${serverId}/mods`, {
        headers: { Authorization: `Bearer ${Cookies.get('token')}` }
      })
      if (!res.ok) throw new Error('Failed to fetch')
      const data = await res.json()
      setMods(data.mods || [])
      // Clear selections that no longer exist
      setSelectedMods(prev => {
        const next = new Set(prev)
        const currentNames = new Set(data.mods.map((m: any) => m.filename))
        for (const name of next) {
          if (!currentNames.has(name)) next.delete(name)
        }
        return next
      })
    } catch (e) {
      toast.error(t('common.error'))
    } finally {
      setLoading(false)
    }
  }, [serverId, canRead, t])

  const previousTasksCount = useRef(0)
  useEffect(() => {
    if (previousTasksCount.current > 0 && activeTasks.length === 0) {
      fetchMods()
    }
    previousTasksCount.current = activeTasks.length
  }, [activeTasks.length, fetchMods])

  useEffect(() => {
    fetchMods()
  }, [fetchMods])

  const checkUpdates = async () => {
    const filenames = mods.map(m => m.filename)
    if (filenames.length === 0) return
    setCheckingUpdates(true)
    try {
      const res = await fetch(`${getApiBase()}/api/servers/${serverId}/mods/check_updates`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${Cookies.get('token')}` },
        body: JSON.stringify({ filenames })
      })
      if (!res.ok) throw new Error('Failed to check updates')
      const data = await res.json()
      setUpdates(data.updates || {})
      toast.success(t('api.mods.updates_checked', 'Update check completed'))
    } catch (e: any) {
      const msg = e.message || t('common.error')
      toast.error(msg.startsWith('i18n:') ? t(msg.slice(5)) : msg)
    } finally {
      setCheckingUpdates(false)
    }
  }

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!canWrite) return
    const files = Array.from(e.target.files || [])
    if (files.length === 0) return

    setUploading(true)
    let successCount = 0

    for (let i = 0; i < files.length; i++) {
      const file = files[i]
      try {
        const formData = new FormData()
        formData.append('file', file)
        setUploadProgress(0)
        setUploadFilename(files.length > 1 ? `[${i + 1}/${files.length}] ${file.name}` : file.name)
        
        await axios.post(`${getApiBase()}/api/servers/${serverId}/mods/upload`, formData, {
          headers: { Authorization: `Bearer ${Cookies.get('token')}` },
          onUploadProgress: (progressEvent) => {
            if (progressEvent.total) {
              const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total)
              setUploadProgress(percent)
            }
          }
        })
        successCount++
      } catch (err: any) {
        const msg = err.response?.data?.detail || err.message || t('common.error')
        toast.error(`${file.name}: ` + (msg.startsWith('i18n:') ? t(msg.slice(5)) : msg))
      }
    }

    setUploading(false)
    setUploadProgress(null)
    setUploadFilename('')
    if (fileInputRef.current) fileInputRef.current.value = ''

    if (successCount > 0) {
      toast.success(t('api.mods.uploaded', 'Mod uploaded'))
      fetchMods()
    }
  }

  const toggleSelection = (filename: string) => {
    setSelectedMods(prev => {
      const next = new Set(prev)
      if (next.has(filename)) next.delete(filename)
      else next.add(filename)
      return next
    })
  }

  const toggleAll = () => {
    if (selectedMods.size === mods.length) {
      setSelectedMods(new Set())
    } else {
      setSelectedMods(new Set(mods.map(m => m.filename)))
    }
  }

  const bulkAction = async (action: 'enable' | 'disable' | 'delete', specificFiles?: string[]) => {
    const targetFiles = specificFiles || Array.from(selectedMods)
    if (targetFiles.length === 0) return
    if (action === 'delete' && !confirm(t('common.confirm_delete'))) return
    
    try {
      const res = await fetch(`${getApiBase()}/api/servers/${serverId}/mods/bulk_action`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${Cookies.get('token')}` },
        body: JSON.stringify({ action, filenames: targetFiles })
      })
      if (!res.ok) throw new Error('Bulk action failed')
      const data = await res.json()
      toast.success(t('api.mods.bulk_update_result', { success: data.success?.length || 0, fail: data.failed?.length || 0 }))
      fetchMods()
    } catch (e: any) {
      const msg = e.message || t('common.error')
      toast.error(msg.startsWith('i18n:') ? t(msg.slice(5)) : msg)
    }
  }
  
  const bulkUpdate = async () => {
    const toUpdate = Array.from(selectedMods).filter(fname => updates[fname]?.status === 'update_available')
    if (toUpdate.length === 0) {
      toast.error(t('api.mods.no_updatable_selected', 'No updatable mods selected'))
      return
    }
    if (!confirm(t('api.mods.bulk_update_confirm', { count: toUpdate.length }))) return
    
    let successCount = 0
    let failCount = 0
    for (const fname of toUpdate) {
      const upd = updates[fname]
      try {
        const res = await fetch(`${getApiBase()}/api/servers/${serverId}/mods/update_install`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${Cookies.get('token')}` },
          body: JSON.stringify({
            old_filename: fname,
            file_url: upd.file_url,
            new_filename: upd.new_filename
          })
        })
        if (!res.ok) throw new Error('Update failed')
        successCount++
      } catch (e) {
        failCount++
      }
    }
    toast.success(t('api.mods.bulk_update_result', { success: successCount, fail: failCount }))
    fetchMods()
    checkUpdates()
  }

  const performSingleUpdate = async (filename: string) => {
    const upd = updates[filename]
    if (!upd || upd.status !== 'update_available') return
    if (!confirm(`Update ${filename} to ${upd.version}?`)) return
    
    try {
      const res = await fetch(`${getApiBase()}/api/servers/${serverId}/mods/update_install`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${Cookies.get('token')}` },
        body: JSON.stringify({
          old_filename: filename,
          file_url: upd.file_url,
          new_filename: upd.new_filename
        })
      })
      if (!res.ok) throw new Error('Failed to update')
      toast.success(t('api.mods.update_successful', 'Update successful'))
      fetchMods()
      checkUpdates()
    } catch (e: any) {
      const msg = e.message || t('common.error')
      toast.error(msg.startsWith('i18n:') ? t(msg.slice(5)) : msg)
    }
  }
  
  const rollbackMod = async (filename: string) => {
    // Expected to be .old file
    if (!confirm(t('api.mods.rollback_confirm', { filename }))) return
    try {
      // Find current jar name if possible (usually without .old)
      const current_filename = filename.replace('.old', '')
      const res = await fetch(`${getApiBase()}/api/servers/${serverId}/mods/rollback`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${Cookies.get('token')}` },
        body: JSON.stringify({ old_filename: filename, current_filename })
      })
      if (!res.ok) throw new Error('Failed to rollback')
      toast.success(t('api.mods.rollback_successful', 'Rollback successful'))
      fetchMods()
    } catch (e: any) {
      const msg = e.message || t('common.error')
      toast.error(msg.startsWith('i18n:') ? t(msg.slice(5)) : msg)
    }
  }

  const openConfig = async (filename: string) => {
    try {
      const res = await fetch(`${getApiBase()}/api/servers/${serverId}/mods/config_candidates?filename=${encodeURIComponent(filename)}`, {
        headers: { Authorization: `Bearer ${Cookies.get('token')}` }
      })
      if (!res.ok) throw new Error('Failed to fetch config candidates')
      const data = await res.json()
      const candidates = data.candidates || []
      
      if (candidates.length === 0) {
        toast.error(t('api.mods.no_configs', 'No config files found for this mod/plugin.'))
      } else if (candidates.length === 1) {
        router.push(`/servers/${serverId}/files?path=${encodeURIComponent(candidates[0])}`)
      } else {
        // Simple prompt or navigate to file manager with search filter
        // For simplicity, we just take the first one or alert
        toast(t('api.mods.multiple_configs', 'Multiple configs found. Opening the first one...'), { icon: 'ℹ️' })
        router.push(`/servers/${serverId}/files?path=${encodeURIComponent(candidates[0])}`)
      }
    } catch (e: any) {
      const msg = e.message || t('common.error')
      toast.error(msg.startsWith('i18n:') ? t(msg.slice(5)) : msg)
    }
  }

  if (!canRead) {
    return (
      <AppLayout title={pageTitle}>
        <div className="p-4 lg:p-8 space-y-6 max-w-5xl mx-auto">
          <BackButton serverId={serverId} />
          <div className="flex items-center gap-4">
            <h2 className="text-2xl font-black text-gray-800 dark:text-white">{t('nav.mods', 'Mods / Plugins')}</h2>
          </div>
          <div className="card-puffy p-12 text-center text-gray-500 font-bold">{t('common.access_denied')}</div>
        </div>
      </AppLayout>
    )
  }

  return (
    <AppLayout title={pageTitle}>
      <div className="p-4 lg:p-8 space-y-6 max-w-5xl mx-auto">
        <BackButton serverId={serverId} />
        
        <div className="flex flex-col lg:flex-row lg:items-center justify-between">
          <div className="flex items-center gap-4">
            <h2 className="text-2xl font-black text-gray-800 dark:text-white flex items-center gap-2">
              <Package className="text-pink-400" />
              {t('nav.mods', 'Mods / Plugins')}
            </h2>
          </div>
          <div className="flex flex-wrap items-center gap-2 mt-4 lg:mt-0">
            <input type="file" ref={fileInputRef} onChange={handleFileUpload} className="hidden" accept=".jar" multiple />
            <button
              onClick={checkUpdates}
              disabled={checkingUpdates}
              className="btn-puffy px-4 py-2 flex items-center gap-2 text-sm font-bold text-gray-700 bg-gray-100"
            >
              <RefreshCw size={16} className={checkingUpdates ? 'animate-spin' : ''} />
              {t('common.check_update', 'Check Updates')}
            </button>
            {canWrite && !uploading && (
              <button
                onClick={() => fileInputRef.current?.click()}
                className="btn-puffy px-4 py-2 flex items-center gap-2 text-sm font-black text-gray-700"
              >
                <Upload size={16} />
                {t('common.upload')} (.jar)
              </button>
            )}
            <button
              onClick={() => setSearchOpen(true)}
              className="btn-puffy px-4 py-2 flex items-center gap-2 text-sm font-black text-gray-700 bg-gradient-to-r from-blue-100 to-blue-200"
            >
              <Search size={16} />
              {t('common.search', 'Search & Install')}
            </button>
          </div>
        </div>

        {(activeTasks.length > 0 || uploadProgress !== null) && (
          <div className="space-y-2">
            {uploadProgress !== null && (
              <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} className="card-puffy p-3 bg-gradient-to-r from-green-50 to-emerald-50 dark:from-green-900/10 dark:to-emerald-900/10 flex items-center gap-4">
                <LoadingSpinner sizeClass="w-5 h-5 text-green-500 flex-shrink-0" />
                <div className="flex-1 min-w-0 flex flex-col gap-1.5">
                  <div className="flex items-center justify-between">
                    <div className="font-bold text-sm text-gray-800 dark:text-gray-200 truncate pr-2">
                      {t('api.mods.uploading', 'Uploading')}: {uploadFilename}
                    </div>
                    <div className="text-xs font-black text-gray-500 flex-shrink-0">{uploadProgress}%</div>
                  </div>
                  <div className="w-full bg-gray-200 dark:bg-gray-700 rounded-full h-1.5 overflow-hidden">
                    <div className="bg-green-500 h-1.5 rounded-full transition-all duration-300" style={{ width: `${uploadProgress}%` }}></div>
                  </div>
                </div>
              </motion.div>
            )}
            {activeTasks.map(task => (
              <motion.div key={task.id} initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} className="card-puffy p-3 bg-gradient-to-r from-blue-50 to-purple-50 dark:from-blue-900/10 dark:to-purple-900/10 flex items-center gap-4">
                <LoadingSpinner sizeClass="w-5 h-5 text-blue-500 flex-shrink-0" />
                <div className="flex-1 min-w-0 flex flex-col gap-1.5">
                  <div className="flex items-center justify-between">
                    <div className="font-bold text-sm text-gray-800 dark:text-gray-200 truncate pr-2">
                      {task.label}
                    </div>
                    <div className="text-xs font-black text-gray-500 flex-shrink-0">{task.progress}%</div>
                  </div>
                  <div className="w-full bg-gray-200 dark:bg-gray-700 rounded-full h-1.5 overflow-hidden">
                    <div className="bg-blue-600 h-1.5 rounded-full transition-all duration-300" style={{ width: `${task.progress}%` }}></div>
                  </div>
                  {task.detail && <div className="text-[11px] text-gray-500 font-bold truncate">{task.detail}</div>}
                </div>
              </motion.div>
            ))}
          </div>
        )}

        {selectedMods.size > 0 && (
          <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} className="p-3 bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800 rounded-xl flex flex-col lg:flex-row lg:items-center justify-between">
            <div className="font-bold text-blue-800 dark:text-blue-200">{t('api.mods.items_selected', { count: selectedMods.size })}</div>
            <div className="flex flex-wrap items-center gap-2 mt-2 lg:mt-0">
              <button onClick={bulkUpdate} className="px-3 py-1 bg-white dark:bg-black/40 text-blue-700 font-bold rounded-lg hover:bg-blue-100 transition-colors flex items-center gap-1"><DownloadCloud size={16}/> {t('api.mods.update_btn', 'Update')}</button>
              {canWrite && <button onClick={() => bulkAction('enable')} className="px-3 py-1 bg-white dark:bg-black/40 text-green-700 font-bold rounded-lg hover:bg-green-100 transition-colors">{t('api.mods.enable_btn', 'Enable')}</button>}
              {canWrite && <button onClick={() => bulkAction('disable')} className="px-3 py-1 bg-white dark:bg-black/40 text-yellow-700 font-bold rounded-lg hover:bg-yellow-100 transition-colors">{t('api.mods.disable_btn', 'Disable')}</button>}
              {canDelete && <button onClick={() => bulkAction('delete')} className="px-3 py-1 bg-white dark:bg-black/40 text-red-700 font-bold rounded-lg hover:bg-red-100 transition-colors">{t('api.mods.delete_btn', 'Delete')}</button>}
            </div>
          </motion.div>
        )}

        <div className="card-puffy overflow-hidden">
          {loading ? (
            <div className="p-12"><LoadingSpinner /></div>
          ) : mods.length === 0 ? (
            <div className="p-12 text-center text-gray-500 font-bold">
              {t('common.empty', 'Empty')}
            </div>
          ) : (
            <div>
              <div className="p-3 bg-gray-50 dark:bg-black/20 border-b flex items-center gap-4 text-sm font-bold text-gray-500">
                <button onClick={toggleAll} className="text-gray-400 hover:text-gray-600">
                  {selectedMods.size === mods.length ? <CheckSquare size={18} /> : <Square size={18} />}
                </button>
                <div className="flex-1">{t('api.mods.th_filename', 'Filename')}</div>
                <div className="w-32 hidden md:block">{t('api.mods.th_status', 'Status')}</div>
                <div className="w-24 text-right hidden md:block">{t('api.mods.th_actions', 'Actions')}</div>
              </div>
              <div className="divide-y divide-pastel-blue/20 dark:divide-dream-border">
                {mods.map((mod) => {
                  const selected = selectedMods.has(mod.filename)
                  const upd = updates[mod.filename]
                  
                  return (
                    <div key={mod.filename} className={`p-3 md:p-4 flex flex-col md:flex-row md:items-center gap-3 md:gap-4 transition-colors ${selected ? 'bg-blue-50/50 dark:bg-blue-900/10' : 'hover:bg-pastel-blue/5 dark:hover:bg-white/5'}`}>
                      <div className="flex items-center gap-3 flex-1 min-w-0">
                        <button onClick={() => toggleSelection(mod.filename)} className={`text-gray-400 hover:text-gray-600 ${selected ? 'text-blue-500' : ''}`}>
                          {selected ? <CheckSquare size={18} /> : <Square size={18} />}
                        </button>
                        
                        <div className={`w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0 ${mod.status === 'enabled' ? 'bg-green-100 text-green-600' : mod.status === 'old' ? 'bg-orange-100 text-orange-600' : 'bg-gray-100 text-gray-400'}`}>
                          {mod.status === 'old' ? <FileArchive size={20} /> : <Package size={20} />}
                        </div>
                        
                        <div className="flex-1 min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <h3 className="font-bold text-gray-800 dark:text-gray-200 truncate max-w-full" title={mod.filename}>{mod.filename}</h3>
                            {upd?.status === 'update_available' && (
                              <span className="px-2 py-0.5 rounded-full bg-pink-100 text-pink-700 text-xs font-bold whitespace-nowrap">{t('api.mods.badge_update', { version: upd.version })}</span>
                            )}
                            {upd?.status === 'latest' && (
                              <span className="px-2 py-0.5 rounded-full bg-blue-100 text-blue-700 text-xs font-bold whitespace-nowrap">{t('api.mods.badge_latest', 'Latest')}</span>
                            )}
                          </div>
                          <div className="text-xs font-bold text-gray-500 flex gap-2">
                            <span>{formatBytes(mod.size)}</span>
                            <span>•</span>
                            <span className={
                              mod.status === 'enabled' ? 'text-green-500' :
                              mod.status === 'disabled' ? 'text-yellow-500' : 'text-gray-400'
                            }>
                              {mod.status.toUpperCase()}
                            </span>
                          </div>
                        </div>
                      </div>
                      
                      <div className="flex items-center gap-1 w-full md:w-auto justify-end flex-shrink-0 border-t md:border-t-0 border-gray-100 dark:border-gray-800 pt-2 md:pt-0">
                        {upd?.status === 'update_available' && canWrite && (
                          <button onClick={() => performSingleUpdate(mod.filename)} className="p-2 rounded-xl text-pink-600 hover:bg-pink-100 transition-colors" title="Update">
                            <DownloadCloud size={18} />
                          </button>
                        )}
                        {mod.status === 'old' && canWrite && (
                          <button onClick={() => rollbackMod(mod.filename)} className="p-2 rounded-xl text-orange-600 hover:bg-orange-100 transition-colors" title="Rollback / Restore">
                            <RotateCcw size={18} />
                          </button>
                        )}
                        <button onClick={() => openConfig(mod.filename)} className="p-2 rounded-xl text-blue-500 hover:bg-blue-50 transition-colors" title="Config">
                          <FileCode size={18} />
                        </button>
                        {canWrite && (mod.status === 'enabled' || mod.status === 'disabled') && (
                          <button onClick={() => bulkAction(mod.status === 'enabled' ? 'disable' : 'enable', [mod.filename])} className={`p-2 rounded-xl transition-colors ${mod.status === 'enabled' ? 'text-green-600 hover:bg-green-100' : 'text-yellow-600 hover:bg-yellow-100'}`} title={mod.status === 'enabled' ? 'Disable' : 'Enable'}>
                            {mod.status === 'enabled' ? <PowerOff size={18} /> : <Power size={18} />}
                          </button>
                        )}
                        {canDelete && (
                          <button onClick={() => bulkAction('delete', [mod.filename])} className="p-2 rounded-xl text-red-500 hover:bg-red-50 transition-colors" title="Delete">
                            <Trash2 size={18} />
                          </button>
                        )}
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          )}
        </div>
      </div>
      
      <AnimatePresence>
        {searchOpen && (
          <ModSearchModal
            serverId={serverId}
            onClose={() => setSearchOpen(false)}
            onInstalled={() => {
              setSearchOpen(false)
              fetchMods()
            }}
          />
        )}
      </AnimatePresence>
    </AppLayout>
  )
}
