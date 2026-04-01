import { useEffect } from 'react'
import { useMonaco } from '@monaco-editor/react'

export function useMonacoTheme(isDark: boolean) {
  const monaco = useMonaco()

  useEffect(() => {
    if (!monaco) return

    // Minecraftログ用カスタム言語の登録
    monaco.languages.register({ id: 'mclog' })
    monaco.languages.setMonarchTokensProvider('mclog', {
      tokenizer: {
        root: [
          [/\[[0-9:\-\s]+\]/, 'custom-date'],
          [/\[.*?\/INFO\]/, 'custom-info'],
          [/\[.*?\/WARN(?:ING)?\]/, 'custom-warn'],
          [/\[.*?\/(?:ERROR|FATAL)\]/, 'custom-error'],[/<.*?>/, 'custom-player'],
          [/joined the game|left the game/, 'custom-action'],
        ]
      }
    })

    // ライトモード（ゆめかわ）テーマ
    monaco.editor.defineTheme('yumekawa-light', {
      base: 'vs',
      inherit: true,
      rules:[
        { token: 'custom-date', foreground: '888888' },
        { token: 'custom-info', foreground: '3b82f6' },
        { token: 'custom-warn', foreground: 'eab308' },
        { token: 'custom-error', foreground: 'ef4444', fontStyle: 'bold' },
        { token: 'custom-player', foreground: '10b981' },
        { token: 'custom-action', foreground: '8b5cf6' },
      ],
      colors: {
        'editor.background': '#ffffff',
        'editor.lineHighlightBackground': '#BDE0FE33',
        'editorLineNumber.foreground': '#BDE0FE',
        'editorLineNumber.activeForeground': '#FFC8DD',
        'editor.selectionBackground': '#FFC8DD66',
        'editorCursor.foreground': '#FFC8DD',
        'editorIndentGuide.background': '#BDE0FE33',
        'editorIndentGuide.activeBackground': '#BDE0FE88',
      }
    })

    // ダークモード（トワイライトネイビー）テーマ
    monaco.editor.defineTheme('yumekawa-dark', {
      base: 'vs-dark',
      inherit: true,
      rules:[
        { token: 'custom-date', foreground: 'a1a1aa' },
        { token: 'custom-info', foreground: '60a5fa' },
        { token: 'custom-warn', foreground: 'fde047' },
        { token: 'custom-error', foreground: 'f87171', fontStyle: 'bold' },
        { token: 'custom-player', foreground: '34d399' },
        { token: 'custom-action', foreground: 'a78bfa' },
      ],
      colors: {
        'editor.background': '#2B2D42',
        'editor.lineHighlightBackground': '#3D3F5A88',
        'editorLineNumber.foreground': '#5A5C7A',
        'editorLineNumber.activeForeground': '#FF85A1',
        'editor.selectionBackground': '#C085FF66',
        'editorCursor.foreground': '#FF85A1',
        'editorIndentGuide.background': '#5A5C7A33',
        'editorIndentGuide.activeBackground': '#5A5C7A88',
      }
    })

    monaco.editor.setTheme(isDark ? 'yumekawa-dark' : 'yumekawa-light')
  }, [monaco, isDark])
}
