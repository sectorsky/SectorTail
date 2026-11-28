'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Dynamic PWA manifest and document title synchronizer matching active language and theme tokens.
 * JA: 選択中の表示言語およびテーマトークンに即座に追従して PWA マニフェストとタイトルを同期するコンポーネント。
 */

import { useEffect, useRef } from 'react'

import { useI18n } from '@/contexts/I18nContext'
import { langToBcp47 } from '@/lib/utils'
import { appInfo } from '@/lib/appInfo'

const STATIC_MANIFEST_URL = '/manifest.json'

/**
 * EN: Default static document title matching SSR metadata in layout.tsx.
 * JA: layout.tsx の metadata.title と同一値となる静的既定タイトル。
 */
const STATIC_DEFAULT_TITLE = `${appInfo.name} | Minecraft Server Manager`

/**
 * EN: DynamicManifest generates a localized blob manifest and updates browser title.
 * JA: 多言語辞書と現在テーマ色に応じた Blob URL マニフェストを生成し、ページタイトルを同期します。
 */
export default function DynamicManifest() {
  const { t, lang, isReady } = useI18n()
  // EN: Retain last default title to safely identify whether the current title should be updated.
  // JA: 直近言語の既定タイトルを保持し、個別ページタイトルを誤って上書きしないよう判定します。
  const lastDefaultTitleRef = useRef<string>(STATIC_DEFAULT_TITLE)

  // EN: Synchronize document title with localized dictionary.
  // JA: document.title を言語辞書と同期。
  useEffect(() => {
    if (!isReady) return
    const title = t('pwa.document_title')
    if (title === 'pwa.document_title') return

    const current = document.title
    const prevDefault = lastDefaultTitleRef.current
    if (current === STATIC_DEFAULT_TITLE || current === prevDefault) {
      document.title = title
    }
    lastDefaultTitleRef.current = title
  }, [isReady, lang, t])

  // EN: Swap out manifest link href with dynamic blob manifest.
  // JA: 動的 Blob URL マニフェストで link[rel=manifest] を差し替え。
  useEffect(() => {
    if (!isReady) return

    const link = document.querySelector<HTMLLinkElement>('link[rel="manifest"]')
    if (!link) return

    const name = t('pwa.manifest_name')
    const description = t('pwa.manifest_description')
    const shortName = t('pwa.manifest_short_name')
    if (name === 'pwa.manifest_name') return

    let objectUrl: string | null = null
    let cancelled = false
    let baseCache: Record<string, any> | null = null

    const build = async () => {
      try {
        if (!baseCache) {
          const res = await fetch(STATIC_MANIFEST_URL, { cache: 'no-store' })
          if (!res.ok) return
          baseCache = await res.json()
        }
        if (cancelled || !baseCache) return
        const base = baseCache

        const localized: Record<string, any> = {
          ...base,
          name,
          short_name:
            shortName !== 'pwa.manifest_short_name' ? shortName : base.short_name,
          description:
            description !== 'pwa.manifest_description'
              ? description
              : base.description,
          lang: langToBcp47(lang),
          orientation: 'any',
        }

        // EN: Extract page background color (--color-bg) to avoid hardcoding HEX tokens.
        // JA: HEX 直書きを避けるため computed style から現在のページ背景色 (--color-bg) を取得。
        const bg = getComputedStyle(document.documentElement)
          .getPropertyValue('--color-bg')
          .trim()
        if (bg) {
          localized.theme_color = bg
          localized.background_color = bg
        }

        const blob = new Blob([JSON.stringify(localized)], {
          type: 'application/manifest+json',
        })
        const nextUrl = URL.createObjectURL(blob)
        if (objectUrl) URL.revokeObjectURL(objectUrl)
        objectUrl = nextUrl
        link.href = nextUrl
      } catch {
        // EN: Retain static manifest on failure.
        // JA: 失敗時は静的 manifest を安全に維持。
      }
    }

    void build()

    const onTheme = () => { void build() }
    window.addEventListener('theme-change', onTheme)

    return () => {
      cancelled = true
      window.removeEventListener('theme-change', onTheme)
      if (objectUrl) {
        URL.revokeObjectURL(objectUrl)
        link.href = STATIC_MANIFEST_URL
      }
    }
  }, [isReady, lang, t])

  return null
}
