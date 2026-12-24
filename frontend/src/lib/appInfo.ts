// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Application metadata accessor reading build-time generated SSOT app info.
 * JA: ビルド時に生成されたSSOTアプリケーション基本情報を参照するアクセサー。
 */

import rawAppInfo from './appInfo.generated.json'

export interface CopyrightInfo {
  holder: string
  year: number
}

export interface LicenseInfo {
  spdx: string
  name: string
  name_ja?: string
  url: string
  summary: Record<string, string>
}

export interface LegalInfo {
  disclaimer: Record<string, string>
  trademarks: Record<string, string>
  /** EN: Absent in distributions without the artwork. JA: 画像を含まない配布物では省略される。 */
  artwork?: Record<string, string>
}

export interface AppInfo {
  name: string
  version: string
  logo: string
  copyright: CopyrightInfo
  tagline: Record<string, string>
  description: Record<string, string>
  license: LicenseInfo
  legal?: LegalInfo
}

export const appInfo: AppInfo = rawAppInfo as AppInfo

/**
 * 多言語辞書オブジェクトから現在の言語に適したテキストを決定論的に解決する。
 *
 * 優先順位 (Deterministic Fallback Order):
 *   1. 完全一致 (例: currentLang = 'ja_JP' に対し dict['ja_JP'])
 *   2. 言語コード前方一致 (例: 'ja_JP' -> 'ja' に対し dict['ja'])
 *   3. 英語フォールバック (プロジェクト共通の国際標準: dict['en'] または dict['en_US'])
 *   4. 明示的な既定値 (呼び出し元の fallbackText、未指定時 '')
 *
 * ※ 辞書のキー挿入順に基づく「最初の要素へのフォールバック」は、意図しない言語の露出を防ぐため採用しない。
 * ※ 空文字 ""、空白のみ、null、undefined は欠落値として扱い、次の優先順位へフォールバックする。
 */
export function resolveLocalizedText(
  dict: Record<string, string> | undefined | null,
  currentLang: string,
  fallbackText: string = '',
): string {
  if (!dict || typeof dict !== 'object') return fallbackText

  const sanitize = (val: unknown): string | null => {
    if (typeof val === 'string' && val.trim().length > 0) return val
    return null
  }

  // 1. 完全一致
  const exact = sanitize(dict[currentLang])
  if (exact) return exact

  // 2. 言語プレフィックス前方一致 (ハイフン/アンダースコア区切りの先頭)
  const prefix = currentLang.split(/[-_]/)[0]?.toLowerCase()
  if (prefix) {
    const matchedKey = Object.keys(dict).find((k) => k.toLowerCase() === prefix)
    if (matchedKey) {
      const byPrefix = sanitize(dict[matchedKey])
      if (byPrefix) return byPrefix
    }
  }

  // 3. 英語フォールバック (プロジェクト標準ベースライン)
  const en = sanitize(dict['en']) || sanitize(dict['en_US']) || sanitize(dict['en-US'])
  if (en) return en

  // 4. 明示的フォールバック
  return fallbackText
}
