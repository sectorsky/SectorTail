'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Decorative mascot used only on first-run, empty, and completion screens.
 *     The artwork has its own terms (public/images/cast/LICENSE.md), so derived builds may ship without it;
 *     the app logo is shown when a file is missing.
 * JA: 初回案内・空の画面・完了画面だけで使う装飾用のキャラクター。
 *     画像には別の利用条件（public/images/cast/LICENSE.ja.md）があり、派生版には含まれないことがある。
 *     ファイルがない場合はアプリのロゴを表示する。
 */
import { useState } from 'react'
import { appInfo } from '@/lib/appInfo'
import { cn } from '@/lib/utils'

export type CastPose = 'wave' | 'point' | 'carry' | 'puzzled' | 'finale' | 'walker'

const SIZES: Record<CastPose, { width: number; height: number }> = {
  wave: { width: 600, height: 693 },
  point: { width: 600, height: 693 },
  carry: { width: 600, height: 693 },
  puzzled: { width: 600, height: 693 },
  finale: { width: 2400, height: 760 },
  walker: { width: 128, height: 148 },
}

export default function CastImage({ pose, className }: { pose: CastPose; className?: string }) {
  const [missing, setMissing] = useState(false)
  const { width, height } = SIZES[pose]
  return (
    <img
      src={missing ? appInfo.logo : `/images/cast/${pose}.webp`}
      alt=""
      width={width}
      height={height}
      onError={() => setMissing(true)}
      className={cn('pointer-events-none h-auto select-none object-contain', missing && 'max-w-24', className)}
    />
  )
}
