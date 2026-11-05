/**
 * EN: File editor helper utilities for extension resolution, MIME detection, and syntax modes.
 * JA: 拡張子判別、MIME推定、およびシンタックスハイライト解決を行うエディタ補助関数。
 */

export function getLineCount(text: string): number {
  return text.split('\n').length
}

export function getWordCount(text: string): number {
  return text.trim().split(/\s+/).filter(w => w.length > 0).length
}

export function getCharCount(text: string): number {
  return text.length
}

export function detectLineEnding(text: string): 'CRLF' | 'LF' | 'CR' {
  if (text.includes('\r\n')) return 'CRLF'
  if (text.includes('\r')) return 'CR'
  return 'LF'
}

export function getLanguageFromPath(path: string): string {
  const ext = path.split('.').pop()?.toLowerCase() || ''
  switch (ext) {
    case 'json': return 'json'
    case 'yml':
    case 'yaml': return 'yaml'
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
    case 'log': return 'mclog' // カスタム言語
    default: return 'plaintext'
  }
}