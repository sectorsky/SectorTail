// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Minecraft MOTD color code parser, formatting symbols, and interactive preview renderer.
 * JA: Minecraft MOTDカラーコード、装飾記号の構文解析、およびプレビューレンダラー。
 */

// ──────────────────────────────────────────────
// 型 / 定数
// ──────────────────────────────────────────────

/**
 * EN: Minecraft MOTD color codes (16 standard colors).
 * JA: Minecraft MOTD標準カラーコード（16色）。
 */
export interface MotdColor {
  code: string
/**
 * EN: Standard Minecraft preview foreground color.
 * JA: Minecraft標準のプレビュー用フォアグラウンド色。
 */
  hex: string
  /** EN: Same hue, dark enough to read on a light surface. JA: 明るい背景でも読める濃さにした、同じ色相の色。 */
  onLight: string
/**
 * EN: Translation key identifier for color name.
 * JA: カラー名のi18n翻訳キー識別子。
 */
  key: string
}

export const MOTD_COLORS: MotdColor[] = [
  { code: '0', hex: '#000000', onLight: '#000000', key: 'black' },
  { code: '1', hex: '#0000AA', onLight: '#0000AA', key: 'dark_blue' },
  { code: '2', hex: '#00AA00', onLight: '#007A0A', key: 'dark_green' },
  { code: '3', hex: '#00AAAA', onLight: '#00757A', key: 'dark_aqua' },
  { code: '4', hex: '#AA0000', onLight: '#AA0000', key: 'dark_red' },
  { code: '5', hex: '#AA00AA', onLight: '#AA00AA', key: 'dark_purple' },
  { code: '6', hex: '#FFAA00', onLight: '#9A5600', key: 'gold' },
  { code: '7', hex: '#AAAAAA', onLight: '#636B7A', key: 'gray' },
  { code: '8', hex: '#555555', onLight: '#555555', key: 'dark_gray' },
  { code: '9', hex: '#5555FF', onLight: '#4040E8', key: 'blue' },
  { code: 'a', hex: '#55FF55', onLight: '#16801F', key: 'green' },
  { code: 'b', hex: '#55FFFF', onLight: '#007590', key: 'aqua' },
  { code: 'c', hex: '#FF5555', onLight: '#C9202C', key: 'red' },
  { code: 'd', hex: '#FF55FF', onLight: '#B519AE', key: 'light_purple' },
  { code: 'e', hex: '#FFFF55', onLight: '#7F6200', key: 'yellow' },
  { code: 'f', hex: '#FFFFFF', onLight: '#1F2937', key: 'white' },
]

export const MOTD_COLOR_MAP: Record<string, string> = Object.fromEntries(
  MOTD_COLORS.map(c => [c.code, c.hex]),
)

const ON_LIGHT = new Map(MOTD_COLORS.map((color) => [color.hex, color.onLight]))

/** EN: Color to use for a segment on a light surface. JA: 明るい背景に表示するときの文字色。 */
export const motdColorOnLight = (hex: string): string => ON_LIGHT.get(hex) ?? hex

/**
 * EN: Minecraft MOTD formatting style codes (bold, italic, etc.).
 * JA: Minecraft MOTD装飾フォーマットコード（太字、斜体など）。
 */
export interface MotdFormat {
  code: string
/**
 * EN: Translation key identifier for style formatting.
 * JA: 装飾スタイルのi18n翻訳キー識別子。
 */
  key: string
}

export const MOTD_FORMATS: MotdFormat[] = [
  { code: 'l', key: 'bold' },
  { code: 'o', key: 'italic' },
  { code: 'n', key: 'underline' },
  { code: 'm', key: 'strikethrough' },
  { code: 'k', key: 'obfuscated' },
  { code: 'r', key: 'reset' },
]

/**
 * EN: Maximum line limit for Java Edition MOTD.
 * JA: Java版MOTDの最大行数上限（最大2行）。
 */
export const MOTD_MAX_LINES = 2

/** セクション記号 */
export const SECTION_SIGN = '§'

/**
 * EN: Default display color when no styling code is specified.
 * JA: カラーコード未指定時のデフォルト表示色。
 */
const DEFAULT_COLOR = MOTD_COLOR_MAP['f']

// ──────────────────────────────────────────────
// バージョン判定
// ──────────────────────────────────────────────

/**
 * EN: Check whether Minecraft version supports native UTF-8 in server.properties.
 * JA: 指定Minecraftバージョンがserver.propertiesでネイティブUTF-8をサポートするか判定する。
 */
export function requiresUnicodeEscape(mcVersion: string): boolean {
  const m = /^(\d+)\.(\d+)(?:\.(\d+))?$/.exec((mcVersion || '').trim())
  if (!m) return true
  const major = parseInt(m[1], 10)
  const minor = parseInt(m[2], 10)
  if (major !== 1) return major < 1
  return minor <= 19
}

// ──────────────────────────────────────────────
// Java 版: 保存形式 ⇔ UI 内部表現の変換
// ──────────────────────────────────────────────

/**
 * EN: Convert non-ASCII characters to \uXXXX escape sequences for compatibility.
 * JA: 互換性のため非ASCII文字を\uXXXXエスケープシーケンスへ変換する。
 */
export function escapeNonAscii(text: string): string {
  let out = ''
  for (const ch of text) {
    const cp = ch.codePointAt(0) ?? 0
    if (cp > 0x7f) {
      if (cp <= 0xffff) {
        out += '\\u' + cp.toString(16).padStart(4, '0')
      } else {
        // サロゲートペア (絵文字等)
        const hi = 0xd800 + ((cp - 0x10000) >> 10)
        const lo = 0xdc00 + ((cp - 0x10000) & 0x3ff)
        out += '\\u' + hi.toString(16) + '\\u' + lo.toString(16)
      }
    } else {
      out += ch
    }
  }
  return out
}

/**
 * EN: Encode UI MOTD representation into server.properties persistence format.
 * JA: UI内部表現のMOTDをサーバー種別に応じたserver.properties保存形式へ変換する。
 */
export function encodeMotdForProperties(
  text: string,
  serverType: string,
  mcVersion: string,
): string {
  if ((serverType || '').toLowerCase() === 'bedrock') {
    return normalizeBedrockServerName(text)
  }
  let out = (text || '').replace(/\r\n?/g, '\n')
  out = out.split(SECTION_SIGN).join('\\u00A7')
  out = out.split('\n').join('\\n')
  if (requiresUnicodeEscape(mcVersion)) {
    out = escapeNonAscii(out)
  }
  return out
}

/**
 * EN: Decode server.properties MOTD value into UI internal representation.
 * JA: server.propertiesに保存されたMOTD文字列をUI内部表現へデコードする。
 */
export function decodeMotdFromProperties(stored: string, serverType: string): string {
  let s = stored || ''
  if ((serverType || '').toLowerCase() === 'bedrock') {
    return normalizeBedrockServerName(s)
  }
  // 保存形式の § (バックスラッシュ + u00A7) と実体 § の双方を § へ畳む
  s = s.replace(/\\u00a7/gi, SECTION_SIGN).replace(/§/g, SECTION_SIGN)
  s = s.replace(/\\n/g, '\n')
  s = s.replace(/\\u([0-9a-fA-F]{4})/g, (_m, hex) =>
    String.fromCharCode(parseInt(hex, 16)),
  )
  return s
}

// ──────────────────────────────────────────────
// Bedrock 版: server-name
// ──────────────────────────────────────────────

/** Bedrock server-name を単一行へ正規化する (前後空白除去 + 改行→スペース)。 */
export function normalizeBedrockServerName(text: string): string {
  return (text || '').replace(/\r?\n+/g, ' ').trim()
}

/**
 * Bedrock server-name のバリデーション。
 * Microsoft Learn 仕様: セミコロンを含まない任意の文字列。
 * 戻り値は i18n キー (問題なければ null)。
 */
export function validateBedrockServerName(text: string): string | null {
  if ((text || '').includes(';')) return 'motd_editor.err_semicolon'
  return null
}

// ──────────────────────────────────────────────
// Java 版: § 記法 MOTD の解析 / バリデーション
// ──────────────────────────────────────────────

/**
 * EN: Character segment data structure for preview rendering.
 * JA: プレビュー描画用の文字セグメント構造体。
 */
export interface MotdSegment {
  char: string
  color: string
  bold: boolean
  italic: boolean
  underline: boolean
  strikethrough: boolean
  obfuscated: boolean
}

interface MotdStyle {
  color: string
  bold: boolean
  italic: boolean
  underline: boolean
  strikethrough: boolean
  obfuscated: boolean
}

const DEFAULT_STYLE: MotdStyle = {
  color: DEFAULT_COLOR,
  bold: false,
  italic: false,
  underline: false,
  strikethrough: false,
  obfuscated: false,
}

/**
 * EN: Parse section-sign (§) formatted MOTD into structured segments per line.
 * JA: §記法のMOTD文字列を行ごとの構造化セグメント配列へ解析する。
 */
export function parseMotdToLines(text: string): MotdSegment[][] {
  const lines = (text || '').replace(/\r\n?/g, '\n').split('\n')
  return lines.map(line => {
    const segs: MotdSegment[] = []
    let style: MotdStyle = { ...DEFAULT_STYLE }
    for (let i = 0; i < line.length; i++) {
      const ch = line[i]
      if (ch === SECTION_SIGN && i + 1 < line.length) {
        const code = line[i + 1].toLowerCase()
        if (MOTD_COLOR_MAP[code]) {
          style = { ...DEFAULT_STYLE, color: MOTD_COLOR_MAP[code] }
          i++
          continue
        }
        switch (code) {
          case 'l': style = { ...style, bold: true }; i++; continue
          case 'o': style = { ...style, italic: true }; i++; continue
          case 'n': style = { ...style, underline: true }; i++; continue
          case 'm': style = { ...style, strikethrough: true }; i++; continue
          case 'k': style = { ...style, obfuscated: true }; i++; continue
          case 'r': style = { ...DEFAULT_STYLE }; i++; continue
        }
        // 無効なコード: § 自体を表示しない (Minecraft 同様に読み飛ばす)
        i++
        continue
      }
      segs.push({ char: ch, ...style })
    }
    return segs
  })
}

/**
 * EN: Validate Java Edition MOTD representation returning translation keys on error.
 * JA: Java版MOTDの入力妥当性を検証しエラー時は翻訳キー配列を返す。
 */
export function validateJavaMotd(text: string): string[] {
  const errors: string[] = []
  const lines = (text || '').replace(/\r\n?/g, '\n').split('\n')
  if (lines.length > MOTD_MAX_LINES) errors.push('motd_editor.err_too_many_lines')
  return errors
}

// ──────────────────────────────────────────────
// 挿入ヘルパー (専用エディタ用)
// ──────────────────────────────────────────────

/**
 * EN: Insert formatting code at cursor position and return updated string and position.
 * JA: 指定位置へ装飾コードを挿入し、更新された文字列とカーソル位置を返す。
 */
export function insertCodeAt(
  text: string,
  code: string,
  start: number,
  end: number,
): { text: string; caret: number } {
  const insert = SECTION_SIGN + code
  const next = text.slice(0, start) + insert + text.slice(end)
  return { text: next, caret: start + insert.length }
}

/**
 * EN: Insert newline at cursor position if within line limit constraints.
 * JA: 行数制限の範囲内で指定位置へ改行を挿入する。
 */
export function insertNewlineAt(
  text: string,
  start: number,
  end: number,
): { text: string; caret: number } | null {
  const lines = (text || '').replace(/\r\n?/g, '\n').split('\n')
  if (lines.length >= MOTD_MAX_LINES) return null
  const next = text.slice(0, start) + '\n' + text.slice(end)
  return { text: next, caret: start + 1 }
}
