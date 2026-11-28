'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Vector country flag icon component backed by open-source MIT SVG flags (country-flag-icons).
 * JA: MIT ライセンスのベクター国旗 SVG パッケージ (country-flag-icons) を用いた言語・地域国旗アイコンコンポーネント。
 */

import type { ComponentType } from 'react'
import { hasFlag } from 'country-flag-icons'
import * as FlagComponents from 'country-flag-icons/react/3x2'
import { YumekawaIcon } from './YumekawaIcon'

type SvgFlagComponent = ComponentType<{ className?: string; 'aria-hidden'?: boolean }>
const FLAG_REGISTRY = FlagComponents as unknown as Record<string, SvgFlagComponent | undefined>

const LANGUAGE_TO_COUNTRY_FALLBACK: Record<string, string> = {
  EN: 'US',
  JA: 'JP',
  ZH: 'CN',
  KO: 'KR',
  UK: 'UA',
  CS: 'CZ',
  VI: 'VN',
  HE: 'IL',
  EL: 'GR',
  DA: 'DK',
  SV: 'SE',
  NB: 'NO',
  FA: 'IR',
  AR: 'SA',
  HI: 'IN',
}

/**
 * EN: Resolve an ISO 3166-1 alpha-2 country code supported by country-flag-icons from a locale identifier.
 * JA: ロケールコード (例: ja_JP, en_US) から country-flag-icons が対応する国コードを解決します。
 */
export function resolveCountryCode(localeCode: string): string | null {
  if (!localeCode) return null
  const regionMatch = localeCode.match(/[-_]([a-zA-Z]{2})$/)
  let country = regionMatch
    ? regionMatch[1].toUpperCase()
    : localeCode.slice(0, 2).toUpperCase()

  if (!regionMatch && LANGUAGE_TO_COUNTRY_FALLBACK[country]) {
    country = LANGUAGE_TO_COUNTRY_FALLBACK[country]
  } else if (country === 'EN') {
    country = 'US'
  } else if (country === 'JA') {
    country = 'JP'
  }

  return country.length === 2 && hasFlag(country) ? country : null
}

/**
 * EN: Props for the CountryFlagIcon vector renderer.
 * JA: CountryFlagIcon ベクター国旗コンポーネントのプロパティ。
 */
interface CountryFlagIconProps {
  /** EN: Locale identifier such as ja_JP or en_US. JA: ja_JP / en_US 等の言語・ロケールコード。 */
  code: string
  /** EN: Preset pill dimensions matching trigger or modal row contexts. JA: 表示コンテキストに応じたサイズ区分。 */
  size?: 'sm' | 'md' | 'lg'
  /** EN: Optional CSS utility classes. JA: 追加適用する CSS クラス。 */
  className?: string
}

/**
 * EN: Render a crisp 3:2 vector country flag inside a soft rounded frame, falling back to a globe icon.
 * JA: 角丸フレーム付きの 3:2 ベクター国旗 SVG を描画し、未定義ロケール時は地球ベクターへフォールバックします。
 */
export function CountryFlagIcon({ code, size = 'md', className = '' }: CountryFlagIconProps) {
  const country = resolveCountryCode(code)
  const FlagSvg = country ? FLAG_REGISTRY[country] : undefined

  const sizeMap = {
    sm: 'w-5 h-3.5',
    md: 'w-7 h-[19px]',
    lg: 'w-8 h-[22px]',
  }[size]

  const globeSize = size === 'sm' ? 16 : size === 'lg' ? 22 : 18

  if (!FlagSvg) {
    return (
      <span className={`inline-flex items-center justify-center shrink-0 ${className}`}>
        <YumekawaIcon name="globe" tone="blue" size={globeSize} />
      </span>
    )
  }

  return (
    <span
      className={`inline-flex items-center justify-center overflow-hidden rounded-md border border-pastel-blue/40 dark:border-dream-border shadow-xs shrink-0 ${sizeMap} ${className}`}
      aria-hidden="true"
    >
      <FlagSvg className="w-full h-full object-cover block" aria-hidden />
    </span>
  )
}
