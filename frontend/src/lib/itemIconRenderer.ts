// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Client-side device-adaptive item icon rendering, durability calculation, and Write-Back cache manager.
 * JA: 端末性能適応型アイテムアイコン描画、耐久値算出、および Write-Back キャッシュマネージャ。
 */

import { playerApi } from '@/lib/api'
import { render3dElementsOnCanvas, type RenderElementSpec } from '@/lib/itemProjection3d'

let _cachedIsLowSpec: boolean | null = null

/**
 * EN: Detect whether the current client device should run in low-spec mode to save battery and CPU.
 * JA: バッテリーおよび CPU を保護するため、現在のクライアント端末が低負荷モードで動作すべきかを判定する。
 */
export function isLowSpecDevice(): boolean {
  if (typeof window === 'undefined') return true
  if (_cachedIsLowSpec !== null) return _cachedIsLowSpec

  if (window.innerWidth < 640) {
    _cachedIsLowSpec = true
    return true
  }
  if (typeof navigator.hardwareConcurrency === 'number' && navigator.hardwareConcurrency < 4) {
    _cachedIsLowSpec = true
    return true
  }
  const navAny = navigator as unknown as { deviceMemory?: number }
  if (typeof navAny.deviceMemory === 'number' && navAny.deviceMemory < 4) {
    _cachedIsLowSpec = true
    return true
  }

  try {
    const canvas = document.createElement('canvas')
    const gl = (canvas.getContext('webgl') || canvas.getContext('experimental-webgl')) as WebGLRenderingContext | null
    if (gl) {
      const debugInfo = gl.getExtension('WEBGL_debug_renderer_info')
      if (debugInfo) {
        const renderer = (gl.getParameter(debugInfo.UNMASKED_RENDERER_WEBGL) || '').toString().toLowerCase()
        if (
          renderer.includes('swiftshader') ||
          renderer.includes('llvmpipe') ||
          renderer.includes('basic render') ||
          renderer.includes('software')
        ) {
          _cachedIsLowSpec = true
          return true
        }
      }
    }
  } catch {
    // WebGL probe unavailable; keep standard capability
  }

  _cachedIsLowSpec = false
  return false
}

export interface WriteBackItem {
  render_hash: string
  png_base64: string
}

/**
 * EN: Singleton queue batching client-rendered icons and writing them back to the server cache.
 * JA: クライアント描画アイコンをバッチ集約し、サーバーキャッシュへ Write-Back 保存するシングルトンキュー。
 */
class WriteBackBatchQueue {
  private pending: Map<string, WriteBackItem> = new Map()
  private serverId: string | number = ''
  private timer: ReturnType<typeof setTimeout> | null = null

  public enqueue(serverId: string | number, item: WriteBackItem): void {
    if (this.serverId && this.serverId !== serverId && this.pending.size > 0) {
      void this.flush()
    }
    this.serverId = serverId
    this.pending.set(item.render_hash, item)

    if (this.pending.size >= 20) {
      void this.flush()
    } else if (!this.timer) {
      this.timer = setTimeout(() => {
        void this.flush()
      }, 800)
    }
  }

  public async flush(): Promise<void> {
    if (this.timer) {
      clearTimeout(this.timer)
      this.timer = null
    }
    if (this.pending.size === 0 || !this.serverId) return

    const targetServerId = this.serverId
    const batch = Array.from(this.pending.values()).slice(0, 20)
    for (const item of batch) {
      this.pending.delete(item.render_hash)
    }
    try {
      await playerApi.itemIconCacheBatch(targetServerId, batch)
    } catch {
      // Non-critical background write-back errors are safely ignored
    }
  }
}

export const writeBackQueue = new WriteBackBatchQueue()

let _sharedCanvas: HTMLCanvasElement | null = null
const _clientRenderCache = new Map<string, Promise<string | null>>()

function getSharedCanvas(): HTMLCanvasElement | null {
  if (typeof document === 'undefined') return null
  if (!_sharedCanvas) {
    _sharedCanvas = document.createElement('canvas')
    _sharedCanvas.width = 64
    _sharedCanvas.height = 64
  }
  return _sharedCanvas
}

export interface ClientRenderSpec {
  render_hash: string
  model_type?: string
  textures?: Record<string, string>
  elements?: RenderElementSpec[]
  layer_tints?: Record<string, string>
  tint_color?: string | null
}

function loadDataUrlImage(dataUrl: string): Promise<HTMLImageElement | null> {
  return new Promise((resolve) => {
    const img = new Image()
    img.onload = () => resolve(img)
    img.onerror = () => resolve(null)
    img.src = dataUrl
  })
}

async function renderSpecToDataUrl(spec: ClientRenderSpec): Promise<string | null> {
  if (spec.model_type === 'obj') return null
  if (spec.elements && spec.elements.length > 48) return null
  const canvas = getSharedCanvas()
  if (!canvas) return null
  const ctx = canvas.getContext('2d')
  if (!ctx) return null

  const textures = spec.textures || {}
  const imgMap = new Map<string, HTMLImageElement>()
  await Promise.all(
    Object.entries(textures).map(async ([k, src]) => {
      if (typeof src === 'string' && src.startsWith('data:image/')) {
        const img = await loadDataUrlImage(src)
        if (img) imgMap.set(k, img)
      }
    }),
  )
  if (imgMap.size === 0) return null

  const tints: Record<number, string> = {}
  for (const [k, val] of Object.entries(spec.layer_tints || {})) {
    const idx = Number(k)
    if (!Number.isNaN(idx) && val) tints[idx] = val
  }
  if (spec.tint_color) tints[0] = spec.tint_color

  ctx.clearRect(0, 0, 64, 64)
  ctx.imageSmoothingEnabled = false

  if (spec.elements && spec.elements.length > 0) {
    const ok = render3dElementsOnCanvas(ctx, spec.elements, textures, imgMap, tints)
    if (!ok) return null
  } else {
    const layerEntries: Array<{ idx: number; img: HTMLImageElement }> = []
    for (let i = 0; i < 8; i++) {
      const img = imgMap.get(`layer${i}`)
      if (img) layerEntries.push({ idx: i, img })
    }
    if (layerEntries.length === 0) {
      const firstImg = imgMap.get('primary') || imgMap.values().next().value
      if (firstImg) layerEntries.push({ idx: 0, img: firstImg })
    }
    if (layerEntries.length === 0) return null
    for (const { idx, img } of layerEntries) {
      const tw = img.naturalWidth
      const frame = img.naturalHeight > tw && img.naturalHeight % tw === 0 ? tw : img.naturalHeight
      const tintHex = tints[idx]
      if (tintHex && /^#?[0-9a-f]{6}$/i.test(tintHex)) {
        const tmp = document.createElement('canvas')
        tmp.width = 64
        tmp.height = 64
        const tctx = tmp.getContext('2d')
        if (tctx) {
          tctx.imageSmoothingEnabled = false
          tctx.drawImage(img, 0, 0, tw, frame, 0, 0, 64, 64)
          const h = tintHex.replace('#', '')
          const tr = parseInt(h.slice(0, 2), 16) / 255
          const tg = parseInt(h.slice(2, 4), 16) / 255
          const tb = parseInt(h.slice(4, 6), 16) / 255
          const pixels = tctx.getImageData(0, 0, 64, 64)
          const d = pixels.data
          for (let i = 0; i < d.length; i += 4) {
            d[i] = Math.round(d[i] * tr)
            d[i + 1] = Math.round(d[i + 1] * tg)
            d[i + 2] = Math.round(d[i + 2] * tb)
          }
          tctx.putImageData(pixels, 0, 0)
          ctx.drawImage(tmp, 0, 0)
          continue
        }
      }
      ctx.drawImage(img, 0, 0, tw, frame, 0, 0, 64, 64)
    }
  }

  try {
    return canvas.toDataURL('image/png')
  } catch {
    return null
  }
}

/**
 * EN: Render item spec onto shared 64x64 canvas and enqueue to server Write-Back cache during idle time.
 * JA: アイドル時間に単一64x64キャンバスでアイテムを描画しサーバーWrite-Backキャッシュへ登録する。
 */
export function enqueueClientRenderSpec(serverId: string | number, spec: ClientRenderSpec): void {
  if (isLowSpecDevice() || !spec.render_hash) return
  void renderSpecToDataUrl(spec).then((pngBase64) => {
    if (pngBase64) {
      writeBackQueue.enqueue(serverId, { render_hash: spec.render_hash, png_base64: pngBase64 })
    }
  })
}

/**
 * EN: Fetch render specification once per (serverId, renderHash), render 64x64 PNG client-side, and write back to server cache.
 * JA: 未キャッシュアイテムのレンダースペックを重複排除付きで取得し、クライアント側で 64x64 PNG 描画してサーバーへ Write-Back 保存する。
 */
export function requestClientRenderedIcon(params: {
  serverId: string | number
  namespace: string
  itemName: string
  renderHash: string
  tintColor?: string | null
}): Promise<string | null> {
  if (isLowSpecDevice() || !params.renderHash) return Promise.resolve(null)
  const key = `${params.serverId}:${params.renderHash}`
  const existing = _clientRenderCache.get(key)
  if (existing) return existing

  const task = (async () => {
    try {
      const res = await playerApi.itemRenderSpec(params.serverId, params.namespace, params.itemName)
      const dataUrl = await renderSpecToDataUrl({
        ...(res.data || {}),
        render_hash: params.renderHash,
        tint_color: params.tintColor ?? null,
      })
      if (dataUrl) {
        writeBackQueue.enqueue(params.serverId, { render_hash: params.renderHash, png_base64: dataUrl })
      }
      return dataUrl
    } catch {
      return null
    }
  })()

  if (_clientRenderCache.size >= 200) {
    const oldest = _clientRenderCache.keys().next().value
    if (oldest) _clientRenderCache.delete(oldest)
  }
  _clientRenderCache.set(key, task)
  return task
}

/**
 * EN: Calculate Minecraft durability bar percentage and HSL color.
 * JA: Minecraft 風の耐久値バー残量割合および HSL カラーを算出する。
 */
export function getDurabilityInfo(
  damage: number | null | undefined,
  maxDamage: number | null | undefined,
): { percent: number; colorStyle: string } | null {
  if (damage == null || maxDamage == null || maxDamage <= 0 || damage <= 0) {
    return null
  }
  const remaining = Math.max(0, maxDamage - damage)
  const ratio = Math.max(0, Math.min(1, remaining / maxDamage))
  const percent = Math.round(ratio * 100)
  // EN: Minecraft durability bar color transitions from green (120deg) to red (0deg).
  // JA: Minecraft 耐久値バーは緑(120度)から赤(0度)へ遷移する固有仕様 (design-allow: minecraft durability bar).
  const hue = Math.round(ratio * 120)
  return { percent, colorStyle: `hsl(${hue}, 100%, 42%)` }
}
