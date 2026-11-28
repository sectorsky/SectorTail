'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: PWA theme-color meta synchronizer keeping window frame colors aligned with active theme tokens.
 * JA: 選択中テーマの背景色トークンに合わせて PWA の theme-color meta 要素を動的に同期するコンポーネント。
 */

import { useEffect } from 'react'

/**
 * EN: Reads current page background color token (--color-bg) from computed styles.
 * JA: computed styles から現在のページ背景色トークン (--color-bg) を読み取ります。
 */
export function readPageBg(): string {
  if (typeof window === 'undefined') return ''
  return getComputedStyle(document.documentElement)
    .getPropertyValue('--color-bg')
    .trim()
}

/**
 * EN: PwaHeaderColor listens for theme changes and updates dynamic meta tags.
 * JA: テーマ切替イベントを監視し、動的な theme-color meta タグを同期更新します。
 */
export default function PwaHeaderColor() {
  useEffect(() => {
    const apply = () => {
      const color = readPageBg()
      if (!color) return
      let meta = document.head.querySelector<HTMLMetaElement>(
        'meta[name="theme-color"][data-sector-tail="dynamic"]',
      )
      if (!meta) {
        meta = document.createElement('meta')
        meta.setAttribute('name', 'theme-color')
        meta.setAttribute('data-sector-tail', 'dynamic')
        document.head.appendChild(meta)
      }
      meta.setAttribute('content', color)
    }

    apply()

    const onTheme = () => apply()
    window.addEventListener('theme-change', onTheme)

    const mq = window.matchMedia('(prefers-color-scheme: dark)')
    const onMq = () => apply()
    mq.addEventListener?.('change', onMq)

    const mo = new MutationObserver(apply)
    mo.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ['class'],
    })

    return () => {
      window.removeEventListener('theme-change', onTheme)
      mq.removeEventListener?.('change', onMq)
      mo.disconnect()
    }
  }, [])

  return null
}
