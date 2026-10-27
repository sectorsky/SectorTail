import { useState, useEffect, useRef, useCallback } from 'react'
import { useRouter } from 'next/navigation'
import { AnimatePresence } from 'framer-motion'
import { fileApi } from '@/lib/api'
import { logger } from '@/lib/logger'
import { isMonacoCancelation } from '@/hooks/useMonacoTheme'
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
// [AUDIT-08] これまで未参照で画面に出なかったエンコーディング変換モーダルを接続
import EncodingConfirmModal from './EncodingConfirmModal'
import LoadingSpinner from '../LoadingSpinner'

interface Props {
  serverId: string
  initialPath: string
  isDark: boolean
  onToggleTheme: () => void
}

/**
 * 不具合 ③ (今回): Next.js 16.2.2 の DevTools が `unhandledrejection` を捕捉して
 *   `[object Object]` をそのまま表示する問題への対策。
 *
 *   旧仕様の問題点:
 *     - `event.reason?.message || event.reason?.toString() || ''` だけでは、
 *       Monaco / @monaco-editor/react が投げるプレーンオブジェクト
 *       (例: `{ name: 'Canceled', message: '' }`) を `String(reason)` した結果が
 *       `'[object Object]'` になり、`'operation is manually canceled'`
 *       や `'coerceError'` 判定にマッチせず、Next.js DevTools の
 *       `coerceError → onUnhandledRejection` に流れて
 *       Runtime Error として `[object Object]` が表示されていた。
 *     - JSON / YAML / TXT を開く・保存する・フォーマットする・閉じるの
 *       いずれも Promise を内部で発行するため、cancellation race で
 *       同種のエラーが頻発しやすい。
 *
 *   新仕様 (本修正):
 *     - reason の構造に依らず安全に文字列化する `safeStringify(reason)` を導入。
 *     - `name === 'Canceled' / 'AbortError' / 'CancellationError'`、
 *       メッセージに `canceled / cancelled / aborted / coerceError /
 *       ResolvedPath / dispose` を含む、もしくは
 *       reason 自体が `null/undefined/{}` (= 文字列化で `[object Object]` になる) の場合は
 *       無害なノイズとみなして握りつぶし、Next.js Runtime Error を抑止する。
 *     - それ以外は console.warn にロギングのみ行い (見えない問題化を防ぐ)、
 *       UI には controlled な toast / 空ステートで通知する。
 *     - `handleFormat / handleSearch / handleGotoLine` の `getAction(...).run()` も
 *       try-catch で包み、`Thenable` を `.catch(() => {})` で潰す。
 */
function safeStringify(reason: unknown): string {
  if (reason == null) return ''
  if (typeof reason === 'string') return reason
  if (reason instanceof Error) return `${reason.name}: ${reason.message}`
  // Plain object (Monaco の Canceled など) は name / message を見て、
  // それでも空ならフィールド名から推測。最後は JSON.stringify。
  try {
    const r = reason as Record<string, unknown>
    const name = typeof r.name === 'string' ? r.name : ''
    const message = typeof r.message === 'string' ? r.message : ''
    if (name || message) return `${name}${name && message ? ': ' : ''}${message}`
    const json = JSON.stringify(reason)
    if (json && json !== '{}') return json
  } catch {
    /* ignore */
  }
  return Object.prototype.toString.call(reason)
}

const NOISE_PATTERNS = [
  /\bcancelation\b/i,
  /\bcanceled\b/i,
  /\bcancelled\b/i,
  /\baborted\b/i,
  /\boperation is manually canceled\b/i,
  /\bcoerceError\b/,
  /\bResolvedPath\b/,
  /\bdispose\b/i,
  /\bModel is disposed\b/i,
]

const NOISE_NAMES = new Set([
  'Canceled',
  'CancellationError',
  'AbortError',
  'CodeExpectedError',  // monaco の internal error
])

function isMonacoNoise(reason: unknown, message: string): boolean {
  if (isMonacoCancelation(reason)) return true
  // 完全に空 / プレーンな {} は Monaco が投げる無名 Canceled object と見なす。
  if (reason == null) return true
  if (typeof reason === 'object' && reason !== null) {
    const r = reason as Record<string, unknown>
    if (typeof r.name === 'string' && NOISE_NAMES.has(r.name)) return true
    if (r.type === 'cancelation' || r.type === 'cancellation') return true
    if (r.msg === 'operation is manually canceled') return true
    // {} のように識別不能な object も握りつぶし対象 (Next.js が `[object Object]` 表示する元)
    const keys = Object.keys(r)
    if (keys.length === 0) return true
  }
  if (!message) return true
  if (message === '[object Object]') return true
  for (const pat of NOISE_PATTERNS) {
    if (pat.test(message)) return true
  }
  return false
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

  // [AUDIT-08] エンコーディング変換モーダルの表示状態と変換先
  const [encodingTarget, setEncodingTarget] = useState<string | null>(null)

  // 未保存確認モーダルの対象 ('exit' = エディタ全体終了, string = 特定のファイルパス)
  const [confirmTarget, setConfirmTarget] = useState<string | 'exit' | null>(null)

  // ファイル読み込み中のちらつき防止用ステート
  const [isOpening, setIsOpening] = useState(false)

  const editorRef = useRef<any>(null)

  // [Fix 不具合 ③]:
  //   Monaco / Next.js DevTools 起因の Unhandled Rejection を握りつぶし、
  //   `[object Object]` Runtime Error を表面化させない。
  useEffect(() => {
    const handleUnhandledRejection = (event: PromiseRejectionEvent) => {
      const reason = event.reason
      const message = safeStringify(reason)
      if (isMonacoNoise(reason, message)) {
        // Next.js DevTools の coerceError / onUnhandledRejection に
        // 渡らないように握りつぶす。
        event.preventDefault()
        event.stopImmediatePropagation()
        logger.debug('[editor] swallowed monaco rejection', { message })
        return
      }
      // それ以外の真に未捕捉な reject は logger.warn にロギングし、
      // ユーザーには控えめなトーストだけ出す (画面崩壊を避ける)。
      logger.warn('[editor] unhandled rejection', { message, reason: safeStringify(reason) })
      try {
        toast.error(t('editor.runtime_error_hint'), { id: 'editor-runtime-noise' })
      } catch {
        /* toast 初期化前は無視 */
      }
      // ここでは preventDefault しない: アプリ層の真のバグはちゃんと検知させる。
    }

    // 同期エラーも safety net で捕捉する (主に第三方ライブラリの失敗)
    const handleError = (event: ErrorEvent) => {
      const message = event.message || ''
      if (
        message === '[object Object]' ||
        /coerceError|ResolvedPath|monaco/i.test(message)
      ) {
        event.preventDefault()
        event.stopImmediatePropagation()
      }
    }

    window.addEventListener('unhandledrejection', handleUnhandledRejection, true)
    window.addEventListener('error', handleError, true)
    return () => {
      window.removeEventListener('unhandledrejection', handleUnhandledRejection, true)
      window.removeEventListener('error', handleError, true)
    }
  }, [t])

  // 初期ロード
  useEffect(() => {
    loadRoot()
    if (initialPath && isLoaded) {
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
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeTab])

  // オートセーブ
  useAutoSave(
    isAutoSave,
    activeTab?.content || '',
    activeTab?.isDirty || false,
    async () => {
      if (activeTab && !activeTab.isReadOnly) {
        try {
          await performSave(activeTab.path, activeTab.content)
        } catch (err) {
          // useAutoSave 内で onSave が rejected すると unhandledrejection に流れるので
          // ここで必ず捕捉して toast.error に変換する。
          logger.warn('[editor] autosave failed', { error: err instanceof Error ? err.message : String(err) })
        }
      }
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
    } catch (err) {
      logger.warn('[editor] open file failed', { error: err instanceof Error ? err.message : String(err) })
      toast.error(t('editor.file_not_found'), { id: tid })
    }
  }

  const handleSaveRequest = (path: string) => {
    const content = tabs.find(t => t.path === path)?.content || ''
    performSave(path, content).catch((err) => {
      logger.warn('[editor] save failed', { error: err instanceof Error ? err.message : String(err) })
    })
  }

  const performSave = async (path: string, content: string, encoding?: string) => {
    setIsSaving(true)
    try {
      await fileApi.write(serverId, path, content, encoding)
      markSaved(path)
      toast.success(t('editor.saved'))
    } catch (err) {
      logger.warn('[editor] write failed', { error: err instanceof Error ? err.message : String(err) })
      toast.error(t('editor.save_error'))
    } finally {
      setIsSaving(false)
    }
  }

  // [AUDIT-08] エンコーディング変換の確定。指定文字コードで保存する。
  // (コンテンツは既に UTF-8 文字列としてエディタに載っているため、
  //  保存時のエンコード指定だけで変換が成立する)
  const handleEncodingConvert = () => {
    if (!encodingTarget || !activeTab) {
      setEncodingTarget(null)
      return
    }
    const target = encodingTarget
    setEncodingTarget(null)
    performSave(activeTab.path, activeTab.content, target).catch((err) => {
      logger.warn('[editor] encoding-convert save failed', { error: err instanceof Error ? err.message : String(err) })
    })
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
        try {
          await performSave(tab.path, tab.content)
        } catch (err) {
          // 失敗しても次に進めない方がユーザーは混乱するため、saveエラー後も close は実行
          logger.warn('[editor] save-and-close failed', { error: err instanceof Error ? err.message : String(err) })
        }
        closeFile(tab.path)
      }
    }
    setConfirmTarget(null)
  }

  const handleConfirmCloseWithoutSaving = () => {
    if (confirmTarget === 'exit') {
      localStorage.removeItem(`sector-tail-draft-${serverId}`)
      router.push(`/servers/${serverId}/files`)
    } else if (confirmTarget) {
      closeFile(confirmTarget)
    }
    setConfirmTarget(null)
  }

  /**
   * 不具合 ③ (今回): editor.action の `.run()` は Promise を返すため、
   * cancellation race で reject すると unhandledrejection に流れる。
   * try-catch + .catch(() => {}) で必ず無害化する。
   */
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

  const handleFormat = () => safeRunAction('editor.action.formatDocument')
  const handleSearch = () => safeRunAction('actions.find')
  const handleGotoLine = () => safeRunAction('editor.action.gotoLine')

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
                try {
                  editorRef.current?.trigger('keyboard', 'undo', null)
                } catch (err) {
                  logger.debug('[editor] undo trigger threw', { error: err instanceof Error ? err.message : String(err) })
                }
              }}
              onRedo={() => {
                try {
                  editorRef.current?.trigger('keyboard', 'redo', null)
                } catch (err) {
                  logger.debug('[editor] redo trigger threw', { error: err instanceof Error ? err.message : String(err) })
                }
              }}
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
              onRequestEncodingChange={(enc) => setEncodingTarget(enc)}
            />
          </>
        ) : (
          <div className="flex-1 flex flex-col items-center justify-center text-gray-400">
            {/* [TSK-03] alt のハードコード英語を廃止し i18n キー common.logo_alt を適用 */}
            <img src="/images/logo.svg" alt={t('common.logo_alt')} className="mb-4 h-16 w-16 opacity-20" />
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
                .catch((err) => {
                  logger.warn('[editor] backup-confirm save failed', { error: err instanceof Error ? err.message : String(err) })
                })
            }}
            onSkip={() => {
              setShowBackupModal(false)
              performSave(pendingSavePath, tabs.find(t => t.path === pendingSavePath)?.content || '')
                .catch((err) => {
                  logger.warn('[editor] backup-skip save failed', { error: err instanceof Error ? err.message : String(err) })
                })
            }}
            onClose={() => setShowBackupModal(false)}
          />
        )}

        {/* [AUDIT-08] エンコーディング変換モーダル (旧: 未接続の残骸だった) */}
        {encodingTarget && activeTab && (
          <EncodingConfirmModal
            path={activeTab.path}
            currentEncoding="UTF-8"
            currentEol={activeTab.content.includes('\r\n') ? 'CRLF' : 'LF'}
            targetEncoding={encodingTarget}
            targetEol={activeTab.content.includes('\r\n') ? 'CRLF' : 'LF'}
            onConfirm={handleEncodingConvert}
            onClose={() => setEncodingTarget(null)}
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
