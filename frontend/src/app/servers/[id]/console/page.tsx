'use client'
import { useEffect, useRef, useState } from 'react'
import { useParams } from 'next/navigation'
import AppLayout from '@/components/layout/AppLayout'
import { consoleApi } from '@/lib/api'
import Cookies from 'js-cookie'
import { Send, Terminal } from 'lucide-react'

const API_BASE = (process.env.NEXT_PUBLIC_API_URL || 'http://localhost:11443').replace('http', 'ws').replace('https', 'wss')

export default function ConsolePage() {
  const params = useParams()
  const serverId = params.id as string
  const [logs, setLogs] = useState<string[]>([])
  const [cmd, setCmd] = useState('')
  const [connected, setConnected] = useState(false)
  const wsRef = useRef<WebSocket | null>(null)
  const logsEndRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const token = Cookies.get('token') || ''
    const ws = new WebSocket(`${API_BASE}/api/console/${serverId}/ws?token=${token}`)
    wsRef.current = ws

    ws.onopen = () => setConnected(true)
    ws.onclose = () => setConnected(false)
    ws.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data)
        if (data.type === 'log') {
          setLogs(prev => [...prev.slice(-1000), data.message])
        }
      } catch {}
    }

    return () => ws.close()
  }, [serverId])

  useEffect(() => {
    logsEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [logs])

  const sendCommand = (e: React.FormEvent) => {
    e.preventDefault()
    if (!cmd.trim() || !wsRef.current) return
    wsRef.current.send(JSON.stringify({ type: 'command', command: cmd.trim() }))
    setCmd('')
  }

  const getLogColor = (line: string): string => {
    if (line.includes('ERROR') || line.includes('WARN')) return 'text-red-400'
    if (line.includes('WARN')) return 'text-yellow-400'
    if (line.includes('INFO')) return 'text-green-400'
    if (line.includes('[Sector-Tail]')) return 'text-cyan-400'
    return 'text-gray-300'
  }

  return (
    <AppLayout title="コンソール">
      <div className="space-y-4">
        <div className="flex items-center gap-3">
          <Terminal size={20} className="text-gray-500" />
          <h2 className="font-black text-gray-800 dark:text-white">サーバーコンソール</h2>
          <span className={`flex items-center gap-1.5 text-xs font-bold px-3 py-1 rounded-full ${connected ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-500'}`}>
            <span className={`w-1.5 h-1.5 rounded-full ${connected ? 'bg-green-500 animate-pulse' : 'bg-gray-400'}`} />
            {connected ? 'WebSocket接続中' : '切断中'}
          </span>
        </div>

        <div className="card-puffy p-0 overflow-hidden">
          <div className="bg-gray-950 rounded-3xl p-4 min-h-96 max-h-[600px] overflow-y-auto font-mono text-sm">
            {logs.length === 0 ? (
              <p className="text-gray-600">サーバーログが表示されます...</p>
            ) : (
              logs.map((line, i) => (
                <div key={i} className={`leading-relaxed whitespace-pre-wrap break-all ${getLogColor(line)}`}>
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
