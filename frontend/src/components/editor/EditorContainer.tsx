'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Main Monaco code and configuration file editor container managing tabs, permissions, validation, and saving.
 * JA: タブ管理、書込権限ロック、構文検証、EOL 変換、および自動保存を統括する Monaco コードエディタコンテナ。
 */

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useRouter } from 'next/navigation'

import { useI18n } from '@/contexts/I18nContext'
import { useAutoSave } from '@/hooks/useAutoSave'
import { useEditorActions } from '@/hooks/useEditorActions'
import { useEditorState } from '@/hooks/useEditorState'
import { useFileTree } from '@/hooks/useFileTree'
import { useVisualViewport } from '@/hooks/useVisualViewport'
import { convertLineEndings, detectLineEnding, validateStructuredSyntax } from '@/lib/editorUtils'
import { logger } from '@/lib/logger'

import LoadingSpinner from '../LoadingSpinner'
import EditorModals from './EditorModals'
import EditorSidebar from './EditorSidebar'
import EditorStatusBar from './EditorStatusBar'
import EditorTabs from './EditorTabs'
import EditorToolbar from './EditorToolbar'
import { EditorBulkCloseModal, EditorEmptyState, EditorWorkspacePane } from './EditorWorkspacePane'

interface Props {
  serverId: string
  initialPath: string
  canWrite?: boolean
  isDark: boolean
  onToggleTheme: () => void
}

export default function EditorContainer({
  serverId,
  initialPath,
  canWrite = true,
  isDark,
  onToggleTheme,
}: Props) {
  const { t } = useI18n()
  const router = useRouter()

  const {
    tabs, activePath, activeTab,
    openFile, reloadFile, closeFile, closeOtherTabs, closeAllTabs,
    updateContent, markSaved, toggleReadOnly, isLoaded,
  } = useEditorState(serverId)

  const { tree, loading: treeLoading, loadRoot, toggleNode } = useFileTree(serverId)
  const viewportHeight = useVisualViewport()

  const [isSidebarOpen, setIsSidebarOpen] = useState(
    () => typeof window !== 'undefined' && window.innerWidth >= 1024,
  )
  const [isWrap, setIsWrap] = useState(false)
  const [showMinimap, setShowMinimap] = useState(true)
  const [showWhitespace, setShowWhitespace] = useState(false)
  const [isAutoSave, setIsAutoSave] = useState(false)
  const [showDiff, setShowDiff] = useState(false)
  const [isOpening, setIsOpening] = useState(false)
  const [bulkCloseTarget, setBulkCloseTarget] = useState<'others' | 'all' | null>(null)
  const editorRef = useRef<any>(null)

  const closeSidebarOnMobile = useCallback(() => {
    if (window.innerWidth < 768) setIsSidebarOpen(false)
  }, [])
  const navigateToFiles = useCallback(() => {
    router.push(`/servers/${serverId}/files`)
  }, [router, serverId])

  const actions = useEditorActions({
    serverId,
    canWrite,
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
      const exists = tabs.some((tab) => tab.path === initialPath)
      if (!exists) {
        setIsOpening(true)
        actions.handleOpenFile(initialPath, initialPath.split('/').pop() || initialPath).finally(() => {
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
        if (canWrite && activeTab && activeTab.isDirty && !activeTab.isReadOnly) {
          actions.handleSaveRequest(activeTab.path)
        }
      }
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [activeTab, actions, canWrite])

  useAutoSave(
    isAutoSave && canWrite,
    activeTab?.content || '',
    activeTab?.isDirty || false,
    async () => {
      if (canWrite && activeTab && !activeTab.isReadOnly) {
        try {
          await actions.performSave(activeTab.path, activeTab.content, activeTab.encoding)
        } catch (err) {
          logger.warn('[editor] autosave failed', { error: err instanceof Error ? err.message : String(err) })
        }
      }
    },
    3000,
  )

  const safeRunAction = useCallback((actionId: string) => {
    if (!editorRef.current) return
    try {
      const action = editorRef.current.getAction?.(actionId)
      if (!action) return
      const ret = action.run()
      if (ret && typeof (ret as any).then === 'function') {
        ;(ret as Promise<unknown>).catch(() => {})
      }
    } catch { /* ignore safely */ }
  }, [])

  const effectiveReadOnly = !canWrite || Boolean(activeTab?.isReadOnly)
  const eol = useMemo(() => detectLineEnding(activeTab?.content || ''), [activeTab?.content])
  const syntaxValidation = useMemo(
    () => (activeTab ? validateStructuredSyntax(activeTab.path, activeTab.content) : { valid: true, error: null }),
    [activeTab],
  )

  const handleToggleEol = () => {
    if (!activeTab || effectiveReadOnly) return
    const nextTarget: 'LF' | 'CRLF' = eol === 'CRLF' ? 'LF' : 'CRLF'
    updateContent(activeTab.path, convertLineEndings(activeTab.content, nextTarget))
  }

  const requestBulkClose = (mode: 'others' | 'all') => {
    const hasDirtyVictim = mode === 'all'
      ? tabs.some((tab) => tab.isDirty)
      : tabs.some((tab) => tab.path !== activePath && tab.isDirty)
    if (hasDirtyVictim) {
      setBulkCloseTarget(mode)
      return
    }
    if (mode === 'all') closeAllTabs()
    else if (activePath) closeOtherTabs(activePath)
  }

  if (!isLoaded || isOpening) return <LoadingSpinner fullPage />

  return (
    <div
      className="flex w-full overflow-hidden bg-gray-50 dark:bg-dream-bg"
      style={{ height: viewportHeight > 0 ? `${viewportHeight}px` : '100dvh' }}
    >
      <EditorSidebar
        isOpen={isSidebarOpen}
        onClose={() => setIsSidebarOpen(false)}
        tree={tree}
        loading={treeLoading}
        onToggleNode={toggleNode}
        onOpenFile={actions.handleOpenFile}
        activePath={activePath}
        onExit={actions.handleExitRequest}
      />

      <div className="relative flex h-full min-w-0 flex-1 flex-col">
        <EditorTabs
          tabs={tabs}
          activePath={activePath}
          onSelect={(path) => {
            const tab = tabs.find((item) => item.path === path)
            if (tab) openFile(tab.path, tab.name, tab.content, !canWrite || tab.isReadOnly)
          }}
          onCloseRequest={actions.handleCloseRequest}
          onCloseOthers={() => requestBulkClose('others')}
          onCloseAll={() => requestBulkClose('all')}
          onExit={actions.handleExitRequest}
          onToggleSidebar={() => setIsSidebarOpen((v) => !v)}
          onToggleTheme={onToggleTheme}
          isDark={isDark}
        />

        {activeTab ? (
          <>
            <EditorToolbar
              canWrite={canWrite}
              isDirty={activeTab.isDirty}
              isSaving={actions.isSaving}
              isAutoSave={isAutoSave}
              isWrap={isWrap}
              isReadOnly={effectiveReadOnly}
              showMinimap={showMinimap}
              showWhitespace={showWhitespace}
              eol={eol}
              syntaxError={syntaxValidation.error}
              onSave={() => actions.handleSaveRequest(activeTab.path)}
              onUndo={() => safeRunAction('undo')}
              onRedo={() => safeRunAction('redo')}
              onToggleWrap={() => setIsWrap((v) => !v)}
              onToggleAutoSave={() => canWrite && setIsAutoSave((v) => !v)}
              onToggleMinimap={() => setShowMinimap((v) => !v)}
              onToggleWhitespace={() => setShowWhitespace((v) => !v)}
              onToggleEol={handleToggleEol}
              onFormat={() => safeRunAction('editor.action.formatDocument')}
              onSearch={() => safeRunAction('actions.find')}
              onGotoLine={() => safeRunAction('editor.action.gotoLine')}
              onToggleReadOnly={() => canWrite && toggleReadOnly(activeTab.path)}
            />

            <EditorWorkspacePane
              path={activeTab.path}
              content={activeTab.content}
              originalContent={activeTab.originalContent}
              isDark={isDark}
              isWrap={isWrap}
              isReadOnly={effectiveReadOnly}
              isDirty={activeTab.isDirty}
              showDiff={showDiff}
              showMinimap={showMinimap}
              showWhitespace={showWhitespace}
              diffLabel={t('editor.diff')}
              backLabel={t('common.back')}
              onChange={(val) => updateContent(activeTab.path, val || '')}
              onMount={(editor) => { editorRef.current = editor }}
              onShowDiff={() => setShowDiff(true)}
              onHideDiff={() => setShowDiff(false)}
            />

            <EditorStatusBar
              content={activeTab.content}
              isAutoSave={isAutoSave && canWrite}
              isDirty={activeTab.isDirty}
              isSaving={actions.isSaving}
              encoding={activeTab.encoding || 'utf-8'}
              syntaxError={syntaxValidation.error}
              onEncodingChange={actions.handleEncodingChange}
              onToggleEol={handleToggleEol}
            />
          </>
        ) : (
          <EditorEmptyState
            logoAlt={t('common.logo_alt')}
            emptyMessage={t('editor.file_not_found')}
            backLabel={t('common.back')}
            onBack={actions.handleExitRequest}
          />
        )}
      </div>

      <EditorModals
        tabs={tabs}
        activeTab={activeTab}
        showBackupModal={actions.showBackupModal}
        pendingSavePath={actions.pendingSavePath}
        onConfirmBackupAndSave={actions.handleConfirmBackupAndSave}
        onSkipBackupAndSave={actions.handleSkipBackupAndSave}
        onCloseBackupModal={() => { actions.setShowBackupModal(false); actions.setPendingSavePath(null) }}
        encodingTarget={actions.encodingTarget}
        onConfirmEncodingConvert={actions.handleEncodingConvert}
        onCloseEncodingModal={() => actions.setEncodingTarget(null)}
        confirmTarget={actions.confirmTarget}
        onConfirmSaveAndClose={actions.handleConfirmSaveAndClose}
        onConfirmCloseWithoutSaving={actions.handleConfirmCloseWithoutSaving}
        onCancelUnsaved={() => actions.setConfirmTarget(null)}
      />

      <EditorBulkCloseModal
        open={Boolean(bulkCloseTarget)}
        title={t('editor.unsaved_confirm_title')}
        description={t('editor.close_dirty_tabs_confirm')}
        confirmLabel={t('editor.discard_and_close')}
        onCancel={() => setBulkCloseTarget(null)}
        onConfirm={() => { if (bulkCloseTarget === 'all') closeAllTabs(); else if (activePath) closeOtherTabs(activePath); setBulkCloseTarget(null) }}
      />
    </div>
  )
}
