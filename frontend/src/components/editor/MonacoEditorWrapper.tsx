import { useRef } from 'react'
import Editor, { useMonaco } from '@monaco-editor/react'
import { useMonacoTheme } from '@/hooks/useMonacoTheme'
import { getLanguageFromPath } from '@/lib/editorUtils'

interface Props {
  path: string
  content: string
  isDark: boolean
  isWrap: boolean
  isReadOnly: boolean
  onChange: (value: string | undefined) => void
  onMount: (editor: any) => void
}

export default function MonacoEditorWrapper({
  path, content, isDark, isWrap, isReadOnly, onChange, onMount
}: Props) {
  useMonacoTheme(isDark)
  const monaco = useMonaco()
  const editorRef = useRef<any>(null)

  const language = getLanguageFromPath(path)

  const handleEditorDidMount = (editor: any, monacoInstance: any) => {
    editorRef.current = editor
    onMount(editor)

    // 保存ショートカット (Ctrl+S / Cmd+S) のデフォルト挙動を無効化
    // (親コンポーネントでハンドリングするため)
    editor.addCommand(monacoInstance.KeyMod.CtrlCmd | monacoInstance.KeyCode.KeyS, () => {
      // Do nothing here, handled by global listener or toolbar
    })
  }

  return (
    <div className="w-full h-full rounded-3xl overflow-hidden shadow-puffy border-2 border-pastel-blue/30 dark:border-dream-border bg-white dark:bg-dream-surface p-1 sm:p-2">
      <Editor
        height="100%"
        language={language}
        value={content}
        theme={isDark ? 'yumekawa-dark' : 'yumekawa-light'}
        onChange={onChange}
        onMount={handleEditorDidMount}
        options={{
          readOnly: isReadOnly,
          wordWrap: isWrap ? 'on' : 'off',
          minimap: { enabled: true, scale: 0.75 },
          fontSize: 14,
          fontFamily: "'Fira Code', 'Consolas', monospace",
          lineHeight: 24,
          padding: { top: 16, bottom: 16 },
          scrollBeyondLastLine: false,
          smoothScrolling: true,
          cursorBlinking: 'smooth',
          cursorSmoothCaretAnimation: 'on',
          formatOnPaste: true,
          renderWhitespace: 'boundary',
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
            <div className="w-8 h-8 rounded-full border-4 border-pastel-blue/30 border-t-pastel-pink animate-spin" />
          </div>
        }
      />
    </div>
  )
}
