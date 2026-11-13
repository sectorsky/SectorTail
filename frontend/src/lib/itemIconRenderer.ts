/**
 * EN: Client-side device-adaptive item icon rendering, glint styling, and Write-Back cache manager.
 * JA: 端末性能適応型アイテムアイコン描画、エンチャント輝き装飾、および Write-Back キャッシュマネージャ。
 */

import { playerApi } from '@/lib/api'

// Cached device capability flag
let _cachedIsLowSpec: boolean | null = null

/**
 * EN: Detect whether the current client device should run in low-spec mode to save battery and CPU.
 * JA: バッテリーおよび CPU を保護するため、現在のクライアント端末が低負荷モードで動作すべきかを判定する。
 */
export function isLowSpecDevice(): boolean {
  if (typeof window === 'undefined') return true
  if (_cachedIsLowSpec !== null) return _cachedIsLowSpec

  // 1) Small viewport (mobile phones)
  if (window.innerWidth < 640) {
    _cachedIsLowSpec = true
    return true
  }

  // 2) Low CPU cores
  if (typeof navigator.hardwareConcurrency === 'number' && navigator.hardwareConcurrency < 4) {
    _cachedIsLowSpec = true
    return true
  }

  // 3) Low memory (Device Memory API)
  const navAny = navigator as unknown as { deviceMemory?: number }
  if (typeof navAny.deviceMemory === 'number' && navAny.deviceMemory < 4) {
    _cachedIsLowSpec = true
    return true
  }

  // 4) Software-emulated WebGL check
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
    // If WebGL probe fails, assume standard mode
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
    this.serverId = serverId
    this.pending.set(item.render_hash, item)

    if (this.pending.size >= 20) {
      void this.flush()
    } else if (!this.timer) {
      this.timer = setTimeout(() => {
        void this.flush()
      }, 1000)
    }
  }

  public async flush(): Promise<void> {
    if (this.timer) {
      clearTimeout(this.timer)
      this.timer = null
    }

    if (this.pending.size === 0 || !this.serverId) return

    const batch = Array.from(this.pending.values()).slice(0, 20)
    for (const item of batch) {
      this.pending.delete(item.render_hash)
    }

    try {
      await playerApi.itemIconCacheBatch(this.serverId, batch)
    } catch {
      // Background write-back errors are non-critical and silently ignored
    }
  }
}

export const writeBackQueue = new WriteBackBatchQueue()

/**
 * EN: Reusable 64x64 offscreen canvas to avoid garbage collection spikes and high memory usage.
 * JA: GCスパイクとメモリ消費を回避するための再利用可能な64x64オフスクリーンキャンバス。
 */
let _sharedCanvas: HTMLCanvasElement | null = null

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
  textures?: Record<string, string>
  elements?: unknown[]
  tint_color?: string | null
}

/**
 * EN: Render item spec onto shared 64x64 canvas and enqueue to server Write-Back cache during idle time.
 * JA: アイドル時間に単一64x64キャンバスでアイテムを描画しサーバーWrite-Backキャッシュへ登録する。
 */
export function enqueueClientRenderSpec(
  serverId: string | number,
  spec: ClientRenderSpec
): void {
  if (isLowSpecDevice()) return
  if (!spec.render_hash) return

  const schedule =
    typeof window !== 'undefined' && 'requestIdleCallback' in window
      ? window.requestIdleCallback
      : (cb: () => void) => setTimeout(cb, 100)

  schedule(() => {
    try {
      const canvas = getSharedCanvas()
      if (!canvas) return
      const ctx = canvas.getContext('2d')
      if (!ctx) return

      ctx.clearRect(0, 0, 64, 64)
      ctx.imageSmoothingEnabled = false

      // EN: Draw primary Base64 texture onto canvas when available
      // JA: Base64 テクスチャが存在する場合にキャンバスへ描画する
      const textures = spec.textures || {}
      const firstTex = Object.values(textures)[0]
      if (firstTex && firstTex.startsWith('data:image/')) {
        const img = new Image()
        img.onload = () => {
          ctx.clearRect(0, 0, 64, 64)
          ctx.drawImage(img, 0, 0, 64, 64)
          try {
            const pngBase64 = canvas.toDataURL('image/png')
            writeBackQueue.enqueue(serverId, {
              render_hash: spec.render_hash,
              png_base64: pngBase64,
            })
          } catch {
            // Ignore canvas tainted or encoding error
          }
        }
        img.src = firstTex
      }
    } catch {
      // Non-critical background rendering fallback
    }
  })
}

/**
 * EN: Calculate Minecraft durability bar percentage and HSL color.
 * JA: Minecraft 風の耐久値バー残量割合および HSL カラーを算出する。
 */
export function getDurabilityInfo(
  damage: number | null | undefined,
  maxDamage: number | null | undefined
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
  const colorStyle = `hsl(${hue}, 100%, 42%)`

  return { percent, colorStyle }
}
