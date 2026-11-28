// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing debounced auto-saving for editor file content.
 * JA: エディタファイル内容のデバウンス自動保存を管理するカスタムフック。
 */

import { useEffect, useRef } from 'react'

export function useAutoSave(
  isActive: boolean,
  content: string,
  isDirty: boolean,
  onSave: () => Promise<void>,
  delayMs: number = 3000
) {
  const timerRef = useRef<NodeJS.Timeout | null>(null)

  useEffect(() => {
    if (!isActive || !isDirty) {
      if (timerRef.current) clearTimeout(timerRef.current)
      return
    }

    if (timerRef.current) clearTimeout(timerRef.current)

    timerRef.current = setTimeout(() => {
      onSave()
    }, delayMs)

    return () => {
      if (timerRef.current) clearTimeout(timerRef.current)
    }
  },[isActive, content, isDirty, onSave, delayMs])
}
