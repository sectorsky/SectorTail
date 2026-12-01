'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Styled toast helpers displaying pastel vector icons instead of OS-dependent warning or info emojis.
 * JA: OS 依存絵文字に代わりパステルベクターアイコンを添えて通知するトーストヘルパー群。
 */

import toast from 'react-hot-toast'
import { YumekawaIcon } from './YumekawaIcon'

/**
 * EN: Display a neutral/warning toast notification with a pastel yellow warning icon.
 * JA: パステルイエローの警告ベクターアイコン付きで警告トーストを表示します。
 */
export function toastWarning(message: string): string {
  return toast(message, {
    icon: <YumekawaIcon name="warning" tone="yellow" size={18} />,
  })
}

/**
 * EN: Display an informational toast notification with a pastel blue info icon.
 * JA: パステルブルーの情報ベクターアイコン付きで情報トーストを表示します。
 */
export function toastInfo(message: string): string {
  return toast(message, {
    icon: <YumekawaIcon name="info" tone="blue" size={18} />,
  })
}
