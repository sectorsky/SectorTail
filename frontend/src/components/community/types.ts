// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shared TypeScript types and URL safety helpers for in-app support and contributors pages.
 * JA: アプリ内の寄付・支援ページおよび貢献者ページで共有する型定義と URL 安全検証ヘルパー。
 */

export type LocalizedMap = Record<string, string>

export interface SupportChannel {
  id: string
  name: LocalizedMap
  description: LocalizedMap
  url: string
  badge: LocalizedMap
  primary: boolean
}

export interface SupportPageData {
  title: LocalizedMap
  subtitle: LocalizedMap
  intro: LocalizedMap
  channels: SupportChannel[]
  usage_items: LocalizedMap[]
  recognition_note: LocalizedMap
}

export type ContributorCategory = 'sponsor' | 'issue'

export interface ContributorEntry {
  id: string
  name: string
  avatar: string
  url: string
  categories: ContributorCategory[]
  note: LocalizedMap
}

export interface ContributorsPageData {
  title: LocalizedMap
  subtitle: LocalizedMap
  privacy_note: LocalizedMap
  contributors: ContributorEntry[]
}

/**
 * EN: Validate that an external URL uses http(s) before rendering it as a clickable link.
 * JA: クリック可能な外部リンクとして描画する前に http(s) スキームであることを検証する。
 */
export function isSafeExternalUrl(raw: string | undefined | null): boolean {
  if (!raw) return false
  try {
    const parsed = new URL(raw)
    return parsed.protocol === 'https:' || parsed.protocol === 'http:'
  } catch {
    return false
  }
}

/**
 * EN: Validate that an avatar image source is either a safe http(s) URL or a local /images/ asset path.
 * JA: アバター画像ソースが安全な http(s) URL またはローカル /images/ 静的資産パスであることを検証する。
 */
export function isSafeAvatarSource(raw: string | undefined | null): boolean {
  if (!raw) return false
  const trimmed = raw.trim()
  if (trimmed.startsWith('/images/') && !trimmed.startsWith('//') && !trimmed.split('/').includes('..')) {
    return true
  }
  return isSafeExternalUrl(trimmed)
}
