'use client'
import { useEffect, useRef, useState, useCallback } from 'react'
import { useParams } from 'next/navigation'
import AppLayout from '@/components/layout/AppLayout'
import Cookies from 'js-cookie'
import { Send, Terminal, Trash2, Download } from 'lucide-react'

// Bug Fix ①: WebSocketのURLをブラウザのhostnameから自動生成
function getWsBase(): string {
  if (typeof window === 'undefined') return 'ws://localhost:11443'
  const proto = window.location.protocol === 'https:' ? 'wss' : 'ws'
  const host = process.env.NEXT_PUBLIC_API_URL
    ? process.env.NEXT_PUBLIC_API_URL.replace(/^https?/, proto)
    : `${proto}://${window.location.hostname}:11443`
  return host
}

const LOG_COLORS: Array<[RegExp, string]> = [
  [/\[ERROR\]|error/i,        'text-red-400'],
  [/\[WARN\]|warn/i,          'text-yellow-400'],
  [/\[INFO\]|info/i,          'text-green-400'],
  [/\[Sector-Tail\]/,         'text-cyan-400'],
  [/joined the game/,         'text-emerald-400'],
  [/left the game/,           'text-orange-300'],
  [/issued server command/,   'text-purple-300'],
]

function lineColor(line: string): string {
  for (const [re, cls] of LOG_COLORS) {
    if (re.test(line)) return cls
  }
  return 'text-gray-300'
}

const MAX_LOGS = 2000
const RECONNECT_DELAY_MS = 3000

export default function ConsolePage() {
  const params = useParams()
  const serverId = params.id as string
  const [logs, setLogs] = useState<string[]>([])
  const [cmd, setCmd] = useState('')
  const [cmdHistory, setCmdHistory] = useState<string[]>([])
  const [historyIdx, setHistoryIdx] = useState(-1)
  const [connected, setConnected] = useState(false)
  const wsRef = useRef<WebSocket | null>(null)
  const logsEndRef = useRef<HTMLDivElement>(null)
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const unmountedRef = useRef(false)
  const autoScroll = useRef(true)

  const connect = useCallback(() => {
    if (unmountedRef.current) return
    const token = Cookies.get('token') || ''
    const wsBase = getWsBase()
    const url = `${wsBase}/api/console/${serverId}/ws?token=${token}`

    const ws = new WebSocket(url)
    wsRef.current = ws

    ws.onopen = () => {
      if (!unmountedRef.current) {
        setConnected(true)
      }
    }

    ws.onclose = () => {
      if (unmountedRef.current) return
      setConnected(false)
      // Bug Fix ①: 自動再接続（3秒後）
      reconnectTimer.current = setTimeout(() => {
        if (!unmountedRef.current) connect()
      }, RECONNECT_DELAY_MS)
    }

    ws.onerror = () => { ws.close() }

    ws.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data)
        if (data.type === 'log') {
          setLogs(prev => {
            const next = [...prev, data.message]
            return next.length > MAX_LOGS ? next.slice(-MAX_LOGS) : next
          })
        }
      } catch {}
    }
  }, [serverId])

  useEffect(() => {
    unmountedRef.current = false
    connect()
    return () => {
      unmountedRef.current = true
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current)
      wsRef.current?.close()
      wsRef.current = null
    }
  }, [connect])

  // 自動スクロール（autoScrollがtrueのときのみ）
  useEffect(() => {
    if (autoScroll.current) {
      logsEndRef.current?.scrollIntoView({ behavior: 'smooth' })
    }
  }, [logs])

  const sendCommand = (e: React.FormEvent) => {
    e.preventDefault()
    const trimmed = cmd.trim()
    if (!trimmed || !wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return
    wsRef.current.send(JSON.stringify({ type: 'command', command: trimmed }))
    setCmdHistory(prev => [trimmed, ...prev.slice(0, 49)])
    setHistoryIdx(-1)
    setCmd('')
  }

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'ArrowUp') {
      e.preventDefault()
      const idx = Math.min(historyIdx + 1, cmdHistory.length - 1)
      setHistoryIdx(idx)
      setCmd(cmdHistory[idx] || '')
    } else if (e.key === 'ArrowDown') {
      e.preventDefault()
      const idx = Math.max(historyIdx - 1, -1)
      setHistoryIdx(idx)
      setCmd(idx === -1 ? '' : cmdHistory[idx] || '')
    }
  }

  const downloadLogs = () => {
    const text = logs.join('\n')
    const blob = new Blob([text], { type: 'text/plain' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `console_${serverId}_${new Date().toISOString().slice(0,10)}.log`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <AppLayout title="コンソール">
      <div className="space-y-4">
        {/* ヘッダー */}
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div className="flex items-center gap-3">
            <Terminal size={20} className="text-gray-500" />
            <h2 className="font-black text-gray-800 dark:text-white">サーバーコンソール</h2>
            <span className={`flex items-center gap-1.5 text-xs font-bold px-3 py-1 rounded-full ${connected ? 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400' : 'bg-gray-100 text-gray-500 dark:bg-dream-surface dark:text-gray-400'}`}>
              <span className={`w-1.5 h-1.5 rounded-full ${connected ? 'bg-green-500 animate-pulse' : 'bg-gray-400'}`} />
              {connected ? 'WebSocket接続中' : '再接続中...'}
            </span>
          </div>
          <div className="flex gap-2">
            <button
              onClick={downloadLogs}
              disabled={logs.length === 0}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-surface transition-colors disabled:opacity-50"
            >
              <Download size={13} /> ログ保存
            </button>
            <button
              onClick={() => setLogs([])}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-surface transition-colors"
            >
              <Trash2 size={13} /> クリア
            </button>
          </div>
        </div>

        {/* コンソールウィンドウ */}
        <div className="card-puffy p-0 overflow-hidden">
          <div
            className="bg-gray-950 rounded-3xl p-4 min-h-96 max-h-[600px] overflow-y-auto font-mono text-sm"
            onScroll={e => {
              const el = e.currentTarget
              autoScroll.current = el.scrollHeight - el.scrollTop - el.clientHeight < 100
            }}
          >
            {logs.length === 0 ? (
              <p className="text-gray-600">
                {connected ? 'サーバーログが表示されます...' : 'WebSocketに接続中...'}
              </p>
            ) : (
              logs.map((line, i) => (
                <div key={i} className={`leading-relaxed whitespace-pre-wrap break-all ${lineColor(line)}`}>
                  {line}
                </div>
              ))
            )}
            <div ref={logsEndRef} />
          </div>
        </div>

        {/* コマンド入力 */}
        <form onSubmit={sendCommand} className="flex gap-3">
          <input
            value={cmd}
            onChange={e => setCmd(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="コマンドを入力... (↑↓ で履歴) 例: say Hello!"
            disabled={!connected}
            className="flex-1 px-4 py-3 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-mono font-semibold focus:outline-none focus:border-pastel-blue bg-white disabled:opacity-60"
          />
          <button
            type="submit"
            disabled={!connected}
            className="px-6 py-3 btn-puffy text-gray-700 font-bold rounded-2xl flex items-center gap-2 disabled:opacity-50"
          >
            <Send size={16} /> 送信
          </button>
        </form>

        {/* コマンド履歴（最近5件） */}
        {cmdHistory.length > 0 && (
          <div className="flex flex-wrap gap-2">
            <span className="text-xs text-gray-400 font-semibold">履歴:</span>
            {cmdHistory.slice(0, 5).map((c, i) => (
              <button
                key={i}
                onClick={() => setCmd(c)}
                className="text-xs px-3 py-1 rounded-full bg-pastel-blue/20 text-blue-600 dark:text-blue-300 hover:bg-pastel-blue/40 font-mono transition-colors"
              >
                {c}
              </button>
            ))}
          </div>
        )}
      </div>
    </AppLayout>
  )
}
