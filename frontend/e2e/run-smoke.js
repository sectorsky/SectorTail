'use strict'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Self-contained Playwright smoke test orchestrator launching isolated backend, Next.js frontend, and reverse proxy.
 * JA: 隔離されたバックエンド・Next.js・同一オリジンプロキシを起動し Playwright E2E スモークテストを実行するランナー。
 */

const crypto = require('node:crypto')
const fs = require('node:fs')
const http = require('node:http')
const net = require('node:net')
const os = require('node:os')
const path = require('node:path')
const { execFileSync, spawn } = require('node:child_process')

const FRONTEND_DIR = path.resolve(__dirname, '..')
const REPO_ROOT = path.resolve(FRONTEND_DIR, '..')
const BACKEND_DIR = path.join(REPO_ROOT, 'backend')

/**
 * EN: Allocate an unused ephemeral TCP port bound to 127.0.0.1.
 * JA: 127.0.0.1 上で空きエフェメラル TCP ポートを動的に確保する。
 */
function allocateFreePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer()
    server.unref()
    server.on('error', reject)
    server.listen(0, '127.0.0.1', () => {
      const addr = server.address()
      const port = typeof addr === 'object' && addr ? addr.port : 0
      server.close(() => resolve(port))
    })
  })
}

/**
 * EN: Locate a Python interpreter that can import uvicorn across virtualenv and system PATH.
 * JA: 仮想環境およびシステム PATH から uvicorn を起動可能な Python 実行ファイルを解決する。
 */
function resolvePythonExecutable() {
  const candidates = []
  if (process.env.E2E_PYTHON) candidates.push(process.env.E2E_PYTHON)
  if (process.platform === 'win32') {
    candidates.push(path.join(REPO_ROOT, '.venv', 'Scripts', 'python.exe'))
    candidates.push(path.join(BACKEND_DIR, '.venv', 'Scripts', 'python.exe'))
    candidates.push('python')
  } else {
    candidates.push(path.join(REPO_ROOT, '.venv', 'bin', 'python'))
    candidates.push(path.join(BACKEND_DIR, '.venv', 'bin', 'python'))
    candidates.push('python3')
    candidates.push('python')
  }
  for (const bin of candidates) {
    if (path.isAbsolute(bin) && !fs.existsSync(bin)) continue
    try {
      execFileSync(bin, ['-c', 'import uvicorn'], { stdio: 'ignore' })
      return bin
    } catch {
      // Try next Python candidate
    }
  }
  throw new Error('Could not locate Python interpreter with uvicorn installed')
}

/**
 * EN: Perform single HTTP GET returning status code without external packages.
 * JA: 外部パッケージに依存せず単発の HTTP GET ステータスコードを取得する。
 */
function httpGetStatus(url) {
  return new Promise((resolve, reject) => {
    const req = http.get(url, (res) => {
      res.resume()
      resolve(res.statusCode || 0)
    })
    req.on('error', reject)
    req.setTimeout(2000, () => {
      req.destroy(new Error('HTTP timeout'))
    })
  })
}

/**
 * EN: Start an in-process HTTP reverse proxy unifying Next.js pages and FastAPI `/api/*` on one origin.
 * JA: Next.js ページ群と FastAPI `/api/*` を単一オリジンに統合するプロセス内リバースプロキシを起動する。
 */
function startSameOriginProxy(proxyPort, frontendPort, backendPort) {
  return new Promise((resolve, reject) => {
    const server = http.createServer((clientReq, clientRes) => {
      const urlPath = clientReq.url || '/'
      const isApi = urlPath === '/api' || urlPath.startsWith('/api/')
      const targetPort = isApi ? backendPort : frontendPort
      const proxyReq = http.request(
        {
          hostname: '127.0.0.1',
          port: targetPort,
          path: urlPath,
          method: clientReq.method,
          headers: clientReq.headers,
        },
        (proxyRes) => {
          clientRes.writeHead(proxyRes.statusCode || 502, proxyRes.headers)
          proxyRes.pipe(clientRes)
        },
      )
      proxyReq.on('error', (err) => {
        if (!clientRes.headersSent) {
          clientRes.writeHead(502, { 'Content-Type': 'text/plain' })
        }
        clientRes.end(`E2E Proxy Error: ${err.message}`)
      })
      clientReq.pipe(proxyReq)
    })
    // EN: Forward /api/* WebSocket upgrades directly to the FastAPI backend so /api/events/ws and console WS connect same-origin.
    // JA: /api/* 宛ての WebSocket Upgrade を FastAPI へ透過転送し、/api/events/ws やコンソール WS の同一オリジン接続を検証する。
    server.on('upgrade', (req, clientSocket, head) => {
      const urlPath = req.url || '/'
      const isApi = urlPath === '/api' || urlPath.startsWith('/api/')
      if (!isApi) {
        clientSocket.destroy()
        return
      }
      const upstream = net.connect(backendPort, '127.0.0.1', () => {
        let rawRequest = `${req.method || 'GET'} ${urlPath} HTTP/${req.httpVersion || '1.1'}\r\n`
        for (let i = 0; i < req.rawHeaders.length; i += 2) {
          rawRequest += `${req.rawHeaders[i]}: ${req.rawHeaders[i + 1]}\r\n`
        }
        rawRequest += '\r\n'
        upstream.write(rawRequest)
        if (head && head.length > 0) {
          upstream.write(head)
        }
        upstream.pipe(clientSocket)
        clientSocket.pipe(upstream)
      })
      const cleanup = () => {
        upstream.destroy()
        clientSocket.destroy()
      }
      upstream.on('error', cleanup)
      clientSocket.on('error', cleanup)
    })
    server.on('error', reject)
    server.listen(proxyPort, '127.0.0.1', () => resolve(server))
  })
}

/**
 * EN: Wait until a condition predicate resolves true or throw after timeoutMs.
 * JA: 条件関数が true を返すまでポーリング待機し、タイムアウト超過時は例外を送出する。
 */
async function waitUntil(predicate, label, timeoutMs = 45_000) {
  const deadline = Date.now() + timeoutMs
  let lastErr = null
  while (Date.now() < deadline) {
    try {
      if (await predicate()) return
    } catch (err) {
      lastErr = err
    }
    await new Promise((r) => setTimeout(r, 250))
  }
  throw new Error(`Timed out waiting for ${label}${lastErr ? `: ${lastErr.message}` : ''}`)
}

/**
 * EN: Terminate a spawned server process and its descendants cleanly across POSIX and Windows.
 * JA: 起動したサーバープロセスおよび子孫プロセスを POSIX・Windows 両環境で確実に終了させる。
 */
async function killChildTree(child) {
  if (!child || child.exitCode !== null || child.killed) return
  if (process.platform === 'win32') {
    try {
      execFileSync('taskkill', ['/pid', String(child.pid), '/T', '/F'], { stdio: 'ignore' })
    } catch {
      try { child.kill('SIGKILL') } catch {}
    }
    return
  }
  try {
    process.kill(-child.pid, 'SIGTERM')
  } catch {
    try { child.kill('SIGTERM') } catch {}
  }
  const exited = await new Promise((resolve) => {
    const timer = setTimeout(() => resolve(false), 3000)
    child.once('exit', () => {
      clearTimeout(timer)
      resolve(true)
    })
  })
  if (!exited) {
    try {
      process.kill(-child.pid, 'SIGKILL')
    } catch {
      try { child.kill('SIGKILL') } catch {}
    }
  }
}

/**
 * EN: Execute isolated backend, Next.js frontend, and reverse proxy to run Playwright E2E smoke tests.
 * JA: 隔離されたバックエンド・フロントエンド・統合プロキシを起動して Playwright E2E スモークテストを実行する。
 */
async function main() {
  const buildIdPath = path.join(FRONTEND_DIR, '.next', 'BUILD_ID')
  if (!fs.existsSync(buildIdPath)) {
    const npmBin = process.platform === 'win32' ? 'npm.cmd' : 'npm'
    execFileSync(npmBin, ['run', 'build'], {
      cwd: FRONTEND_DIR,
      stdio: 'inherit',
      shell: process.platform === 'win32',
    })
  }

  const backendPort = await allocateFreePort()
  const frontendPort = await allocateFreePort()
  const proxyPort = await allocateFreePort()
  const tmpRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'sectortail-e2e-'))
  for (const dir of ['data', 'servers', 'backups', 'logs', 'java_runtimes', 'other-disk']) {
    fs.mkdirSync(path.join(tmpRoot, dir), { recursive: true })
  }

  let backendProc = null
  let frontendProc = null
  let proxyServer = null
  let exitCode = 1

  try {
    const pythonBin = resolvePythonExecutable()
    const dbFile = path.join(tmpRoot, 'e2e.db').replace(/\\/g, '/')
    const dataDir = path.join(tmpRoot, 'data')
    const bootstrapPwPath = path.join(dataDir, 'initial_admin_password.txt')
    const sharedEnv = {
      ...process.env,
      APP_HOST: '127.0.0.1',
      APP_PORT: String(backendPort),
      APP_DEBUG: 'false',
      SECRET_KEY: crypto.randomBytes(32).toString('hex'),
      COOKIE_SECURE_MODE: 'false',
      HSTS_ENABLED: 'false',
      SFTP_ENABLED: 'false',
      DATABASE_URL: `sqlite+aiosqlite:///${dbFile}`,
      DATA_DIR: dataDir,
      SERVERS_DIR: path.join(tmpRoot, 'servers'),
      BACKUP_DIR: path.join(tmpRoot, 'backups'),
      BACKUP_ALLOWED_LOCAL_ROOTS: path.join(tmpRoot, 'other-disk'),
      JAVA_DIR: path.join(tmpRoot, 'java_runtimes'),
      LOG_DIR: path.join(tmpRoot, 'logs'),
      CORS_ORIGINS: `http://127.0.0.1:${proxyPort},http://localhost:${proxyPort}`,
      METRICS_INTERVAL_SECONDS: '60',
      IMPORT_GC_INTERVAL_SECONDS: '300',
      LOG_LEVEL: 'WARNING',
      NEXT_PUBLIC_API_URL: '',
      FRONTEND_HOST: '127.0.0.1',
      FRONTEND_PORT: String(frontendPort),
    }

    backendProc = spawn(
      pythonBin,
      ['-m', 'uvicorn', 'main:app', '--no-proxy-headers', '--host', '127.0.0.1', '--port', String(backendPort)],
      {
        cwd: BACKEND_DIR,
        env: sharedEnv,
        stdio: 'pipe',
        detached: process.platform !== 'win32',
      },
    )
    let backendLogs = ''
    backendProc.stdout.on('data', (d) => { backendLogs += d.toString() })
    backendProc.stderr.on('data', (d) => { backendLogs += d.toString() })

    await waitUntil(async () => {
      if (backendProc.exitCode !== null) {
        throw new Error(`uvicorn exited early with code ${backendProc.exitCode}\n${backendLogs}`)
      }
      const status = await httpGetStatus(`http://127.0.0.1:${backendPort}/api/health`)
      return status === 200 && fs.existsSync(bootstrapPwPath)
    }, 'backend /api/health and bootstrap password file')

    const initialPassword = fs.readFileSync(bootstrapPwPath, 'utf-8').trim()
    if (!initialPassword) {
      throw new Error('Bootstrap password file is empty')
    }

    const nextBin = path.join(
      FRONTEND_DIR,
      'node_modules',
      '.bin',
      process.platform === 'win32' ? 'next.cmd' : 'next',
    )
    frontendProc = spawn(nextBin, ['start', '-p', String(frontendPort), '-H', '127.0.0.1'], {
      cwd: FRONTEND_DIR,
      env: sharedEnv,
      stdio: 'pipe',
      shell: process.platform === 'win32',
      detached: process.platform !== 'win32',
    })
    let frontendLogs = ''
    frontendProc.stdout.on('data', (d) => { frontendLogs += d.toString() })
    frontendProc.stderr.on('data', (d) => { frontendLogs += d.toString() })

    await waitUntil(async () => {
      if (frontendProc.exitCode !== null) {
        throw new Error(`next start exited early with code ${frontendProc.exitCode}\n${frontendLogs}`)
      }
      const status = await httpGetStatus(`http://127.0.0.1:${frontendPort}/`)
      return status === 200
    }, 'frontend Next.js server')

    proxyServer = await startSameOriginProxy(proxyPort, frontendPort, backendPort)
    await waitUntil(async () => {
      const status = await httpGetStatus(`http://127.0.0.1:${proxyPort}/api/health`)
      return status === 200
    }, 'same-origin E2E proxy')

    const pwBin = path.join(
      FRONTEND_DIR,
      'node_modules',
      '.bin',
      process.platform === 'win32' ? 'playwright.cmd' : 'playwright',
    )
    exitCode = await new Promise((resolve) => {
      const child = spawn(pwBin, ['test'], {
        cwd: FRONTEND_DIR,
        env: {
          ...sharedEnv,
          E2E_BASE_URL: `http://127.0.0.1:${proxyPort}`,
          E2E_INITIAL_PASSWORD: initialPassword,
        },
        stdio: 'inherit',
        shell: process.platform === 'win32',
      })
      child.on('exit', (code) => resolve(code ?? 1))
    })
  } finally {
    if (proxyServer) {
      await new Promise((resolve) => proxyServer.close(() => resolve()))
    }
    await killChildTree(frontendProc)
    await killChildTree(backendProc)
    fs.rmSync(tmpRoot, { recursive: true, force: true })
  }

  process.exit(exitCode)
}

main().catch((err) => {
  console.error('[e2e/run-smoke] Failed:', err)
  process.exit(1)
})
