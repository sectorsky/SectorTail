'use client'

/**
 * EN: Main Monaco code and configuration file editor container managing tabs, dirty states, and saving.
 * JA: タブ管理、未保存状態追跡、自動保存を統括する Monaco コード・設定ファイルエディタコンテナ。
 */
import { useState, useEffect, useRef, useCallback } from 'react'
import { useRouter } from 'next/navigation'
import { logger } from '@/lib/logger'
import { useI18n } from '@/contexts/I18nContext'
import { useEditorState } from '@/hooks/useEditorState'
import { useEditorActions } from '@/hooks/useEditorActions'
import { useFileTree } from '@/hooks/useFileTree'
import { useAutoSave } from '@/hooks/useAutoSave'
import { useVisualViewport } from '@/hooks/useVisualViewport'

import EditorToolbar from './EditorToolbar'
import EditorSidebar from './EditorSidebar'
import EditorTabs from './EditorTabs'
import EditorStatusBar from './EditorStatusBar'
import MonacoEditorWrapper from './MonacoEditorWrapper'
import MonacoDiffWrapper from './MonacoDiffWrapper'
import EditorModals from './EditorModals'
import LoadingSpinner from '../LoadingSpinner'

/**
 * EN: Props for EditorContainer component.
 * JA: EditorContainer コンポーネントのプロパティ定義。
 */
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
    openFile, reloadFile, closeFile, updateContent, markSaved, toggleReadOnly, isLoaded
  } = useEditorState(serverId)

  const { tree, loading: treeLoading, loadRoot, toggleNode } = useFileTree(serverId)
  const viewportHeight = useVisualViewport()

  const [isSidebarOpen, setIsSidebarOpen] = useState(false)
  const [isWrap, setIsWrap] = useState(false)
  const [isAutoSave, setIsAutoSave] = useState(false)
  const [showDiff, setShowDiff] = useState(false)
  const [isOpening, setIsOpening] = useState(false)
  const editorRef = useRef<any>(null)

  const closeSidebarOnMobile = useCallback(() => {
    if (window.innerWidth < 768) setIsSidebarOpen(false)
  }, [])
  const navigateToFiles = useCallback(() => {
    router.push(`/servers/${serverId}/files`)
  }, [router, serverId])

  const {
    isSaving,
    showBackupModal,
    setShowBackupModal,
    pendingSavePath,
    setPendingSavePath,
    encodingTarget,
    setEncodingTarget,
    confirmTarget,
    setConfirmTarget,
    handleOpenFile,
    performSave,
    handleSaveRequest,
    handleConfirmBackupAndSave,
    handleSkipBackupAndSave,
    handleEncodingChange,
    handleEncodingConvert,
    handleCloseRequest,
    handleExitRequest,
    handleConfirmSaveAndClose,
    handleConfirmCloseWithoutSaving,
  } = useEditorActions({
    serverId,
    tabs,
    activeTab,
    openFile,
    reloadFile,
    closeFile,
    markSaved,
    onMobileOpen: closeSidebarOnMobile,
    onExitNavigate: navigateToFiles,
    t,
  })

  useEffect(() => {
    loadRoot()
    if (initialPath && isLoaded) {
      const exists = tabs.some(tab => tab.path === initialPath)
      if (!exists) {
        setIsOpening(true)
        handleOpenFile(initialPath, initialPath.split('/').pop() || initialPath).finally(() => {
          setIsOpening(false)
        })
      }
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [serverId, initialPath, isLoaded])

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
  }, [activeTab, handleSaveRequest])

  useAutoSave(
    isAutoSave,
    activeTab?.content || '',
    activeTab?.isDirty || false,
    async () => {
      if (activeTab && !activeTab.isReadOnly) {
        try {
          await performSave(activeTab.path, activeTab.content, activeTab.encoding)
        } catch (err) {
          logger.warn('[editor] autosave failed', { error: err instanceof Error ? err.message : String(err) })
        }
      }
    },
    3000
  )

  const safeRunAction = useCallback((actionId: string) => {
    if (!editorRef.current) return
    try {
      const action = editorRef.current.getAction?.(actionId)
      if (!action) return
      const ret = action.run()
      if (ret && typeof (ret as any).then === 'function') {
        ;(ret as Promise<unknown>).catch((err) => {
          logger.debug('[editor] action canceled', { actionId, error: err instanceof Error ? err.message : String(err) })
        })
      }
    } catch (err) {
      logger.debug('[editor] action threw', { actionId, error: err instanceof Error ? err.message : String(err) })
    }
  }, [])

  if (!isLoaded || isOpening) return <LoadingSpinner fullPage />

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
            const tab = tabs.find(item => item.path === path)
            if (tab) openFile(tab.path, tab.name, tab.content, tab.isReadOnly)
          }}
          onCloseRequest={handleCloseRequest}
          onExit={handleExitRequest}
          onToggleSidebar={() => setIsSidebarOpen(!isSidebarOpen)}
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
              onUndo={() => {
                try { editorRef.current?.trigger('keyboard', 'undo', null) } catch (err) {
                  logger.debug('[editor] undo trigger threw', { error: err instanceof Error ? err.message : String(err) })
                }
              }}
              onRedo={() => {
                try { editorRef.current?.trigger('keyboard', 'redo', null) } catch (err) {
                  logger.debug('[editor] redo trigger threw', { error: err instanceof Error ? err.message : String(err) })
                }
              }}
              onToggleWrap={() => setIsWrap(!isWrap)}
              onToggleAutoSave={() => setIsAutoSave(!isAutoSave)}
              onFormat={() => safeRunAction('editor.action.formatDocument')}
              onSearch={() => safeRunAction('actions.find')}
              onGotoLine={() => safeRunAction('editor.action.gotoLine')}
              onToggleReadOnly={() => toggleReadOnly(activeTab.path)}
            />

            <div className="flex-1 relative min-h-0 p-2 sm:p-4">
              {showDiff ? (
                <MonacoDiffWrapper path={activeTab.path} original={activeTab.originalContent} modified={activeTab.content} isDark={isDark} />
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
              encoding={activeTab.encoding || 'utf-8'}
              onEncodingChange={handleEncodingChange}
            />
          </>
        ) : (
          <div className="flex-1 flex flex-col items-center justify-center text-gray-400">
            <img src="/images/logo.svg" alt={t('common.logo_alt')} className="mb-4 h-16 w-16 opacity-20" />
            <p className="font-bold">{t('editor.file_not_found')}</p>
            <button onClick={handleExitRequest} className="mt-4 px-4 py-2 rounded-xl border-2 border-pastel-blue/30 hover:bg-pastel-blue/10 transition-colors text-sm font-bold">
              {t('common.back')}
            </button>
          </div>
        )}
      </div>

      <EditorModals
        tabs={tabs}
        activeTab={activeTab}
        showBackupModal={showBackupModal}
        pendingSavePath={pendingSavePath}
        onConfirmBackupAndSave={handleConfirmBackupAndSave}
        onSkipBackupAndSave={handleSkipBackupAndSave}
        onCloseBackupModal={() => { setShowBackupModal(false); setPendingSavePath(null) }}
        encodingTarget={encodingTarget}
        onConfirmEncodingConvert={handleEncodingConvert}
        onCloseEncodingModal={() => setEncodingTarget(null)}
        confirmTarget={confirmTarget}
        onConfirmSaveAndClose={handleConfirmSaveAndClose}
        onConfirmCloseWithoutSaving={handleConfirmCloseWithoutSaving}
        onCancelUnsaved={() => setConfirmTarget(null)}
      />
    </div>
  )
}
