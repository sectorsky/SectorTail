// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook tracking visual viewport dimensions to prevent mobile virtual keyboard layout shifts.
 * JA: モバイル仮想キーボードによるレイアウト崩れを防ぐためビジュアルビューポート寸法を追跡するカスタムフック。
 */

import { useState, useEffect } from 'react'

/**
 * モバイル端末の仮想キーボード表示時など、実際の表示領域（Visual Viewport）の
 * 高さを取得・追従するためのカスタムフック。
 */
export function useVisualViewport() {
  const [viewportHeight, setViewportHeight] = useState(
    typeof window !== 'undefined' ? window.innerHeight : 0
  )

  useEffect(() => {
    if (typeof window === 'undefined' || !window.visualViewport) return

    const handleResize = () => {
      if (window.visualViewport) {
        setViewportHeight(window.visualViewport.height)
      }
    }

    window.visualViewport.addEventListener('resize', handleResize)
    window.visualViewport.addEventListener('scroll', handleResize)
    
    // 初期設定
    handleResize()

    return () => {
      if (window.visualViewport) {
        window.visualViewport.removeEventListener('resize', handleResize)
        window.visualViewport.removeEventListener('scroll', handleResize)
      }
    }
  },[])

  return viewportHeight
}
