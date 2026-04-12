import { useState, useEffect, useRef } from 'react'
import { useRouter } from 'next/navigation'
import { AnimatePresence } from 'framer-motion'
import { fileApi } from '@/lib/api'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { useEditorState } from '@/hooks/useEditorState'
import { useFileTree } from '@/hooks/useFileTree'
import { useAutoSave } from '@/hooks/useAutoSave'
import { useVisualViewport } from '@/hooks/useVisualViewport'

import EditorToolbar from './EditorToolbar'
import EditorSidebar from './EditorSidebar'
import EditorTabs from './EditorTabs'
import EditorStatusBar from './EditorStatusBar'
import MonacoEditorWrapper from './MonacoEditorWrapper'
import MonacoDiffWrapper from './MonacoDiffWrapper'
import BackupConfirmModal from './BackupConfirmModal'
import UnsavedConfirmModal from './UnsavedConfirmModal'
import LoadingSpinner from '../LoadingSpinner'

interface Props {
  serverId: string
  initialPath: string
  isDark: boolean
  onToggleTheme: () => void
}

export default function EditorContainer({ serverId, initialPath, isDark, onToggleTheme }: Props) {
  const { t } = useI18n()
  const router = useRouter()
  
  const {
    tabs, activePath, activeTab,
    openFile, closeFile, updateContent, markSaved, toggleReadOnly, isLoaded
  } = useEditorState(serverId)

  const { tree, loading: treeLoading, loadRoot, toggleNode } = useFileTree(serverId)
  const viewportHeight = useVisualViewport()

  const [isSidebarOpen, setIsSidebarOpen] = useState(false)
  const [isWrap, setIsWrap] = useState(false)
  const [isAutoSave, setIsAutoSave] = useState(false)
  const [isSaving, setIsSaving] = useState(false)
  const [showDiff, setShowDiff] = useState(false)
  const [showBackupModal, setShowBackupModal] = useState(false)
  const [pendingSavePath, setPendingSavePath] = useState<string | null>(null)
  
  // 未保存確認モーダルの対象 ('exit' = エディタ全体終了, string = 特定のファイルパス)
  const [confirmTarget, setConfirmTarget] = useState<string | 'exit' | null>(null)

  // ファイル読み込み中のちらつき防止用ステート
  const [isOpening, setIsOpening] = useState(false)

  const editorRef = useRef<any>(null)

  // [Fix①] Monaco Editor の非同期キャンセルエラーを握りつぶす
  useEffect(() => {
    const handleUnhandledRejection = (event: PromiseRejectionEvent) => {
      const reason = event.reason?.message || event.reason?.toString() || ''
      if (reason.includes('operation is manually canceled') || reason.includes('coerceError')) {
        event.preventDefault() // エラーを握りつぶす
      }
    }
    window.addEventListener('unhandledrejection', handleUnhandledRejection)
    return () => window.removeEventListener('unhandledrejection', handleUnhandledRejection)
  }, [])

  // 初期ロード
  useEffect(() => {
    loadRoot()
    if (initialPath && isLoaded) {
      // ドラフトに既に存在する場合は開かない
      const exists = tabs.some(t => t.path === initialPath)
      if (!exists) {
        setIsOpening(true)
        handleOpenFile(initialPath, initialPath.split('/').pop() || initialPath).finally(() => {
          setIsOpening(false)
        })
      }
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [serverId, initialPath, isLoaded])

  // キーボードショートカット (Ctrl+S)
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === 's') {
        e.preventDefault()
        if (activeTab && activeTab.isDirty && !activeTab.isReadOnly) {
          handleSaveRequest(activeTab.path)
        }
      }
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [activeTab])

  // オートセーブ
  useAutoSave(
    isAutoSave,
    activeTab?.content || '',
    activeTab?.isDirty || false,
    async () => {
      if (activeTab && !activeTab.isReadOnly) await performSave(activeTab.path, activeTab.content)
    },
    3000
  )

  const handleOpenFile = async (path: string, name: string) => {
    const tid = toast.loading(t('editor.loading'))
    try {
      const res = await fileApi.read(serverId, path)
      openFile(path, name, res.data.content)
      toast.dismiss(tid)
      if (window.innerWidth < 768) setIsSidebarOpen(false)
    } catch {
      toast.error(t('editor.file_not_found'), { id: tid })
    }
  }

  const handleSaveRequest = (path: string) => {
    performSave(path, tabs.find(t => t.path === path)?.content || '')
  }

  const performSave = async (path: string, content: string) => {
    setIsSaving(true)
    try {
      await fileApi.write(serverId, path, content)
      markSaved(path)
      toast.success(t('editor.saved'))
    } catch {
      toast.error(t('editor.save_error'))
    } finally {
      setIsSaving(false)
    }
  }

  const handleCloseRequest = (path: string) => {
    const tab = tabs.find(t => t.path === path)
    if (tab?.isDirty) {
      setConfirmTarget(path)
    } else {
      closeFile(path)
    }
  }

  const handleExitRequest = () => {
    const hasDirty = tabs.some(t => t.isDirty)
    if (hasDirty) {
      setConfirmTarget('exit')
    } else {
      router.push(`/servers/${serverId}/files`)
    }
  }

  const handleConfirmSaveAndClose = async () => {
    if (confirmTarget && confirmTarget !== 'exit') {
      const tab = tabs.find(t => t.path === confirmTarget)
      if (tab) {
        await performSave(tab.path, tab.content)
        closeFile(tab.path)
      }
    }
    setConfirmTarget(null)
  }

  const handleConfirmCloseWithoutSaving = () => {
    if (confirmTarget === 'exit') {
      // ドラフトを破棄して終了
      localStorage.removeItem(`sector-tail-draft-${serverId}`)
      router.push(`/servers/${serverId}/files`)
    } else if (confirmTarget) {
      closeFile(confirmTarget)
    }
    setConfirmTarget(null)
  }

  const handleFormat = () => {
    if (editorRef.current) {
      editorRef.current.getAction('editor.action.formatDocument').run()
    }
  }

  const handleSearch = () => {
    if (editorRef.current) {
      editorRef.current.getAction('actions.find').run()
    }
  }

  const handleGotoLine = () => {
    if (editorRef.current) {
      editorRef.current.getAction('editor.action.gotoLine').run()
    }
  }

  if (!isLoaded || isOpening) {
    return <LoadingSpinner fullPage />
  }

  return (
    <div 
      className="flex w-full bg-gray-50 dark:bg-dream-bg overflow-hidden"
      style={{ height: viewportHeight > 0 ? `${viewportHeight}px` : '100dvh' }}
    >
      
      <EditorSidebar
        isOpen={isSidebarOpen}
        onClose={() => setIsSidebarOpen(false)}
        tree={tree}
        loading={treeLoading}
        onToggleNode={toggleNode}
        onOpenFile={handleOpenFile}
        activePath={activePath}
        onExit={handleExitRequest}
      />

      <div className="flex-1 flex flex-col min-w-0 h-full relative">
        
        <EditorTabs
          tabs={tabs}
          activePath={activePath}
          onSelect={(path) => {
            const tab = tabs.find(t => t.path === path)
            if (tab) openFile(tab.path, tab.name, tab.content, tab.isReadOnly)
          }}
          onCloseRequest={handleCloseRequest}
          onToggleSidebar={() => setIsSidebarOpen(!isSidebarOpen)}
          onExit={handleExitRequest}
          onToggleTheme={onToggleTheme}
          isDark={isDark}
        />

        {activeTab ? (
          <>
            <EditorToolbar
              isDirty={activeTab.isDirty}
              isSaving={isSaving}
              isAutoSave={isAutoSave}
              isWrap={isWrap}
              isReadOnly={activeTab.isReadOnly}
              onSave={() => handleSaveRequest(activeTab.path)}
              onUndo={() => editorRef.current?.trigger('keyboard', 'undo', null)}
              onRedo={() => editorRef.current?.trigger('keyboard', 'redo', null)}
              onToggleWrap={() => setIsWrap(!isWrap)}
              onToggleAutoSave={() => setIsAutoSave(!isAutoSave)}
              onFormat={handleFormat}
              onSearch={handleSearch}
              onGotoLine={handleGotoLine}
              onToggleReadOnly={() => toggleReadOnly(activeTab.path)}
            />

            <div className="flex-1 relative min-h-0 p-2 sm:p-4">
              {showDiff ? (
                <MonacoDiffWrapper
                  path={activeTab.path}
                  original={activeTab.originalContent}
                  modified={activeTab.content}
                  isDark={isDark}
                />
              ) : (
                <MonacoEditorWrapper
                  path={activeTab.path}
                  content={activeTab.content}
                  isDark={isDark}
                  isWrap={isWrap}
                  isReadOnly={activeTab.isReadOnly}
                  onChange={(val) => updateContent(activeTab.path, val || '')}
                  onMount={(editor) => { editorRef.current = editor }}
                />
              )}
              
              {/* 差分トグルボタン (Floating) */}
              {activeTab.isDirty && !showDiff && (
                <button
                  onClick={() => setShowDiff(true)}
                  className="absolute bottom-6 right-6 px-4 py-2 rounded-full bg-pastel-blue text-blue-800 font-bold text-xs shadow-puffy hover:scale-105 transition-transform z-10"
                >
                  {t('editor.diff')}
                </button>
              )}
              {showDiff && (
                <button
                  onClick={() => setShowDiff(false)}
                  className="absolute bottom-6 right-6 px-4 py-2 rounded-full bg-gray-800 text-white font-bold text-xs shadow-puffy hover:scale-105 transition-transform z-10"
                >
                  {t('common.back')}
                </button>
              )}
            </div>

            <EditorStatusBar
              content={activeTab.content}
              isAutoSave={isAutoSave}
              isDirty={activeTab.isDirty}
              isSaving={isSaving}
            />
          </>
        ) : (
          <div className="flex-1 flex flex-col items-center justify-center text-gray-400">
            <div className="text-6xl mb-4 opacity-20">🌿</div>
            <p className="font-bold">{t('editor.file_not_found')}</p>
            <button onClick={handleExitRequest} className="mt-4 px-4 py-2 rounded-xl border-2 border-pastel-blue/30 hover:bg-pastel-blue/10 transition-colors text-sm font-bold">
              {t('common.back')}
            </button>
          </div>
        )}
      </div>

      <AnimatePresence>
        {showBackupModal && pendingSavePath && (
          <BackupConfirmModal
            path={pendingSavePath}
            onConfirm={() => {
              setShowBackupModal(false)
              performSave(pendingSavePath, tabs.find(t => t.path === pendingSavePath)?.content || '')
            }}
            onSkip={() => {
              setShowBackupModal(false)
              performSave(pendingSavePath, tabs.find(t => t.path === pendingSavePath)?.content || '')
            }}
            onClose={() => setShowBackupModal(false)}
          />
        )}
        
        {confirmTarget && (
          <UnsavedConfirmModal
            fileName={confirmTarget === 'exit' ? null : tabs.find(t => t.path === confirmTarget)?.name}
            onSaveAndClose={confirmTarget === 'exit' ? undefined : handleConfirmSaveAndClose}
            onCloseWithoutSaving={handleConfirmCloseWithoutSaving}
            onCancel={() => setConfirmTarget(null)}
          />
        )}
      </AnimatePresence>

    </div>
  )
}
