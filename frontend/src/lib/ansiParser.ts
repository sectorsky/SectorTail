// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Lightweight ANSI SGR escape sequence parser and stripper for Minecraft server console logs.
 * JA: Minecraft サーバーコンソールログ向けの軽量 ANSI SGR エスケープシーケンス解析・除去ヘルパー。
 */

export interface AnsiSegment {
  text: string
  className: string
}

const ANSI_ESCAPE_RE = /\x1b\[([0-9;]*)m/g
const ALL_ANSI_RE = /\x1b\[[0-9;?]*[A-Za-z]/g

const SGR_FG_CLASS: Record<number, string> = {
  30: 'text-gray-700 dark:text-gray-300',
  31: 'text-red-600 dark:text-red-400',
  32: 'text-emerald-600 dark:text-emerald-400',
  33: 'text-amber-600 dark:text-amber-300',
  34: 'text-blue-600 dark:text-blue-400',
  35: 'text-purple-600 dark:text-purple-300',
  36: 'text-cyan-600 dark:text-cyan-300',
  37: 'text-gray-600 dark:text-gray-200',
  90: 'text-gray-500 dark:text-gray-400',
  91: 'text-red-500 dark:text-red-300',
  92: 'text-green-600 dark:text-green-300',
  93: 'text-yellow-600 dark:text-yellow-200',
  94: 'text-sky-600 dark:text-sky-300',
  95: 'text-pink-600 dark:text-pink-300',
  96: 'text-teal-600 dark:text-teal-300',
  97: 'text-gray-900 dark:text-white',
}

/**
 * EN: Strip ANSI escape sequences from console text for plain-text search and clipboard export.
 * JA: 平文検索やクリップボードコピー向けにログ文字列から ANSI エスケープシーケンスを除去する。
 */
export function stripAnsi(text: string): string {
  if (!text) return text
  return text.replace(ALL_ANSI_RE, '')
}

/**
 * EN: Parse ANSI SGR escape codes into styled text segments using light/dark-safe Tailwind utility classes.
 * JA: ANSI SGR エスケープコードをライト/ダーク両対応の Tailwind ユーティリティクラス付きテキストセグメントへ分解する。
 */
export function parseAnsiSegments(input: string): AnsiSegment[] {
  if (!input) return [{ text: '', className: '' }]
  ANSI_ESCAPE_RE.lastIndex = 0
  const segments: AnsiSegment[] = []
  let lastIndex = 0
  let fgClass = ''
  let bold = false
  let italic = false
  let underline = false

  const buildClass = (): string =>
    [fgClass, bold ? 'font-bold' : '', italic ? 'italic' : '', underline ? 'underline' : '']
      .filter(Boolean)
      .join(' ')

  let match: RegExpExecArray | null
  while ((match = ANSI_ESCAPE_RE.exec(input)) !== null) {
    if (match.index > lastIndex) {
      segments.push({
        text: stripAnsi(input.slice(lastIndex, match.index)),
        className: buildClass(),
      })
    }
    const rawCodes = match[1] ? match[1].split(';') : ['0']
    let idx = 0
    while (idx < rawCodes.length) {
      const code = Number(rawCodes[idx] || '0')
      if (code === 0) {
        fgClass = ''
        bold = false
        italic = false
        underline = false
      } else if (code === 1) {
        bold = true
      } else if (code === 3) {
        italic = true
      } else if (code === 4) {
        underline = true
      } else if (code === 22) {
        bold = false
      } else if (code === 23) {
        italic = false
      } else if (code === 24) {
        underline = false
      } else if (code === 39) {
        fgClass = ''
      } else if (code === 38 || code === 48) {
        // EN: Skip 256-color (38;5;n) or 24-bit RGB (38;2;r;g;b) SGR payloads cleanly.
        // JA: 256 色（38;5;n）および 24bit RGB（38;2;r;g;b）SGR パラメータを安全に読み飛ばす。
        const mode = Number(rawCodes[idx + 1] || '0')
        idx += mode === 2 ? 4 : mode === 5 ? 2 : 0
      } else if (SGR_FG_CLASS[code]) {
        fgClass = SGR_FG_CLASS[code]
      }
      idx += 1
    }
    lastIndex = ANSI_ESCAPE_RE.lastIndex
  }

  if (lastIndex < input.length) {
    segments.push({
      text: stripAnsi(input.slice(lastIndex)),
      className: buildClass(),
    })
  }
  return segments.length > 0 ? segments : [{ text: stripAnsi(input), className: '' }]
}
