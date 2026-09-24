'use client'
/**
 * [今回追加] ② MFA (TOTP) セットアップ用 QR コード表示コンポーネント。
 *
 * otpauth:// URI を QR コード画像 (Data URL) に変換して表示する。
 * 生成には pure JavaScript 製の qrcode パッケージを使うため、
 * Windows / Ubuntu / Termux のいずれでも同一に動作する
 * (ネイティブバイナリや外部コマンドに依存しない)。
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
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={dataUrl}
      width={size}
      height={size}
      alt="MFA QR"
      className="rounded-xl bg-white p-2"
    />
  )
}
