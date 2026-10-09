'use client'

import { useState, useCallback, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Search, X, Download, Package, CheckSquare, Square } from 'lucide-react'
import toast from 'react-hot-toast'
import Cookies from 'js-cookie'
import { getApiBase } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import LoadingSpinner from '@/components/LoadingSpinner'

interface ModSearchModalProps {
  serverId: string
  onClose: () => void
  onInstalled: () => void
}

export default function ModSearchModal({ serverId, onClose, onInstalled }: ModSearchModalProps) {
  const { t } = useI18n()
  const [provider, setProvider] = useState<'modrinth' | 'curseforge'>('modrinth')
  const [projectType, setProjectType] = useState<'auto' | 'modpack'>('auto')
  const [query, setQuery] = useState('')
  const [hits, setHits] = useState<any[]>([])
  const [loading, setLoading] = useState(false)
  const [loadingMore, setLoadingMore] = useState(false)
  const [totalHits, setTotalHits] = useState(0)
  const [offset, setOffset] = useState(0)
  
  const [sort, setSort] = useState('relevance')
  const [category, setCategory] = useState('')
  const [envClient, setEnvClient] = useState('')
  const [envServer, setEnvServer] = useState('')
  const [version, setVersion] = useState('')

  const [selectedModId, setSelectedModId] = useState<string | null>(null)
  
  const [modDetails, setModDetails] = useState<any>(null)
  const [detailsLoading, setDetailsLoading] = useState(false)
  
  const [confirmVersion, setConfirmVersion] = useState<any>(null)
  const [installing, setInstalling] = useState(false)
  const [resolvedDeps, setResolvedDeps] = useState<any[]>([])
  const [resolvingDeps, setResolvingDeps] = useState(false)
  const [depSelection, setDepSelection] = useState<Record<string, boolean>>({})
  
  const search = useCallback(async (isLoadMore = false) => {
    if (!query.trim()) return
    const currentOffset = isLoadMore ? offset + 50 : 0
    if (!isLoadMore) {
      setLoading(true)
      setHits([])
      setOffset(0)
    } else {
      setLoadingMore(true)
    }
    try {
      const url = new URL(`${getApiBase()}/api/servers/${serverId}/mods/search`)
      url.searchParams.set('query', query)
      url.searchParams.set('provider', provider)
      url.searchParams.set('offset', currentOffset.toString())
      if (projectType !== 'auto') {
        url.searchParams.set('project_type', projectType)
      }
      if (sort) url.searchParams.set('sort', sort)
      if (category) url.searchParams.set('category', category)
      if (envClient) url.searchParams.set('env_client', envClient)
      if (envServer) url.searchParams.set('env_server', envServer)
      if (version) url.searchParams.set('version', version)

      const res = await fetch(url.toString(), {
        headers: { Authorization: `Bearer ${Cookies.get('token')}` }
      })
      if (!res.ok) {
        let msg = 'Search failed'
        try {
          const errData = await res.json()
          if (errData.detail) msg = errData.detail
        } catch (err) {}
        throw new Error(msg)
      }
      const data = await res.json()
      if (isLoadMore) {
        setHits(prev => [...prev, ...(data.hits || [])])
      } else {
        setHits(data.hits || [])
      }
      setTotalHits(data.total || 0)
      setOffset(currentOffset)
    } catch (e: any) {
      const msg = e.message || t('common.error')
      toast.error(msg.startsWith('i18n:') ? t(msg.slice(5)) : msg)
    } finally {
      setLoading(false)
      setLoadingMore(false)
    }
  }, [query, provider, projectType, sort, category, envClient, envServer, version, offset, serverId, t])
  
  const fetchDetails = async (id: string) => {
    setDetailsLoading(true)
    setSelectedModId(id)
    try {
      const res = await fetch(`${getApiBase()}/api/servers/${serverId}/mods/search/${provider}/${id}`, {
        headers: { Authorization: `Bearer ${Cookies.get('token')}` }
      })
      if (!res.ok) {
        let msg = 'Failed to fetch details'
        try {
          const errData = await res.json()
          if (errData.detail) msg = errData.detail
        } catch (err) {}
        throw new Error(msg)
      }
      const data = await res.json()
      setModDetails(data)
    } catch (e: any) {
      const msg = e.message || t('common.error')
      toast.error(msg.startsWith('i18n:') ? t(msg.slice(5)) : msg)
      setSelectedModId(null)
    } finally {
      setDetailsLoading(false)
    }
  }

  const handleInstallClick = async (version: any) => {
    setConfirmVersion(version)
    setResolvedDeps([])
    setDepSelection({})
    
    if (projectType === 'modpack') return;

    if (version.dependencies && version.dependencies.length > 0 && provider === 'modrinth') {
      setResolvingDeps(true)
      try {
        const res = await fetch(`${getApiBase()}/api/servers/${serverId}/mods/resolve_dependencies`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${Cookies.get('token')}`
          },
          body: JSON.stringify({
            provider,
            dependencies: version.dependencies
          })
        })
        if (res.ok) {
          const data = await res.json()
          setResolvedDeps(data.resolved)
          
          const sel: Record<string, boolean> = {}
          data.resolved.forEach((d: any) => {
            sel[d.project_id || d.filename] = true // Default ON
          })
          setDepSelection(sel)
        }
      } catch (e) {
        // Silently fail dep resolution, user can still install main file
      } finally {
        setResolvingDeps(false)
      }
    }
  }

  const toggleDep = (key: string) => {
    setDepSelection(prev => ({ ...prev, [key]: !prev[key] }))
  }

  const confirmInstall = async () => {
    if (!confirmVersion || !confirmVersion.files || confirmVersion.files.length === 0) return
    const file = confirmVersion.files.find((f: any) => f.primary) || confirmVersion.files[0]
    
    setInstalling(true)
    try {
      if (projectType === 'modpack') {
        const res = await fetch(`${getApiBase()}/api/servers/${serverId}/mods/install_modpack`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${Cookies.get('token')}` },
          body: JSON.stringify({ file_url: file.url, filename: file.filename, provider: provider })
        })
        if (!res.ok) throw new Error('Failed to start modpack installation')
        toast.success(t('api.mods.modpack_started', 'Modpack installation task started'))
        onInstalled()
        return
      }

      // Install main mod
      const reqs = []
      reqs.push(fetch(`${getApiBase()}/api/servers/${serverId}/mods/install`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${Cookies.get('token')}` },
        body: JSON.stringify({ file_url: file.url, filename: file.filename, provider: provider })
      }))
      
      // Install selected deps
      for (const dep of resolvedDeps) {
        if (depSelection[dep.project_id || dep.filename]) {
          reqs.push(fetch(`${getApiBase()}/api/servers/${serverId}/mods/install`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${Cookies.get('token')}` },
            body: JSON.stringify({ file_url: dep.file_url, filename: dep.filename, provider: provider })
          }))
        }
      }
      
      await Promise.all(reqs)
      toast.success(t('api.mods.download_started', 'Download started'))
      window.dispatchEvent(new Event('task-started'))
      onInstalled()
    } catch (e: any) {
      const msg = e.message || t('common.error')
      toast.error(msg.startsWith('i18n:') ? t(msg.slice(5)) : msg)
    } finally {
      setInstalling(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4">
      <motion.div
        initial={{ scale: 0.9, y: 20, opacity: 0 }}
        animate={{ scale: 1, y: 0, opacity: 1 }}
        exit={{ scale: 0.9, y: 20, opacity: 0 }}
        transition={{ type: 'spring', damping: 25, stiffness: 300 }}
        className="card-puffy w-full max-w-4xl max-h-[90vh] flex flex-col bg-white dark:bg-dream-surface overflow-hidden"
      >
        <div className="flex items-center justify-between p-4 border-b border-pastel-blue/20 dark:border-dream-border">
          <h2 className="text-xl font-black text-gray-800 dark:text-gray-100 flex items-center gap-2">
            <Search className="text-blue-500" />
            {t('common.search', 'Search & Install')}
          </h2>
          <button onClick={onClose} className="p-2 rounded-full hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors">
            <X size={20} />
          </button>
        </div>
        
        {confirmVersion ? (
           <div className="p-6 space-y-4 flex-1 overflow-y-auto">
             <h3 className="text-xl font-black">{t('api.mods.confirm_install', 'Confirm Install')}</h3>
             <div className="p-4 bg-gray-50 dark:bg-black/20 rounded-xl border border-pastel-blue/30 dark:border-dream-border">
                <p className="font-bold">{modDetails?.title} - {confirmVersion.name}</p>
                
                {confirmVersion.dependencies && confirmVersion.dependencies.length > 0 && (
                   <div className="mt-4">
                     <p className="font-bold text-sm text-gray-800 dark:text-gray-200 mb-2">{t('api.mods.dependencies', 'Dependencies')}</p>
                     
                     {resolvingDeps ? (
                       <div className="flex items-center gap-2 text-sm text-gray-500">
                         <LoadingSpinner sizeClass="w-4 h-4" /> {t('api.mods.resolving_deps', 'Resolving dependencies...')}
                       </div>
                     ) : resolvedDeps.length > 0 ? (
                       <div className="space-y-2">
                         {resolvedDeps.map((dep: any, i: number) => {
                           const key = dep.project_id || dep.filename
                           const isRequired = dep.type === 'required'
                           const selected = depSelection[key]
                           
                           return (
                             <div key={i} className="flex items-center gap-2 text-sm">
                               <button onClick={() => toggleDep(key)} className={`p-1 rounded ${selected ? 'text-blue-500' : 'text-gray-400'}`}>
                                 {selected ? <CheckSquare size={18} /> : <Square size={18} />}
                               </button>
                               <span className={!selected && isRequired ? 'text-red-500 font-bold' : ''}>
                                 {dep.filename} ({dep.type})
                                 {!selected && isRequired && t('api.mods.warn_skipped_dep')}
                               </span>
                             </div>
                           )
                         })}
                       </div>
                     ) : (
                       <p className="text-sm text-gray-500">{t('api.mods.manual_deps')}</p>
                     )}
                   </div>
                )}
             </div>
             <div className="flex gap-2 justify-end">
               <button onClick={() => setConfirmVersion(null)} className="px-4 py-2 text-gray-500 font-bold hover:bg-gray-100 rounded-xl">{t('common.cancel', 'Cancel')}</button>
               <button onClick={confirmInstall} disabled={installing} className="btn-puffy px-4 py-2 flex items-center gap-2 font-bold text-gray-800">
                 {installing ? <LoadingSpinner sizeClass="w-4 h-4" /> : <Download size={18} />} {t('mods.install', 'Install')}
               </button>
             </div>
           </div>
        ) : (
        <div className="flex-1 overflow-hidden flex flex-col md:flex-row relative">
          <div className="w-full md:flex-1 flex flex-col h-full md:border-r border-pastel-blue/20 dark:border-dream-border overflow-y-auto p-4 space-y-4">
            <div className="flex flex-col gap-2">
              <div className="flex gap-2">
                <button
                  className={`flex-1 py-2 rounded-xl font-bold transition-colors ${provider === 'modrinth' ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-600'}`}
                  onClick={() => setProvider('modrinth')}
                >
                  Modrinth
                </button>
                <button
                  className={`flex-1 py-2 rounded-xl font-bold transition-colors ${provider === 'curseforge' ? 'bg-orange-100 text-orange-700' : 'bg-gray-100 text-gray-600'}`}
                  onClick={() => setProvider('curseforge')}
                >
                  CurseForge
                </button>
              </div>
              <div className="flex gap-2">
                <button
                  className={`flex-1 py-1 rounded-xl text-sm font-bold transition-colors ${projectType === 'auto' ? 'bg-blue-100 text-blue-700' : 'bg-gray-50 text-gray-500'}`}
                  onClick={() => setProjectType('auto')}
                >
                  {t('api.mods.toggle_mod', 'Mod / Plugin')}
                </button>
                <button
                  className={`flex-1 py-1 rounded-xl text-sm font-bold transition-colors ${projectType === 'modpack' ? 'bg-purple-100 text-purple-700' : 'bg-gray-50 text-gray-500'}`}
                  onClick={() => setProjectType('modpack')}
                >
                  {t('api.mods.toggle_modpack', 'Modpack')}
                </button>
              </div>
            </div>
            
            <form onSubmit={(e) => { e.preventDefault(); search(); }} className="flex flex-col gap-2">
              <div className="flex gap-2">
                <input
                  type="text"
                  value={query}
                  onChange={e => setQuery(e.target.value)}
                  placeholder={t('common.search', 'Search')}
                  className="flex-1 px-4 py-2 rounded-xl bg-gray-50 dark:bg-black/20 border border-gray-300 dark:border-gray-600 focus:outline-none focus:ring-2 focus:ring-blue-400 font-bold"
                />
                <button type="submit" className="btn-puffy px-4 py-2">
                  <Search size={20} />
                </button>
              </div>
              <div className="flex flex-wrap gap-2 mt-1">
                <select value={sort} onChange={e => setSort(e.target.value)} className="px-3 py-1.5 rounded-lg text-sm bg-gray-50 dark:bg-black/20 border border-gray-300 dark:border-gray-600 font-bold dark:text-gray-200">
                  <option value="relevance">{t('api.mods.sort_relevance', 'Relevance')}</option>
                  <option value="downloads">{t('api.mods.sort_downloads', 'Downloads')}</option>
                  <option value="updated">{t('api.mods.sort_updated', 'Updated')}</option>
                  <option value="newest">{t('api.mods.sort_newest', 'Newest')}</option>
                </select>
                <input type="text" value={version} onChange={e => setVersion(e.target.value)} placeholder={t('api.mods.filter_version', 'Version (e.g. 1.20.1)')} className="w-40 px-3 py-1.5 rounded-lg text-sm bg-gray-50 dark:bg-black/20 border border-gray-300 dark:border-gray-600 font-bold dark:text-gray-200" />
                {provider === 'modrinth' && (
                  <>
                    <select value={category} onChange={e => setCategory(e.target.value)} className="px-3 py-1.5 rounded-lg text-sm bg-gray-50 dark:bg-black/20 border border-gray-300 dark:border-gray-600 font-bold dark:text-gray-200 max-w-[140px]">
                      <option value="">{t('api.mods.all_categories', 'Category: All')}</option>
                      <option value="adventure">Adventure</option>
                      <option value="cursed">Cursed</option>
                      <option value="decoration">Decoration</option>
                      <option value="economy">Economy</option>
                      <option value="equipment">Equipment</option>
                      <option value="food">Food</option>
                      <option value="game-mechanics">Game Mechanics</option>
                      <option value="library">Library</option>
                      <option value="magic">Magic</option>
                      <option value="management">Management</option>
                      <option value="minigame">Minigame</option>
                      <option value="mobs">Mobs</option>
                      <option value="optimization">Optimization</option>
                      <option value="social">Social</option>
                      <option value="storage">Storage</option>
                      <option value="technology">Technology</option>
                      <option value="transportation">Transportation</option>
                      <option value="utility">Utility</option>
                      <option value="worldgen">World Gen</option>
                    </select>
                    <select value={envServer} onChange={e => setEnvServer(e.target.value)} className="px-3 py-1.5 rounded-lg text-sm bg-gray-50 dark:bg-black/20 border border-gray-300 dark:border-gray-600 font-bold dark:text-gray-200 max-w-[120px]">
                      <option value="">{t('api.mods.env_server', 'Server: Any')}</option>
                      <option value="required">{t('api.mods.env_required', 'Required')}</option>
                      <option value="optional">{t('api.mods.env_optional', 'Optional')}</option>
                      <option value="unsupported">{t('api.mods.env_unsupported', 'Unsupported')}</option>
                    </select>
                    <select value={envClient} onChange={e => setEnvClient(e.target.value)} className="px-3 py-1.5 rounded-lg text-sm bg-gray-50 dark:bg-black/20 border border-gray-300 dark:border-gray-600 font-bold dark:text-gray-200 max-w-[120px]">
                      <option value="">{t('api.mods.env_client', 'Client: Any')}</option>
                      <option value="required">{t('api.mods.env_required', 'Required')}</option>
                      <option value="optional">{t('api.mods.env_optional', 'Optional')}</option>
                      <option value="unsupported">{t('api.mods.env_unsupported', 'Unsupported')}</option>
                    </select>
                  </>
                )}
              </div>
            </form>
            
            {loading ? (
              <div className="p-8 flex justify-center"><LoadingSpinner /></div>
            ) : hits.length > 0 ? (
              <div className="space-y-3">
                {hits.map(h => (
                  <div key={h.id} onClick={() => fetchDetails(h.id)} className={`p-3 rounded-xl border cursor-pointer transition-colors ${selectedModId === h.id ? 'border-blue-500 bg-blue-50 dark:bg-blue-900/20' : 'border-pastel-blue/30 dark:border-dream-border hover:bg-gray-50 dark:hover:bg-white/5'}`}>
                    <div className="flex gap-3">
                      {h.icon_url ? (
                        <img src={h.icon_url} alt={h.title} className="w-12 h-12 rounded-lg object-cover" />
                      ) : (
                        <div className="w-12 h-12 rounded-lg bg-gray-200 dark:bg-gray-700 flex items-center justify-center">
                          <Package size={24} className="text-gray-400" />
                        </div>
                      )}
                      <div className="flex-1">
                        <h3 className="font-bold text-gray-800 dark:text-gray-200">{h.title}</h3>
                        <p className="text-xs text-gray-500 line-clamp-2">{h.description}</p>
                      </div>
                    </div>
                  </div>
                ))}
                {hits.length > 0 && hits.length < totalHits && (
                  <button onClick={() => search(true)} disabled={loadingMore} className="w-full py-3 rounded-xl font-bold bg-gray-50 dark:bg-black/20 hover:bg-gray-100 dark:hover:bg-white/5 border border-gray-200 dark:border-gray-800 transition-colors text-blue-500 flex justify-center items-center">
                    {loadingMore ? <LoadingSpinner sizeClass="w-5 h-5" /> : t('api.mods.load_more', 'Load More')}
                  </button>
                )}
              </div>
            ) : (
              <div className="p-8 text-center text-gray-500">
                {t('common.empty', 'No results')}
              </div>
            )}
          </div>
          
          {selectedModId && (
            <div className="w-full md:w-1/2 flex flex-col h-full overflow-y-auto bg-gray-50 dark:bg-black/20 p-4">
              {detailsLoading ? (
                <div className="h-full flex items-center justify-center"><LoadingSpinner /></div>
              ) : modDetails ? (
                <div className="space-y-4">
                  <div className="flex gap-4">
                    {modDetails.icon_url && <img src={modDetails.icon_url} className="w-16 h-16 rounded-xl" />}
                    <div>
                      <h2 className="text-2xl font-black">{modDetails.title}</h2>
                      <p className="text-sm text-gray-500">{t('api.mods.by_author', { author: modDetails.author })}</p>
                    </div>
                  </div>
                  
                  <div className="prose dark:prose-invert max-w-none text-sm bg-white dark:bg-dream-surface p-4 rounded-xl border border-pastel-blue/20 dark:border-dream-border max-h-48 overflow-y-auto" dangerouslySetInnerHTML={{ __html: provider === 'curseforge' ? modDetails.body : modDetails.description }} />
                  
                  <h3 className="font-bold border-b pb-2">{t('api.mods.compatible_versions', 'Compatible Versions')}</h3>
                  <div className="space-y-2">
                    {modDetails.versions.map((v: any) => (
                      <div key={v.id} className="p-3 bg-white dark:bg-dream-surface rounded-xl border flex justify-between items-center">
                        <div>
                          <p className="font-bold text-sm break-all">{v.name}</p>
                          <p className="text-xs text-gray-500">{new Date(v.date_published).toLocaleDateString()}</p>
                        </div>
                        <button
                          onClick={() => handleInstallClick(v)}
                          className="p-2 bg-blue-100 text-blue-700 hover:bg-blue-200 rounded-lg transition-colors flex-shrink-0 ml-2"
                        >
                          <Download size={18} />
                        </button>
                      </div>
                    ))}
                    {modDetails.versions.length === 0 && (
                      <div className="text-sm text-gray-500 py-4 text-center">{t('api.mods.no_compatible_versions')}</div>
                    )}
                  </div>
                </div>
              ) : null}
            </div>
          )}
        </div>
        )}
      </motion.div>
    </div>
  )
}
