'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Monaco code editor wrapper configuring syntax highlighting, keybindings, and themes.
 * JA: 構文ハイライト、キーバインド、およびテーマ設定を統合した Monaco エディタラッパーコンポーネント。
 */
import { useRef, useEffect } from 'react'
import Editor from '@monaco-editor/react'
import { useMonacoTheme, registerMonacoCustomThemes } from '@/hooks/useMonacoTheme'
import { getLanguageFromPath } from '@/lib/editorUtils'
import LoadingSpinner from '@/components/LoadingSpinner'

/**
 * EN: Props for MonacoEditorWrapper component.
 * JA: MonacoEditorWrapper コンポーネントのプロパティ定義。
 */
interface Props {
  path: string
  content: string
  isDark: boolean
  isWrap: boolean
  isReadOnly: boolean
  showMinimap?: boolean
  showWhitespace?: boolean
  onChange: (value: string | undefined) => void
  onMount: (editor: any) => void
}

export default function MonacoEditorWrapper({
  path,
  content,
  isDark,
  isWrap,
  isReadOnly,
  showMinimap = true,
  showWhitespace = false,
  onChange,
  onMount,
}: Props) {
  useMonacoTheme(isDark)
  const editorRef = useRef<any>(null)

  const language = getLanguageFromPath(path)

  const handleEditorBeforeMount = (monacoInstance: any) => {
    registerMonacoCustomThemes(monacoInstance, isDark)
  }

  const handleEditorDidMount = (editor: any, monacoInstance: any) => {
    editorRef.current = editor
    onMount(editor)

    // 保存ショートカット (Ctrl+S / Cmd+S) のデフォルト挙動を無効化
    // (親コンポーネントでハンドリングするため)
    try {
      editor.addCommand(monacoInstance.KeyMod.CtrlCmd | monacoInstance.KeyCode.KeyS, () => {
        // Do nothing here, handled by global listener or toolbar
      })
    } catch {
      // editor disposed などの例外を安全に吸収
    }
  }

  useEffect(() => {
    return () => {
      // コンポーネント破棄時にエディタ参照をクリア
      editorRef.current = null
    }
  }, [])

  return (
    <div className="w-full h-full rounded-3xl overflow-hidden shadow-puffy border-2 border-pastel-blue/30 dark:border-dream-border bg-white dark:bg-dream-surface p-1 sm:p-2">
      <Editor
        height="100%"
        path={path}
        language={language}
        value={content}
        theme={isDark ? 'yumekawa-dark' : 'yumekawa-light'}
        beforeMount={handleEditorBeforeMount}
        onChange={onChange}
        onMount={handleEditorDidMount}
        options={{
          readOnly: isReadOnly,
          wordWrap: isWrap ? 'on' : 'off',
          minimap: { enabled: showMinimap, scale: 0.75 },
          fontSize: 14,
          fontFamily: "'Fira Code', 'Consolas', monospace",
          lineHeight: 24,
          padding: { top: 16, bottom: 16 },
          scrollBeyondLastLine: false,
          smoothScrolling: true,
          cursorBlinking: 'smooth',
          cursorSmoothCaretAnimation: 'on',
          formatOnPaste: true,
          renderWhitespace: showWhitespace ? 'all' : 'boundary',
          bracketPairColorization: { enabled: true },
          folding: true,
          matchBrackets: 'always',
          scrollbar: {
            verticalScrollbarSize: 10,
            horizontalScrollbarSize: 10,
          },
        }}
        loading={
          <div className="flex items-center justify-center h-full w-full bg-transparent">
            <LoadingSpinner hideText />
          </div>
        }
      />
    </div>
  )
}
