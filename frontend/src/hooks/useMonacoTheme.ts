import { useEffect } from 'react'
import { useMonaco } from '@monaco-editor/react'
import { DESIGN_HEX } from '@/lib/designTokens'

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
        'editor.background': DESIGN_HEX.white,
        'editor.lineHighlightBackground': `${DESIGN_HEX.pastelBlue}33`,
        'editorLineNumber.foreground': DESIGN_HEX.pastelBlue,
        'editorLineNumber.activeForeground': DESIGN_HEX.pastelPink,
        'editor.selectionBackground': `${DESIGN_HEX.pastelPink}66`,
        'editorCursor.foreground': DESIGN_HEX.pastelPink,
        'editorIndentGuide.background': `${DESIGN_HEX.pastelBlue}33`,
        'editorIndentGuide.activeBackground': `${DESIGN_HEX.pastelBlue}88`,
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
        'editor.background': DESIGN_HEX.dreamBg,
        'editor.lineHighlightBackground': `${DESIGN_HEX.dreamSurface}88`,
        'editorLineNumber.foreground': DESIGN_HEX.dreamBorder,
        'editorLineNumber.activeForeground': DESIGN_HEX.neonPink,
        'editor.selectionBackground': `${DESIGN_HEX.neonPurple}66`,
        'editorCursor.foreground': DESIGN_HEX.neonPink,
        'editorIndentGuide.background': `${DESIGN_HEX.dreamBorder}33`,
        'editorIndentGuide.activeBackground': `${DESIGN_HEX.dreamBorder}88`,
      }
    })

    monaco.editor.setTheme(isDark ? 'yumekawa-dark' : 'yumekawa-light')
  }, [monaco, isDark])
}
