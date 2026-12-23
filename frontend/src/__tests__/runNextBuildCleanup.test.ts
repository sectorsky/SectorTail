// @vitest-environment node
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Verifies that production builds discard development route types, which would otherwise fail the type check
 *     of an in-app update when they reference deleted pages.
 * JA: 本番ビルドが開発用のルート型を破棄することを検証する。残っていると削除済みページへの参照により、
 *     アプリ内更新の型検査が失敗する。
 */

import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'

import { afterEach, beforeEach, describe, expect, it } from 'vitest'

const FRONTEND = process.cwd()

describe('run-next.js development type cleanup', () => {
  let root: string
  let staleTypes: string

  beforeEach(() => {
    root = fs.mkdtempSync(path.join(os.tmpdir(), 'sectortail-run-next-'))
    staleTypes = path.join(root, 'frontend', '.next', 'dev', 'types', 'validator.ts')
    const bin = path.join(root, 'frontend', 'node_modules', '.bin')
    for (const dir of [path.dirname(staleTypes), bin, path.join(root, 'frontend', 'scripts'), path.join(root, 'data')]) {
      fs.mkdirSync(dir, { recursive: true })
    }
    fs.writeFileSync(staleTypes, 'export {}\n')
    for (const script of ['run-next.js', 'sync-app-info.js']) {
      fs.copyFileSync(path.join(FRONTEND, 'scripts', script), path.join(root, 'frontend', 'scripts', script))
    }
    fs.copyFileSync(path.join(FRONTEND, '..', 'data', 'app-info.json'), path.join(root, 'data', 'app-info.json'))
    // EN: A stand-in CLI that exits at once keeps the test independent of a real Next.js build.
    // JA: 実際の Next.js ビルドに依存しないよう、即座に終了する代替 CLI を置く。
    fs.writeFileSync(path.join(bin, 'next'), '#!/bin/sh\nexit 0\n', { mode: 0o755 })
    fs.writeFileSync(path.join(bin, 'next.cmd'), '@exit /b 0\r\n')
  })

  afterEach(() => {
    fs.rmSync(root, { recursive: true, force: true })
  })

  function run(subcommand: string) {
    return spawnSync(process.execPath, [path.join(root, 'frontend', 'scripts', 'run-next.js'), subcommand], {
      env: { ...process.env, FRONTEND_PORT: '3000', SECTOR_TAIL_NEXT_LOG_REDIRECTED: '1' },
      encoding: 'utf8',
    })
  }

  it('removes stale types before a build and keeps them for other commands', () => {
    const started = run('start')
    expect(started.status, started.stderr).toBe(0)
    expect(fs.existsSync(staleTypes)).toBe(true)

    const built = run('build')
    expect(built.status, built.stderr).toBe(0)
    expect(fs.existsSync(path.dirname(staleTypes))).toBe(false)
  })
})
