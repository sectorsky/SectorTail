// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Vitest setup disabling native Web Animations in happy-dom so framer-motion unmount cancellations
 *     do not emit unhandled AbortError rejections (matching prior jsdom test runtime behavior).
 * JA: happy-dom 上で framer-motion のアンマウント時キャンセルが未処理 AbortError を出さないよう、
 *     Web Animations を無効化して従来の jsdom 互換テスト挙動に揃える Vitest セットアップ。
 */
if (typeof Element !== 'undefined' && 'animate' in Element.prototype) {
  Object.defineProperty(Element.prototype, 'animate', {
    value: undefined,
    writable: true,
    configurable: true,
  })
}
