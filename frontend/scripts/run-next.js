#!/usr/bin/env node
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/* eslint-disable */
/**
 * EN: SectorTail frontend launch runner for Next.js.
 * JA: SectorTail フロントエンド起動ランチャー。
 *
 * Purpose & Rationale / 目的と設計意図:
 *   EN: Resolves .env variables, validates port/host parameters, and spawns the Next.js CLI directly
 *       within the Node.js process to ensure cross-platform parity across Windows, Ubuntu Linux,
 *       and Android Termux without depending on shell-specific variable expansions ($FRONTEND_PORT).
 *   JA: Windows / Ubuntu / Android Termux で同一挙動を担保するため、シェルの変数展開差分に依存せず
 *       Node.js 内部で .env を読み込み、引数を組み立てて next CLI を直接 spawn する。
 *
 * Usage / 使い方:
 *   node scripts/run-next.js dev
 *   node scripts/run-next.js start
 *   node scripts/run-next.js build
 */

'use strict'

const path = require('path')
const fs = require('fs')
const { spawn } = require('child_process')

// ---------------------------------------------------------------
// 0. Single Source of Truth (data/app-info.json) synchronization
// ---------------------------------------------------------------
try {
  const { syncAppInfo } = require('./sync-app-info')
  syncAppInfo()
} catch (err) {
  console.error(`[run-next] Failed to sync app info: ${err.message}`)
  process.exit(1)
}

// ---------------------------------------------------------------
// 1. Load environment configuration from repository root (.env)
// ---------------------------------------------------------------
const ENV_PATH = path.resolve(__dirname, '..', '..', '.env')

try {
  // EN: Reuse dotenv from dependencies; fallback to current process.env if .env is missing.
  // JA: 依存パッケージの dotenv を利用し、.env が存在しない場合は process.env のみで動作させる。
  if (fs.existsSync(ENV_PATH)) {
    // eslint-disable-next-line @typescript-eslint/no-var-requires
    require('dotenv').config({ path: ENV_PATH, override: false })
  } else {
    console.warn(
      `[run-next] .env not found at ${ENV_PATH} — using current process.env only.`,
    )
  }
} catch (err) {
  console.warn(
    `[run-next] failed to load .env (${ENV_PATH}): ${err && err.message ? err.message : err}`,
  )
}

// ---------------------------------------------------------------
// 2. Subcommand parsing and validation
// ---------------------------------------------------------------
const argv = process.argv.slice(2)
if (argv.length === 0) {
  console.error('[run-next] Subcommand is required: dev | start | build')
  process.exit(1)
}

const subcommand = argv[0]
const passthrough = argv.slice(1) // EN: User pass-through CLI flags (e.g. --webpack)

const ALLOWED = new Set(['dev', 'start', 'build'])
if (!ALLOWED.has(subcommand)) {
  console.error(
    `[run-next] Unknown subcommand: "${subcommand}" (allowed: dev | start | build)`,
  )
  process.exit(1)
}

// ---------------------------------------------------------------
// 3. Port and host resolution with validation
// ---------------------------------------------------------------
const DEFAULT_PORT = 3000

/**
 * EN: Resolve and validate the frontend port number from FRONTEND_PORT or default.
 * JA: FRONTEND_PORT 環境変数またはデフォルト値からポート番号を解決・検証する。
 *
 * @returns {number}
 */
function resolvePort() {
  const raw = process.env.FRONTEND_PORT
  if (raw === undefined || raw === null || String(raw).trim() === '') {
    console.warn(
      `[run-next] FRONTEND_PORT is not set; falling back to default ${DEFAULT_PORT}.`,
    )
    return DEFAULT_PORT
  }

  const trimmed = String(raw).trim()
  const port = Number(trimmed)
  if (!Number.isInteger(port) || port <= 0 || port > 65535) {
    console.error(
      `[run-next] Invalid FRONTEND_PORT value: "${raw}" (must be an integer between 1 and 65535)`,
    )
    process.exit(1)
  }
  return port
}

/**
 * EN: Resolve optional bind host from FRONTEND_HOST environment variable.
 * JA: FRONTEND_HOST 環境変数からバインドアドレスを解決する。
 *
 * @returns {string|null}
 */
function resolveHost() {
  const raw = process.env.FRONTEND_HOST
  if (raw === undefined || raw === null || String(raw).trim() === '') {
    return null
  }
  return String(raw).trim()
}

const port = resolvePort()
const host = resolveHost()

// ---------------------------------------------------------------
// 4. Resolve Next.js binary across platforms
// ---------------------------------------------------------------
/**
 * EN: Resolve the absolute path to the local Next.js CLI binary.
 * JA: ローカルの Next.js CLI バイナリの絶対パスを解決する。
 *
 * @returns {string}
 */
function resolveNextBin() {
  const isWin = process.platform === 'win32'
  const binName = isWin ? 'next.cmd' : 'next'
  const local = path.resolve(__dirname, '..', 'node_modules', '.bin', binName)
  if (fs.existsSync(local)) {
    return local
  }
  return isWin ? 'next.cmd' : 'next'
}

const nextBin = resolveNextBin()

// ---------------------------------------------------------------
// 5. Construct CLI arguments
// ---------------------------------------------------------------
const nextArgs = [subcommand]

if (subcommand === 'dev' || subcommand === 'start') {
  nextArgs.push('-p', String(port))
  if (host) {
    nextArgs.push('-H', host)
  }
}

for (const a of passthrough) {
  nextArgs.push(a)
}

// EN: Normalize client log level to uppercase, defaulting to INFO if unspecified.
// JA: クライアント向けログレベルを大文字へ正規化し、未指定時は既定値 INFO を補完する。
const resolvedPublicLogLevel =
  (process.env.NEXT_PUBLIC_LOG_LEVEL || '').trim().toUpperCase() || 'INFO'

// ---------------------------------------------------------------
// 5.5 Resolve server log destination file (logs/server/nextjs.log)
// ---------------------------------------------------------------
const REPO_ROOT = path.resolve(__dirname, '..', '..')
const ANSI_ESCAPE_RE = /\x1B\[[0-?]*[ -/]*[@-~]/g

/**
 * EN: Resolve the target file path for Next.js server logs.
 * JA: Next.js サーバープロセスログの出力先ファイルパスを解決する。
 *
 * @returns {string}
 */
function resolveNextLogPath() {
  if (process.env.SECTOR_TAIL_NEXT_LOG_FILE && process.env.SECTOR_TAIL_NEXT_LOG_FILE.trim()) {
    return path.resolve(process.env.SECTOR_TAIL_NEXT_LOG_FILE.trim())
  }
  const rawLogDir = (process.env.LOG_DIR || 'logs').trim() || 'logs'
  const baseLogDir = path.isAbsolute(rawLogDir)
    ? rawLogDir
    : path.resolve(REPO_ROOT, rawLogDir)
  return path.join(baseLogDir, 'server', 'nextjs.log')
}

/**
 * EN: Open a write stream for server logging with automatic file rotation on threshold.
 * JA: 容量閾値に応じたファイルローテーションを備えたサーバーログ書き込みストリームを開く。
 *
 * @param {string} logFilePath
 * @returns {fs.WriteStream|null}
 */
function openNextLogStream(logFilePath) {
  try {
    fs.mkdirSync(path.dirname(logFilePath), { recursive: true })
    const rawMaxBytes = Number(process.env.LOG_MAX_BYTES || 10485760)
    const maxBytes = Number.isFinite(rawMaxBytes) && rawMaxBytes > 0 ? rawMaxBytes : 10485760
    if (fs.existsSync(logFilePath)) {
      const st = fs.statSync(logFilePath)
      if (st.isFile() && st.size >= maxBytes) {
        const dateTag = new Date().toISOString().slice(0, 10)
        const dirName = path.dirname(logFilePath)
        let rotatedPath = path.join(dirName, `nextjs_${dateTag}.log`)
        let idx = 1
        while (fs.existsSync(rotatedPath)) {
          rotatedPath = path.join(dirName, `nextjs_${dateTag}.log.${idx}`)
          idx += 1
        }
        try {
          fs.renameSync(logFilePath, rotatedPath)
        } catch (_) {
          // EN: On Windows file lock, skip rename and continue appending.
          // JA: Windows ファイルロック時はローテーションをスキップして追記を継続する。
        }
      }
    }
    const stream = fs.createWriteStream(logFilePath, { flags: 'a', encoding: 'utf8' })
    stream.on('error', () => {
      // EN: Prevent logging failures from aborting the main Next.js web application.
      // JA: ログ書き込みエラーによって Next.js 本体を異常終了させない。
    })
    return stream
  } catch (err) {
    console.warn(
      `[run-next] Failed to initialize ${logFilePath}: ${err && err.message ? err.message : err}`,
    )
    return null
  }
}

const nextLogPath = resolveNextLogPath()
const alreadyRedirected = process.env.SECTOR_TAIL_NEXT_LOG_REDIRECTED === '1'
const nextLogStream = alreadyRedirected ? null : openNextLogStream(nextLogPath)

/**
 * EN: Write sanitized text lines (ANSI color codes removed) to log file stream.
 * JA: ANSI カラーコードを除去したテキスト行をログファイルストリームへ書き込む。
 *
 * @param {string} text
 */
function writeNextLogLine(text) {
  if (!nextLogStream) return
  try {
    const clean = String(text).replace(ANSI_ESCAPE_RE, '')
    nextLogStream.write(clean)
  } catch (_) {
    // ignore
  }
}

const childEnv = {
  ...process.env,
  PORT: String(port),
  NEXT_PUBLIC_LOG_LEVEL: resolvedPublicLogLevel,
  SECTOR_TAIL_NEXT_LOG_FILE: nextLogPath,
}
if (host) {
  childEnv.HOSTNAME = host
}

// ---------------------------------------------------------------
// 5.7 Synchronize development Service Worker cleanup stub
// ---------------------------------------------------------------
/**
 * EN: Write a self-unregistering Service Worker stub in dev mode so browsers purge stale production caches.
 * JA: dev 起動時にキャッシュ削除と自己登録解除を行う /sw.js スタブを配置し、ブラウザ側の残留本番キャッシュを解消する。
 */
function writeDevServiceWorkerCleanupStub() {
  const swPath = path.resolve(__dirname, '..', 'public', 'sw.js')
  const stubSource = `// Development-only Service Worker cleanup stub.
self.addEventListener('install', () => {
  self.skipWaiting()
})
self.addEventListener('activate', (event) => {
  event.waitUntil(
    (async () => {
      try {
        const keys = await caches.keys()
        await Promise.all(keys.map((key) => caches.delete(key)))
      } catch (_) {}
      try {
        await self.registration.unregister()
      } catch (_) {}
      try {
        const clients = await self.clients.matchAll({ type: 'window' })
        for (const client of clients) {
          if ('navigate' in client) {
            await client.navigate(client.url).catch(() => {})
          }
        }
      } catch (_) {}
    })(),
  )
})
`
  try {
    fs.mkdirSync(path.dirname(swPath), { recursive: true })
    // EN: Returning 200 OK with an unregistering stub ensures previously registered workers tear down cleanly.
    // JA: 404 ではなく 200 OK の自己解除スタブを配信し、ブラウザに登録済みの Service Worker を確実に停止・削除させる。
    fs.writeFileSync(swPath, stubSource, 'utf8')
  } catch (err) {
    console.warn(
      `[run-next] Failed to write dev Service Worker cleanup stub: ${err && err.message ? err.message : err}`,
    )
  }
}

if (subcommand === 'dev') {
  writeDevServiceWorkerCleanupStub()
}

// ---------------------------------------------------------------
// 5.8 Discard route types left behind by the development server
// ---------------------------------------------------------------
// EN: tsconfig.json also includes .next/dev/types, which `next build` neither refreshes nor removes. Types that still
//     reference deleted pages would fail the type check, and with it an in-app update. `next dev` regenerates them.
// JA: tsconfig.json は .next/dev/types も対象に含むが、`next build` はこれを更新も削除もしない。削除済みページを参照する
//     型が残ると型検査が失敗し、アプリ内更新も失敗するため、ビルド前に取り除く。`next dev` の起動時に再生成される。
if (subcommand === 'build') {
  try {
    fs.rmSync(path.resolve(__dirname, '..', '.next', 'dev', 'types'), { recursive: true, force: true })
  } catch (err) {
    console.warn(`[run-next] Failed to remove stale development types: ${err.message}`)
  }
}

// ---------------------------------------------------------------
// 6. Child process execution and signal forwarding
// ---------------------------------------------------------------
const startBanner =
  `[run-next] starting: ${path.basename(nextBin)} ${nextArgs.join(' ')} ` +
  `(port=${port}${host ? `, host=${host}` : ''}, log=${nextLogPath})`
console.log(startBanner)
writeNextLogLine(`\n[${new Date().toISOString()}] ${startBanner}\n`)

const child = spawn(nextBin, nextArgs, {
  stdio: nextLogStream ? ['inherit', 'pipe', 'pipe'] : 'inherit',
  env: childEnv,
  // EN: Enable shell on Windows to properly invoke .cmd executables.
  // JA: Windows 上で .cmd 実行ファイルを確実に起動するため shell:true を設定。
  shell: process.platform === 'win32',
})

if (nextLogStream && child.stdout) {
  child.stdout.on('data', (chunk) => {
    process.stdout.write(chunk)
    writeNextLogLine(chunk.toString('utf8'))
  })
}
if (nextLogStream && child.stderr) {
  child.stderr.on('data', (chunk) => {
    process.stderr.write(chunk)
    writeNextLogLine(chunk.toString('utf8'))
  })
}

/**
 * EN: Safely flush and close the logging write stream upon child termination.
 * JA: 子プロセスの終了時にログ書き込みストリームをフラッシュして正常にクローズする。
 *
 * @param {() => void} done
 */
function closeNextLogStream(done) {
  if (!nextLogStream) {
    done()
    return
  }
  try {
    nextLogStream.end(() => done())
  } catch (_) {
    done()
  }
}

child.on('error', (err) => {
  const errLine = `[run-next] failed to spawn next: ${err.message}`
  console.error(errLine)
  writeNextLogLine(`${errLine}\n`)
  closeNextLogStream(() => process.exit(1))
})

child.on('exit', (code, signal) => {
  closeNextLogStream(() => {
    if (signal) {
      process.kill(process.pid, signal)
      return
    }
    process.exit(code ?? 0)
  })
})

// EN: Propagate SIGINT and SIGTERM from parent process down to the child process.
// JA: 親プロセスが受信した SIGINT / SIGTERM シグナルを子プロセスへ伝播する。
for (const sig of ['SIGINT', 'SIGTERM']) {
  process.on(sig, () => {
    if (!child.killed) {
      child.kill(sig)
    }
  })
}
