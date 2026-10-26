#!/usr/bin/env node
/* eslint-disable */
/**
 * run-next.js
 * ---------------------------------------------------------------
 * Sector-Tail フロントエンド起動ランチャー
 *
 * 目的:
 *   Windows / Ubuntu (POSIX シェル) で同一挙動にするため、
 *   シェルの変数展開 ($FRONTEND_PORT) に依存せず、Node 側で
 *   .env を読み込み、引数を組み立てて next CLI を spawn する。
 *
 * 背景:
 *   従来 package.json の dev/start は
 *     dotenv -e ../.env -- cross-env-shell "next dev -p $FRONTEND_PORT"
 *   という形で書かれていたが、Ubuntu (POSIX sh) では npm が
 *   /bin/sh 経由でスクリプト文字列を実行する都合上、
 *   $FRONTEND_PORT が dotenv 注入より先にシェルで展開され、
 *   空文字になってしまっていた。
 *   結果として `next dev -p ` という形になり、
 *     error: option '-p, --port <port>' argument missing
 *   で起動できないクロスプラットフォーム不具合が発生していた。
 *
 *   このスクリプトは、上記の「シェル展開タイミング差」を回避するため、
 *   .env 読み込みも引数組み立ても Node 側で完結させる。
 *
 * 使い方:
 *   node scripts/run-next.js dev
 *   node scripts/run-next.js start
 *   node scripts/run-next.js build
 *
 *   オプション:
 *     --webpack を必要に応じて付ける（dev/build のみ）
 *
 * 環境変数:
 *   FRONTEND_PORT  : リッスンポート (省略時は 3000)
 *   FRONTEND_HOST  : リッスンホスト (省略時は next 既定 = 0.0.0.0)
 *
 * .env の読み込み元:
 *   ../.env （= リポジトリルート直下の .env）
 *   既存運用を壊さないため、このパスは固定。
 * ---------------------------------------------------------------
 */

'use strict'

const path = require('path')
const fs = require('fs')
const { spawn } = require('child_process')

// ---------------------------------------------------------------
// 0. SSOT (data/app-info.json) 同期
// ---------------------------------------------------------------
try {
  const { syncAppInfo } = require('./sync-app-info')
  syncAppInfo()
} catch (err) {
  console.error(`[run-next] Failed to sync app info: ${err.message}`)
  process.exit(1)
}

// ---------------------------------------------------------------
// 1. .env ロード（リポジトリルート直下 ../.env）
// ---------------------------------------------------------------
const ENV_PATH = path.resolve(__dirname, '..', '..', '.env')

try {
  // dotenv-cli が依存している dotenv をそのまま流用する。
  // dotenv-cli は frontend の devDependencies に入っているので
  // node_modules/dotenv は確実に解決できる。
  // ファイルが無い場合は黙ってスキップ（警告のみ）し、process.env のみで動かす。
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
// 2. サブコマンド解析
// ---------------------------------------------------------------
const argv = process.argv.slice(2)
if (argv.length === 0) {
  console.error('[run-next] サブコマンドが指定されていません (dev|start|build)')
  process.exit(1)
}

const subcommand = argv[0]
const passthrough = argv.slice(1) // ユーザーが追加で渡した引数（--webpack など）

const ALLOWED = new Set(['dev', 'start', 'build'])
if (!ALLOWED.has(subcommand)) {
  console.error(
    `[run-next] 未知のサブコマンドです: "${subcommand}" (許可: dev | start | build)`,
  )
  process.exit(1)
}

// ---------------------------------------------------------------
// 3. ポート/ホストの解決とバリデーション
// ---------------------------------------------------------------
const DEFAULT_PORT = 3000

function resolvePort() {
  const raw = process.env.FRONTEND_PORT
  // 未設定 / 空文字 → デフォルトへフォールバック
  if (raw === undefined || raw === null || String(raw).trim() === '') {
    console.warn(
      `[run-next] FRONTEND_PORT が未設定または空のため、デフォルト ${DEFAULT_PORT} を使用します。`,
    )
    return DEFAULT_PORT
  }

  const trimmed = String(raw).trim()
  const port = Number(trimmed)
  if (!Number.isInteger(port) || port <= 0 || port > 65535) {
    console.error(
      `[run-next] FRONTEND_PORT の値が不正です: "${raw}" (1〜65535 の整数を指定してください)`,
    )
    process.exit(1)
  }
  return port
}

function resolveHost() {
  const raw = process.env.FRONTEND_HOST
  if (raw === undefined || raw === null || String(raw).trim() === '') {
    return null // 未指定なら -H を付けず Next の既定挙動に任せる
  }
  return String(raw).trim()
}

const port = resolvePort()
const host = resolveHost()

// ---------------------------------------------------------------
// 4. next CLI の解決（Windows/POSIX 両対応で .bin の next を直接呼ぶ）
// ---------------------------------------------------------------
function resolveNextBin() {
  // frontend/node_modules/.bin/next(.cmd) をまず探す
  const isWin = process.platform === 'win32'
  const binName = isWin ? 'next.cmd' : 'next'
  const local = path.resolve(__dirname, '..', 'node_modules', '.bin', binName)
  if (fs.existsSync(local)) {
    return local
  }
  // 念のためのフォールバック（PATH 上の next を使う）
  return isWin ? 'next.cmd' : 'next'
}

const nextBin = resolveNextBin()

// ---------------------------------------------------------------
// 5. 引数組み立て
// ---------------------------------------------------------------
/**
 * Next.js の CLI 引数仕様:
 *   next dev   [-p <port>] [-H <host>] [--webpack ...]
 *   next start [-p <port>] [-H <host>]
 *   next build [--webpack ...]
 *
 * port/host は build には付けない。
 */
const nextArgs = [subcommand]

if (subcommand === 'dev' || subcommand === 'start') {
  nextArgs.push('-p', String(port))
  if (host) {
    nextArgs.push('-H', host)
  }
}

// ユーザーが渡した追加引数（--webpack など）を末尾に連結
for (const a of passthrough) {
  nextArgs.push(a)
}

// PORT 環境変数も冗長に渡しておく（一部ツール/ライブラリが PORT を見るため）
// またルートの .env から読み込んだ NEXT_PUBLIC_LOG_LEVEL を大文字へ正規化し、空文字時は既定値 'INFO' を補完する
const resolvedPublicLogLevel =
  (process.env.NEXT_PUBLIC_LOG_LEVEL || '').trim().toUpperCase() || 'INFO'

// ---------------------------------------------------------------
// 5.5 Next.js サーバープロセスログ出力先 (logs/server/nextjs.log) の解決
// ---------------------------------------------------------------
const REPO_ROOT = path.resolve(__dirname, '..', '..')
const ANSI_ESCAPE_RE = /\x1B\[[0-?]*[ -/]*[@-~]/g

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
          // Windows ファイルロック時はローテーションをスキップして追記継続する
        }
      }
    }
    const stream = fs.createWriteStream(logFilePath, { flags: 'a', encoding: 'utf8' })
    stream.on('error', () => {
      // ログ書き込み失敗で Next.js 本体を停止させない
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
// 6. 起動
// ---------------------------------------------------------------
const startBanner =
  `[run-next] starting: ${path.basename(nextBin)} ${nextArgs.join(' ')} ` +
  `(port=${port}${host ? `, host=${host}` : ''}, log=${nextLogPath})`
console.log(startBanner)
writeNextLogLine(`\n[${new Date().toISOString()}] ${startBanner}\n`)

const child = spawn(nextBin, nextArgs, {
  stdio: nextLogStream ? ['inherit', 'pipe', 'pipe'] : 'inherit',
  env: childEnv,
  // Windows の .cmd を spawn するため shell:true を有効化。
  // POSIX 側でも引数が配列で組み立て済みなので問題ない。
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
      // シグナル終了は同じシグナルで親も終わらせる
      process.kill(process.pid, signal)
      return
    }
    process.exit(code ?? 0)
  })
})

// 親が SIGINT/SIGTERM を受けたら子にも伝播
for (const sig of ['SIGINT', 'SIGTERM']) {
  process.on(sig, () => {
    if (!child.killed) {
      child.kill(sig)
    }
  })
}
