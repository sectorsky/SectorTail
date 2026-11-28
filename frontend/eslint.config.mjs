// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: ESLint flat configuration for SectorTail Next.js frontend application.
 * JA: SectorTail Next.js フロントエンドアプリケーション向け ESLint 設定。
 */
import nextVitals from 'eslint-config-next/core-web-vitals'
import nextTypescript from 'eslint-config-next/typescript'

/**
 * EN: Strip conflicting react/* rules from Next.js defaults to allow fine-grained linting.
 * JA: 競合を防ぐため Next.js の既定設定から react/* 規則を除外する。
 */
const stripReactRules = (config) => {
  if (!config?.rules) {
    return config
  }

  const rules = Object.fromEntries(
    Object.entries(config.rules).filter(([ruleName]) => !ruleName.startsWith('react/')),
  )

  return {
    ...config,
    rules,
  }
}

export default [
  {
    ignores: ['.next/**', 'out/**', 'build/**', 'next-env.d.ts', 'public/sw.js', 'playwright-report/**', 'test-results/**', 'eslint.config.mjs', 'next.config.js'],
  },
  ...nextVitals.map(stripReactRules),
  ...nextTypescript.map(stripReactRules),
  {
    rules: {
      '@typescript-eslint/no-explicit-any': 'off',
      '@typescript-eslint/no-unused-vars': 'warn',
      '@typescript-eslint/no-unused-expressions': 'warn',
      '@next/next/no-img-element': 'off',
      'react-hooks/exhaustive-deps': 'warn',
      'react-hooks/immutability': 'off',
      'react-hooks/set-state-in-effect': 'off',
      'react-hooks/static-components': 'off',
      '@typescript-eslint/ban-ts-comment': 'off',
    },
  },
]
