// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: File editor helper utilities for extension resolution, line endings, and structured syntax validation.
 * JA: 拡張子判別、改行コード変換、および JSON/YAML/TOML 構文検証を行うエディタ補助関数モジュール。
 */

export function getLineCount(text: string): number {
  return text.split('\n').length
}

export function getWordCount(text: string): number {
  return text.trim().split(/\s+/).filter((w) => w.length > 0).length
}

export function getCharCount(text: string): number {
  return text.length
}

export function detectLineEnding(text: string): 'CRLF' | 'LF' | 'CR' {
  if (text.includes('\r\n')) return 'CRLF'
  if (text.includes('\r')) return 'CR'
  return 'LF'
}

export function convertLineEndings(text: string, target: 'LF' | 'CRLF'): string {
  const normalized = text.replace(/\r\n/g, '\n').replace(/\r/g, '\n')
  return target === 'CRLF' ? normalized.replace(/\n/g, '\r\n') : normalized
}

export function getLanguageFromPath(path: string): string {
  const ext = path.split('.').pop()?.toLowerCase() || ''
  switch (ext) {
    case 'json': return 'json'
    case 'yml':
    case 'yaml': return 'yaml'
    case 'toml': return 'toml'
    case 'js': return 'javascript'
    case 'ts': return 'typescript'
    case 'html': return 'html'
    case 'css': return 'css'
    case 'md': return 'markdown'
    case 'sh': return 'shell'
    case 'bat': return 'bat'
    case 'properties':
    case 'cfg':
    case 'conf':
    case 'ini': return 'ini'
    case 'log': return 'mclog'
    default: return 'plaintext'
  }
}

function hasBalancedInlineQuotes(val: string): boolean {
  const trimmed = val.trim()
  if ((trimmed.startsWith('"') && trimmed.length > 1) || (trimmed.startsWith("'") && trimmed.length > 1)) {
    const q = trimmed[0]
    if (!trimmed.slice(1).includes(q)) return false
  }
  return true
}

export function validateStructuredSyntax(
  path: string,
  content: string,
): { valid: boolean; error: string | null } {
  const ext = path.split('.').pop()?.toLowerCase() || ''
  if (!content.trim()) return { valid: true, error: null }

  if (ext === 'json') {
    try {
      JSON.parse(content)
      return { valid: true, error: null }
    } catch (err: any) {
      return { valid: false, error: err?.message || 'Invalid JSON' }
    }
  }

  if (ext === 'yml' || ext === 'yaml') {
    const lines = content.split(/\r?\n/)
    for (let i = 0; i < lines.length; i += 1) {
      const raw = lines[i]
      if (/^\t+/.test(raw)) {
        return { valid: false, error: `Line ${i + 1}: YAML indentation cannot use tabs` }
      }
      const trimmed = raw.trim()
      if (!trimmed || trimmed.startsWith('#') || trimmed === '---' || trimmed === '...') continue
      if (trimmed.includes(':')) {
        const afterColon = trimmed.slice(trimmed.indexOf(':') + 1).trim()
        if (afterColon && !afterColon.startsWith('#') && !hasBalancedInlineQuotes(afterColon)) {
          return { valid: false, error: `Line ${i + 1}: Unclosed string quote` }
        }
      }
    }
    return { valid: true, error: null }
  }

  if (ext === 'toml') {
    const lines = content.split(/\r?\n/)
    for (let i = 0; i < lines.length; i += 1) {
      const trimmed = lines[i].trim()
      if (!trimmed || trimmed.startsWith('#')) continue
      if (trimmed.startsWith('[')) {
        if (!/^\[{1,2}[^[\]]+\]{1,2}\s*(?:#.*)?$/.test(trimmed)) {
          return { valid: false, error: `Line ${i + 1}: Invalid TOML section header` }
        }
        continue
      }
      const eqIdx = trimmed.indexOf('=')
      if (eqIdx === -1) {
        if (/^[A-Za-z0-9_.-]+\s*$/.test(trimmed)) {
          return { valid: false, error: `Line ${i + 1}: Expected '=' in TOML assignment` }
        }
      }
    }
    return { valid: true, error: null }
  }

  return { valid: true, error: null }
}
