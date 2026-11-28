// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Client-side image resizing utility converting user images to 64x64 PNG format via HTML5 Canvas.
 * JA: HTML5 Canvas を用いて任意の画像ファイルを 64x64 PNG 形式へ中央クロップ変換するユーティリティ。
 */

export interface ResizeOptions {
  /**
   * EN: Target square size in pixels (default: 64).
   * JA: 変換先の正方形サイズ（ピクセル単位、規定値: 64）。
   */
  size?: number
  /**
   * EN: Output MIME type for exported blob (default: image/png).
   * JA: エクスポートする Blob の MIME タイプ（規定値: image/png）。
   */
  mimeType?: string
}

/**
 * EN: Load an image File or Blob and center-crop resize it to a 64x64 PNG Blob.
 * JA: 画像 File または Blob を読み込み、アスペクト比を維持した中央クロップで 64x64 PNG Blob へ変換する。
 */
export function resizeImageToPngBlob(
  file: File | Blob,
  options: ResizeOptions = {},
): Promise<Blob> {
  const size = options.size ?? 64
  const mimeType = options.mimeType ?? 'image/png'

  return new Promise<Blob>((resolve, reject) => {
    if (!file || !file.type.startsWith('image/')) {
      reject(new Error('Invalid image file format'))
      return
    }

    const objectUrl = URL.createObjectURL(file)
    const img = new Image()

    img.onload = () => {
      try {
        URL.revokeObjectURL(objectUrl)
        const canvas = document.createElement('canvas')
        canvas.width = size
        canvas.height = size
        const ctx = canvas.getContext('2d')

        if (!ctx) {
          reject(new Error('Canvas 2D context unavailable'))
          return
        }

        // EN: Calculate center-crop scale factor and offsets to achieve cover fitting.
        // JA: 画像全体を余白なく収める（cover）ための中央クロップ倍率とオフセットを計算。
        const scale = Math.max(size / img.width, size / img.height)
        const scaledWidth = img.width * scale
        const scaledHeight = img.height * scale
        const offsetX = (size - scaledWidth) / 2
        const offsetY = (size - scaledHeight) / 2

        ctx.imageSmoothingEnabled = true
        ctx.imageSmoothingQuality = 'high'
        ctx.drawImage(img, offsetX, offsetY, scaledWidth, scaledHeight)

        canvas.toBlob((blob) => {
          if (!blob) {
            reject(new Error('Failed to encode canvas to blob'))
            return
          }
          resolve(blob)
        }, mimeType)
      } catch (err) {
        reject(err)
      }
    }

    img.onerror = () => {
      URL.revokeObjectURL(objectUrl)
      reject(new Error('Failed to decode image data'))
    }

    img.src = objectUrl
  })
}
