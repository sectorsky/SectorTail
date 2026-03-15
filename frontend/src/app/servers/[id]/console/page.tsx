'use client'
import { useEffect, useRef, useState, useCallback } from 'react'
import { useParams } from 'next/navigation'
import AppLayout from '@/components/layout/AppLayout'
import Cookies from 'js-cookie'
import { Send, Terminal, Trash2 } from 'lucide-react'

// 障害①修正: API_BASEをlocalhostハードコードではなく実行時にhostnameから生成
function getWsBase(): string {
  if (typeof window === 'undefined') return 'ws://localhost:11443'
  const proto = window.location.protocol === 'https:' ? 'wss' : 'ws'
  const host = process.env.NEXT_PUBLIC_API_URL
    ? process.env.NEXT_PUBLIC_API_URL.replace(/^https?/, proto)
    : `${proto}://${window.location.hostname}:11443`
  return host
}

const LOG_COLORS: Array<[RegExp, string]> = [
  [/error/i,       'text-red-400'],
  [/warn/i,        'text-yellow-400'],
  [/info/i,        'text-green-400'],
  [/\[Sector-Tail\]/, 'text-cyan-400'],
]

function lineColor(line: string): string {
  for (const [re, cls] of LOG_COLORS) {
    if (re.test(line)) return cls
  }
  return 'text-gray-300'
}

export default function ConsolePage() {
  const params = useParams()
  const serverId = params.id as string
  const [logs, setLogs] = useState<string[]>([])
  const [cmd, setCmd] = useState('')
  const [connected, setConnected] = useState(false)
  const wsRef = useRef<WebSocket | null>(null)
  const logsEndRef = useRef<HTMLDivElement>(null)
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const unmountedRef = useRef(false)

  const connect = useCallback(() => {
    if (unmountedRef.current) return
    const token = Cookies.get('token') || ''
    const wsBase = getWsBase()
    const url = `${wsBase}/api/console/${serverId}/ws?token=${token}`
    const ws = new WebSocket(url)
    wsRef.current = ws

    ws.onopen = () => {
      if (!unmountedRef.current) setConnected(true)
    }

    ws.onclose = () => {
      if (unmountedRef.current) return
      setConnected(false)
      // 障害①修正: 切断時に3秒後に自動再接続
      reconnectTimer.current = setTimeout(() => {
        if (!unmountedRef.current) connect()
      }, 3000)
    }

    ws.onerror = () => {
      ws.close()
    }

    ws.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data)
        if (data.type === 'log') {
          setLogs(prev => [...prev.slice(-2000), data.message])
        }
      } catch {}
    }
  }, [serverId])

  useEffect(() => {
    unmountedRef.current = false
    connect()
    return () => {
      // 障害①修正: アンマウント時に確実にクリーンアップ
      unmountedRef.current = true
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current)
      wsRef.current?.close()
      wsRef.current = null
    }
  }, [connect])

  // 自動スクロール
  useEffect(() => {
    logsEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [logs])

  const sendCommand = (e: React.FormEvent) => {
    e.preventDefault()
    if (!cmd.trim() || !wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return
    wsRef.current.send(JSON.stringify({ type: 'command', command: cmd.trim() }))
    setCmd('')
  }

  return (
    <AppLayout title="コンソール">
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Terminal size={20} className="text-gray-500" />
            <h2 className="font-black text-gray-800 dark:text-white">サーバーコンソール</h2>
            <span className={`flex items-center gap-1.5 text-xs font-bold px-3 py-1 rounded-full ${connected ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-500'}`}>
              <span className={`w-1.5 h-1.5 rounded-full ${connected ? 'bg-green-500 animate-pulse' : 'bg-gray-400'}`} />
              {connected ? 'WebSocket接続中' : '再接続中...'}
            </span>
          </div>
          <button
            onClick={() => setLogs([])}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-surface transition-colors"
          >
            <Trash2 size={13} /> クリア
          </button>
        </div>

        <div className="card-puffy p-0 overflow-hidden">
          <div className="bg-gray-950 rounded-3xl p-4 min-h-96 max-h-[600px] overflow-y-auto font-mono text-sm">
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

        <form onSubmit={sendCommand} className="flex gap-3">
          <input
            value={cmd}
            onChange={e => setCmd(e.target.value)}
            placeholder="コマンドを入力... (例: say Hello!)"
            className="flex-1 px-4 py-3 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-mono font-semibold focus:outline-none focus:border-pastel-blue bg-white"
          />
          <button
            type="submit"
            disabled={!connected}
            className="px-6 py-3 btn-puffy text-gray-700 font-bold rounded-2xl flex items-center gap-2 disabled:opacity-50"
          >
            <Send size={16} /> 送信
          </button>
        </form>
      </div>
    </AppLayout>
  )
}