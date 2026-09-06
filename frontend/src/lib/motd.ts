/**
 * MOTD ユーティリティ (Java版 / Bedrock 共通)
 * ==========================================
 *
 * [今回追加] (MOTD 改修: Java版リッチ MOTD / Bedrock server-name 分岐)
 *
 * 設計意図
 * --------
 * - SectorTail は Java 版と統合版 (Bedrock) の両対応のため、
 *   server.properties における MOTD 相当項目が種別ごとに異なる:
 *     Java    : ``motd``        (2行 / 色・装飾コード対応 / § 記法)
 *     Bedrock : ``server-name`` (単一行 / セミコロン禁止の任意文字列)
 * - 本モジュールはこの差異を 1 箇所に集約し、
 *   UI (表示エリア / 専用エディタ)・保存形式の変換・バリデーションを
 *   Java / Bedrock で整合させる。
 *
 * Java 版の内部表現と保存形式
 * ---------------------------
 * - UI の内部表現は「生の MOTD テキスト」とする:
 *     色・装飾コードは ``§x`` 記法、改行は実改行 ``\n``。
 *     ユーザーは日本語などの非 ASCII 文字をそのまま読み・編集できる。
 * - server.properties への保存時は ``encodeMotdForProperties()`` で:
 *     - ``§`` → ``§``  (Minecraft のプロパティファイル読込み仕様)
 *     - 実改行 → ``\\n`` (2文字のリテラル)
 *     - MC 1.19 以下では非 ASCII 文字を ``\\uXXXX`` エスケープ
 *       (1.20 以降は UTF-8 のまま直接保存可能)
 *   へ変換する (backend/services/server_properties.py と同一ロジック)。
 * - 逆方向 (server.properties → UI) は ``decodeMotdFromProperties()`` が
 *   すべてのエスケープを畳み込み、常に人間可読な文字列へ戻す。
 *   これにより 1.19 以下のファイルを読んでも UI 上は日本語のまま表示される。
 */

// ──────────────────────────────────────────────
// 型 / 定数
// ──────────────────────────────────────────────

/** MOTD の色コード (16色)。code は § 記法の色コード文字。 */
export interface MotdColor {
  code: string
  /** Minecraft 標準のフォアグラウンド色 (プレビュー表示用) */
  hex: string
  /** i18n キー (motd_editor.color_*) */
  key: string
}

export const MOTD_COLORS: MotdColor[] = [
  { code: '0', hex: '#000000', key: 'black' },
  { code: '1', hex: '#0000AA', key: 'dark_blue' },
  { code: '2', hex: '#00AA00', key: 'dark_green' },
  { code: '3', hex: '#00AAAA', key: 'dark_aqua' },
  { code: '4', hex: '#AA0000', key: 'dark_red' },
  { code: '5', hex: '#AA00AA', key: 'dark_purple' },
  { code: '6', hex: '#FFAA00', key: 'gold' },
  { code: '7', hex: '#AAAAAA', key: 'gray' },
  { code: '8', hex: '#555555', key: 'dark_gray' },
  { code: '9', hex: '#5555FF', key: 'blue' },
  { code: 'a', hex: '#55FF55', key: 'green' },
  { code: 'b', hex: '#55FFFF', key: 'aqua' },
  { code: 'c', hex: '#FF5555', key: 'red' },
  { code: 'd', hex: '#FF55FF', key: 'light_purple' },
  { code: 'e', hex: '#FFFF55', key: 'yellow' },
  { code: 'f', hex: '#FFFFFF', key: 'white' },
]

export const MOTD_COLOR_MAP: Record<string, string> = Object.fromEntries(
  MOTD_COLORS.map(c => [c.code, c.hex]),
)

/** 装飾コード (§l 等)。code は § 記法の装飾コード文字。 */
export interface MotdFormat {
  code: string
  /** i18n キー (motd_editor.fmt_*) */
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

/** Java 版 MOTD は 2 行まで (server.properties 仕様) */
export const MOTD_MAX_LINES = 2

/** セクション記号 */
export const SECTION_SIGN = '§'

/** デフォルトの表示色 (色コード未指定の先頭テキスト) */
const DEFAULT_COLOR = MOTD_COLOR_MAP['f']

// ──────────────────────────────────────────────
// バージョン判定
// ──────────────────────────────────────────────

/**
 * MC バージョン文字列 (例 "1.19.4" / "1.20" / "24w14a") から
 * 「非 ASCII 文字を \uXXXX エスケープする必要があるか」を判定する。
 * 1.19 以下 → true (Java 版は server.properties を ISO-8859-1 で読むため)、
 * 1.20 以降 → false (UTF-8 直読み可能)。
 * 判定不能なバージョン (snapshot 等) は true (安全側 = エスケープする)。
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

/** 非 ASCII 文字を \uXXXX エスケープシーケンスへ変換する (1.19 以下向け)。 */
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
 * サーバー種別に応じて、UI 内部表現の MOTD 相当値を
 * server.properties 保存用の文字列へ変換する。
 *
 * - Java    : § → § / 実改行 → \n / 必要に応じて非 ASCII を エスケープ。
 *             (mcVersion は requiresUnicodeEscape() の判定に使う)
 * - Bedrock : server-name は単一行の素テキスト。前後空白を除き、
 *             改行はスペースへ正規化する (色・装飾コードは扱わない)。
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
 * server.properties 由来の値 (DB に保存されている保存形式) を
 * UI 内部表現 (人間可読) へデコードする。
 *
 * - § → § (大文字小文字・実体 § 双方を許容)
 * - \\n (リテラル) → 実改行
 * - \uXXXX エスケープ → 実文字 (Java 版かつ 1.19 以下由来の値を畳み込む)
 * Bedrock の場合は単一行へ正規化する。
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

/** プレビュー描画用の 1 文字分のセグメント。 */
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
 * § 記法の MOTD 文字列 (実改行区切り) を行ごとのセグメント列へ解析する。
 * - 色コードは装飾をリセットする (Minecraft 仕様)。
 * - §r は全リセット。
 * - 改行時もスタイルはリセットされる。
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
 * Java 版 MOTD (UI 内部表現) のバリデーション。
 * 戻り値は i18n キーの配列 (問題なければ空配列)。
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

/** 指定位置へコード (§x 等) を挿入した新しい文字列とカーソル位置を返す。 */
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

/** 指定位置へ改行を挿入する (2 行制限内の場合のみ)。 */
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
