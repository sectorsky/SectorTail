'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Pure-JavaScript QR code generator rendering OTP auth URIs into data URLs.
 * JA: ネイティブバイナリに依存せず OTP Auth URI を Data URL 画像へ変換描画する QR コードコンポーネント。
 */

import { useEffect, useState } from 'react'
import QRCode from 'qrcode'

export default function QrCode({ value, size = 168 }: { value: string; size?: number }) {
  const [dataUrl, setDataUrl] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    QRCode.toDataURL(value, { width: size, margin: 1, errorCorrectionLevel: 'M' })
      .then((url) => { if (!cancelled) setDataUrl(url) })
      .catch(() => { if (!cancelled) setDataUrl(null) })
    return () => { cancelled = true }
  }, [value, size])

  if (!dataUrl) {
    // 生成中のプレースホルダ (レイアウトのガタつき防止)
    return (
      <div
        style={{ width: size, height: size }}
        className="animate-pulse rounded-xl bg-gray-200 dark:bg-dream-surface"
      />
    )
  }
  // 白背景 + 余白を確保し、ダークモードでも認証アプリが読み取れるようにする
  return (
     
    <img
      src={dataUrl}
      width={size}
      height={size}
      alt="MFA QR"
      className="rounded-xl bg-white p-2"
    />
  )
}
