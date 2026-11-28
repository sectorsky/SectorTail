// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook registering custom languages, tokens, and puffy dark/light themes in Monaco Editor.
 * JA: Monaco Editor向けにカスタム言語定義、トークン、およびパフィーテーマを登録するカスタムフック。
 */

import { useEffect } from 'react'
import { loader, type Monaco } from '@monaco-editor/react'
import { DESIGN_HEX } from '@/lib/designTokens'
import { logger } from '@/lib/logger'

export function isMonacoCancelation(err: unknown): boolean {
  if (!err || typeof err !== 'object') return false
  const record = err as Record<string, unknown>
  return (
    record.type === 'cancelation' ||
    record.type === 'cancellation' ||
    record.name === 'Canceled' ||
    record.name === 'CancellationError' ||
    record.message === 'Canceled' ||
    record.msg === 'operation is manually canceled'
  )
}

/**
 * EN: Register custom Monaco Editor languages and themes during beforeMount or initialization.
 * JA: beforeMountコールバックまたは初期化時にMonacoエディタのカスタム言語・テーマを登録する共通関数。
 */
export function registerMonacoCustomThemes(monaco: Monaco, isDark?: boolean) {
  try {
    // Minecraftログ用カスタム言語の登録 (未登録の場合のみ)
    const existingLangs = monaco.languages.getLanguages()
    if (!existingLangs.some((l: { id: string }) => l.id === 'mclog')) {
      monaco.languages.register({ id: 'mclog' })
      monaco.languages.setMonarchTokensProvider('mclog', {
        tokenizer: {
          root: [
            [/\[[0-9:\-\s]+\]/, 'custom-date'],
            [/\[.*?\/INFO\]/, 'custom-info'],
            [/\[.*?\/WARN(?:ING)?\]/, 'custom-warn'],
            [/\[.*?\/(?:ERROR|FATAL)\]/, 'custom-error'],
            [/<.*?>/, 'custom-player'],
            [/joined the game|left the game/, 'custom-action'],
          ],
        },
      })
    }
    if (!existingLangs.some((l: { id: string }) => l.id === 'toml')) {
      monaco.languages.register({ id: 'toml' })
      monaco.languages.setMonarchTokensProvider('toml', {
        tokenizer: {
          root: [
            [/#.*$/, 'comment'],
            [/^\s*\[{1,2}[^[\]]+\]{1,2}/, 'keyword'],
            [/"([^"\\]|\\.)*"/, 'string'],
            [/'[^']*'/, 'string'],
            [/\b(?:true|false)\b/, 'constant'],
            [/\b\d+(?:\.\d+)?\b/, 'number'],
            [/[A-Za-z0-9_.-]+(?=\s*=)/, 'type.identifier'],
          ],
        },
      })
    }

    // ライトモード（ゆめかわ）テーマ
    monaco.editor.defineTheme('yumekawa-light', {
      base: 'vs',
      inherit: true,
      rules: [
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
      },
    })

    // ダークモード（トワイライトネイビー）テーマ
    monaco.editor.defineTheme('yumekawa-dark', {
      base: 'vs-dark',
      inherit: true,
      rules: [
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
      },
    })

    if (isDark !== undefined) {
      monaco.editor.setTheme(isDark ? 'yumekawa-dark' : 'yumekawa-light')
    }
  } catch (err) {
    if (!isMonacoCancelation(err)) {
      logger.warn('Failed to define Monaco custom themes', {
        error: err instanceof Error ? err.message : String(err),
      })
    }
  }
}

/**
 * EN: Switch Monaco Editor light/dark themes safely while avoiding unhandled promise rejection errors.
 * JA: useMonaco() の未処理 Promise Rejection バグを回避しつつテーマ切り替えを安全に行うフック。
 */
export function useMonacoTheme(isDark: boolean) {
  useEffect(() => {
    let active = true

    loader
      .init()
      .then((monacoInstance) => {
        if (!active) return
        registerMonacoCustomThemes(monacoInstance, isDark)
      })
      .catch((err: unknown) => {
        if (isMonacoCancelation(err)) return
        logger.warn('Monaco loader initialization warning', {
          error: err instanceof Error ? err.message : String(err),
        })
      })

    return () => {
      active = false
      // ※ cancelable.cancel() を呼ぶと @monaco-editor/loader が
      // { type: 'cancelation' } で reject するため、active フラグのみでガードする
    }
  }, [isDark])
}
