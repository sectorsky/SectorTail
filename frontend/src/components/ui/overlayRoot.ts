// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Where shared dialogs are attached. A native modal dialog makes everything outside it unusable, so dialogs opened
 *     from inside one have to be attached to it instead of the page.
 * JA: 共通のダイアログを取り付ける場所。ブラウザ標準のモーダルダイアログは外側をすべて操作できなくするため、その中から
 *     開くダイアログは、ページではなくモーダルダイアログ自身に取り付ける。
 */
import { createContext } from 'react'

export const OverlayRootContext = createContext<HTMLElement | null>(null)
