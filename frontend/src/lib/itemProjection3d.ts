// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Browser-side 3D isometric cuboid projection, element rotation math, and Canvas 2D affine texturing.
 * JA: ブラウザ側での 3D 等角投影計算、モデル要素回転変換、および Canvas 2D アフィンテクスチャ描画モジュール。
 */

export interface RenderFaceSpec {
  texture: string
  uv?: number[]
  rotation?: number
  tintindex?: number | null
  vertices?: number[][] | null
}

export interface RenderRotationSpec {
  origin?: number[]
  axis?: string
  angle?: number
  rescale?: boolean
}

export interface RenderElementSpec {
  from: number[]
  to: number[]
  faces: Record<string, RenderFaceSpec>
  rotation?: RenderRotationSpec | null
}

const RAD_Y = (225 * Math.PI) / 180
const COS_Y = Math.cos(RAD_Y)
const SIN_Y = Math.sin(RAD_Y)
const RAD_X = (30 * Math.PI) / 180
const COS_X = Math.cos(RAD_X)
const SIN_X = Math.sin(RAD_X)

const FACE_NORMALS: Record<string, [number, number, number]> = {
  up: [0, 1, 0],
  down: [0, -1, 0],
  north: [0, 0, -1],
  south: [0, 0, 1],
  west: [-1, 0, 0],
  east: [1, 0, 0],
}

type Pt3 = [number, number, number]
type Pt2 = [number, number]

function rotateElementPoint(pt: Pt3, rot?: RenderRotationSpec | null): Pt3 {
  if (!rot || !rot.angle || Math.abs(rot.angle) < 1e-6) return pt
  const axis = (rot.axis || '').toLowerCase()
  if (axis !== 'x' && axis !== 'y' && axis !== 'z') return pt
  const origin = rot.origin && rot.origin.length >= 3 ? rot.origin : [8, 8, 8]
  const [ox, oy, oz] = [Number(origin[0]), Number(origin[1]), Number(origin[2])]
  let dx = pt[0] - ox
  let dy = pt[1] - oy
  let dz = pt[2] - oz
  const rad = (Number(rot.angle) * Math.PI) / 180
  const c = Math.cos(rad)
  const s = Math.sin(rad)
  const scaleFactor = rot.rescale && Math.abs(c) > 1e-3 ? 1 / Math.abs(c) : 1

  if (axis === 'x') {
    dy *= scaleFactor
    dz *= scaleFactor
    return [ox + dx, oy + (dy * c - dz * s), oz + (dy * s + dz * c)]
  }
  if (axis === 'y') {
    dx *= scaleFactor
    dz *= scaleFactor
    return [ox + (dx * c + dz * s), oy + dy, oz + (-dx * s + dz * c)]
  }
  dx *= scaleFactor
  dy *= scaleFactor
  return [ox + (dx * c - dy * s), oy + (dx * s + dy * c), oz + dz]
}

function rotateElementNormal(n: Pt3, rot?: RenderRotationSpec | null): Pt3 {
  if (!rot || !rot.angle || Math.abs(rot.angle) < 1e-6) return n
  const axis = (rot.axis || '').toLowerCase()
  if (axis !== 'x' && axis !== 'y' && axis !== 'z') return n
  const rad = (Number(rot.angle) * Math.PI) / 180
  const c = Math.cos(rad)
  const s = Math.sin(rad)
  const [nx, ny, nz] = n
  let rx = nx
  let ry = ny
  let rz = nz
  if (axis === 'x') {
    ry = ny * c - nz * s
    rz = ny * s + nz * c
  } else if (axis === 'y') {
    rx = nx * c + nz * s
    rz = -nx * s + nz * c
  } else {
    rx = nx * c - ny * s
    ry = nx * s + ny * c
  }
  const len = Math.hypot(rx, ry, rz) || 1
  return [rx / len, ry / len, rz / len]
}

function projectPoint(pt: Pt3, center: Pt3, scale: number): [number, number, number] {
  const dx = pt[0] - center[0]
  const dy = pt[1] - center[1]
  const dz = pt[2] - center[2]
  const x1 = dx * COS_Y + dz * SIN_Y
  const z1 = -dx * SIN_Y + dz * COS_Y
  const y2 = dy * COS_X - z1 * SIN_X
  const z2 = dy * SIN_X + z1 * COS_X
  return [32 + x1 * scale, 32 - y2 * scale, z2]
}

function computeCameraFit(elements: RenderElementSpec[]): { center: Pt3; scale: number } {
  let minX = Infinity, maxX = -Infinity
  let minY = Infinity, maxY = -Infinity
  let minZ = Infinity, maxZ = -Infinity
  for (const el of elements) {
    const f = el.from || [0, 0, 0]
    const t = el.to || [16, 16, 16]
    for (const cx of [f[0], t[0]]) {
      for (const cy of [f[1], t[1]]) {
        for (const cz of [f[2], t[2]]) {
          const p = rotateElementPoint([cx, cy, cz], el.rotation)
          minX = Math.min(minX, p[0]); maxX = Math.max(maxX, p[0])
          minY = Math.min(minY, p[1]); maxY = Math.max(maxY, p[1])
          minZ = Math.min(minZ, p[2]); maxZ = Math.max(maxZ, p[2])
        }
      }
    }
  }
  if (minX >= -0.5 && maxX <= 16.5 && minY >= -0.5 && maxY <= 16.5 && minZ >= -0.5 && maxZ <= 16.5) {
    return { center: [8, 8, 8], scale: 1.75 }
  }
  const center: Pt3 = [(minX + maxX) / 2, (minY + maxY) / 2, (minZ + maxZ) / 2]
  const pts: number[][] = []
  for (const x of [minX, maxX]) {
    for (const y of [minY, maxY]) {
      for (const z of [minZ, maxZ]) {
        pts.push(projectPoint([x, y, z], center, 1))
      }
    }
  }
  const spanX = Math.max(...pts.map((p) => p[0])) - Math.min(...pts.map((p) => p[0]))
  const spanY = Math.max(...pts.map((p) => p[1])) - Math.min(...pts.map((p) => p[1]))
  return { center, scale: Math.min(1.75, 52 / Math.max(spanX, spanY, 1e-6)) }
}

function cuboidFaceCorners(f: number[], t: number[], face: string): Pt3[] {
  const [x0, y0, z0] = f
  const [x1, y1, z1] = t
  switch (face) {
    case 'up': return [[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]]
    case 'down': return [[x0, y0, z1], [x1, y0, z1], [x1, y0, z0], [x0, y0, z0]]
    case 'north': return [[x1, y1, z0], [x0, y1, z0], [x0, y0, z0], [x1, y0, z0]]
    case 'south': return [[x0, y1, z1], [x1, y1, z1], [x1, y0, z1], [x0, y0, z1]]
    case 'west': return [[x0, y1, z0], [x0, y1, z1], [x0, y0, z1], [x0, y0, z0]]
    case 'east': return [[x1, y1, z1], [x1, y1, z0], [x1, y0, z0], [x1, y0, z1]]
    default: return [[x0, y1, z1], [x1, y1, z1], [x1, y0, z1], [x0, y0, z1]]
  }
}

function affineFromTriangles(src: Pt2[], dst: Pt2[]): [number, number, number, number, number, number] | null {
  const [[sx0, sy0], [sx1, sy1], [sx2, sy2]] = src
  const [[dx0, dy0], [dx1, dy1], [dx2, dy2]] = dst
  const det = sx0 * (sy1 - sy2) + sx1 * (sy2 - sy0) + sx2 * (sy0 - sy1)
  if (Math.abs(det) < 1e-6) return null
  const a00 = (sy1 - sy2) / det, a01 = (sy2 - sy0) / det, a02 = (sy0 - sy1) / det
  const a10 = (sx2 - sx1) / det, a11 = (sx0 - sx2) / det, a12 = (sx1 - sx0) / det
  const a20 = (sx1 * sy2 - sx2 * sy1) / det, a21 = (sx2 * sy0 - sx0 * sy2) / det, a22 = (sx0 * sy1 - sx1 * sy0) / det
  return [
    a00 * dx0 + a01 * dx1 + a02 * dx2,
    a00 * dy0 + a01 * dy1 + a02 * dy2,
    a10 * dx0 + a11 * dx1 + a12 * dx2,
    a10 * dy0 + a11 * dy1 + a12 * dy2,
    a20 * dx0 + a21 * dx1 + a22 * dx2,
    a20 * dy0 + a21 * dy1 + a22 * dy2,
  ]
}

export function resolveTextureImage(
  ref: string,
  texMap: Record<string, string>,
  imgMap: Map<string, HTMLImageElement>,
): HTMLImageElement | null {
  let cur = ref
  const seen = new Set<string>()
  while (cur.startsWith('#')) {
    const key = cur.slice(1)
    if (seen.has(key) || !(key in texMap)) break
    seen.add(key)
    cur = texMap[key]
  }
  const clean = cur.replace(/^#/, '')
  return imgMap.get(clean) || imgMap.get(cur) || imgMap.get('primary') || null
}

/**
 * EN: Project and rasterize standard 3D Minecraft cuboid elements onto a 64x64 Canvas 2D context.
 * JA: 標準の Minecraft 3D 直方体要素（要素回転・シェーディング・UVアフィン変換込み）を 64x64 Canvas へ描画する。
 */
export function render3dElementsOnCanvas(
  ctx: CanvasRenderingContext2D,
  elements: RenderElementSpec[],
  texMap: Record<string, string>,
  imgMap: Map<string, HTMLImageElement>,
  tints: Record<number, string>,
): boolean {
  const { center, scale } = computeCameraFit(elements)
  interface DrawFace {
    pts: Pt2[]
    depth: number
    lighting: number
    face: RenderFaceSpec
  }
  const faces: DrawFace[] = []

  for (const el of elements) {
    for (const [fname, fdef] of Object.entries(el.faces || {})) {
      if (fdef.vertices && fdef.vertices.length > 0) return false
      const norm = FACE_NORMALS[fname.toLowerCase()]
      if (!norm) continue
      const wn = rotateElementNormal(norm, el.rotation)
      const y1 = wn[1]
      const z1 = -wn[0] * SIN_Y + wn[2] * COS_Y
      const rotZ = y1 * SIN_X + z1 * COS_X
      if (rotZ <= 0) continue
      const corners = cuboidFaceCorners(el.from, el.to, fname.toLowerCase())
      const proj = corners.map((c) => projectPoint(rotateElementPoint(c, el.rotation), center, scale))
      const depth = proj.reduce((s, p) => s + p[2], 0) / proj.length
      const light = 0.8 * (wn[2] * wn[2]) + 0.6 * (wn[0] * wn[0]) + (wn[1] >= 0 ? 1 : 0.5) * (wn[1] * wn[1])
      faces.push({ pts: proj.map((p) => [p[0], p[1]]), depth, lighting: light, face: fdef })
    }
  }

  faces.sort((a, b) => a.depth - b.depth)
  let drewAny = false
  const tmpCanvas = document.createElement('canvas')
  tmpCanvas.width = 32
  tmpCanvas.height = 32
  const tctx = tmpCanvas.getContext('2d')

  for (const item of faces) {
    const img = resolveTextureImage(item.face.texture || '#texture', texMap, imgMap)
    if (!img || img.naturalWidth <= 0) continue
    const uv = item.face.uv && item.face.uv.length >= 4 ? item.face.uv : [0, 0, 16, 16]
    const tw = img.naturalWidth
    const th = img.naturalHeight > img.naturalWidth && img.naturalHeight % img.naturalWidth === 0
      ? img.naturalWidth : img.naturalHeight
    const px0 = Math.max(0, Math.min(tw - 1, Math.round((Math.min(uv[0], uv[2]) / 16) * tw)))
    const py0 = Math.max(0, Math.min(th - 1, Math.round((Math.min(uv[1], uv[3]) / 16) * th)))
    const pw = Math.max(1, Math.min(tw - px0, Math.round((Math.max(uv[0], uv[2]) / 16) * tw) - px0))
    const ph = Math.max(1, Math.min(th - py0, Math.round((Math.max(uv[1], uv[3]) / 16) * th) - py0))
    const mat = affineFromTriangles([[0, 0], [pw, 0], [pw, ph]], [item.pts[0], item.pts[1], item.pts[2]])
    if (!mat || !tctx) continue

    tmpCanvas.width = pw
    tmpCanvas.height = ph
    tctx.clearRect(0, 0, pw, ph)
    tctx.imageSmoothingEnabled = false
    tctx.drawImage(img, px0, py0, pw, ph, 0, 0, pw, ph)

    const tIdx = item.face.tintindex
    const tintHex = tIdx != null && tIdx >= 0 ? tints[tIdx] : undefined
    const pixels = tctx.getImageData(0, 0, pw, ph)
    const d = pixels.data
    let tr = 1, tg = 1, tb = 1
    if (tintHex && /^#?[0-9a-f]{6}$/i.test(tintHex)) {
      const h = tintHex.replace('#', '')
      tr = parseInt(h.slice(0, 2), 16) / 255
      tg = parseInt(h.slice(2, 4), 16) / 255
      tb = parseInt(h.slice(4, 6), 16) / 255
    }
    for (let i = 0; i < d.length; i += 4) {
      d[i] = Math.min(255, Math.round(d[i] * item.lighting * tr))
      d[i + 1] = Math.min(255, Math.round(d[i + 1] * item.lighting * tg))
      d[i + 2] = Math.min(255, Math.round(d[i + 2] * item.lighting * tb))
    }
    tctx.putImageData(pixels, 0, 0)

    ctx.save()
    ctx.imageSmoothingEnabled = false
    ctx.beginPath()
    ctx.moveTo(item.pts[0][0], item.pts[0][1])
    for (let k = 1; k < item.pts.length; k++) ctx.lineTo(item.pts[k][0], item.pts[k][1])
    ctx.closePath()
    ctx.clip()
    ctx.setTransform(mat[0], mat[1], mat[2], mat[3], mat[4], mat[5])
    ctx.drawImage(tmpCanvas, 0, 0)
    ctx.restore()
    drewAny = true
  }
  return drewAny
}
