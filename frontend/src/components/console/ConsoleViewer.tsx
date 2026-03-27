'use client'
import { useEffect, useRef, useState, useMemo } from 'react'
import { Search, ChevronUp, ChevronDown, ArrowUpToLine, ArrowDownToLine } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import ConsoleFilter from './ConsoleFilter'
import { getClassifier } from '@/lib/logClassifier'

const LOG_COLORS: Array<[RegExp, string]> = [
  [/\[ERROR\]|error/i,        'text-red-500 dark:text-red-400'],
  [/\[WARN\]|warn/i,          'text-yellow-600 dark:text-yellow-400'],
  [/\[INFO\]|info/i,          'text-blue-600 dark:text-green-400'],
  [/\[Sector-Tail\]/,         'text-cyan-600 dark:text-cyan-400'],
  [/joined the game/,         'text-emerald-600 dark:text-emerald-400'],
  [/left the game/,           'text-orange-500 dark:text-orange-300'],
  [/issued server command/,   'text-purple-600 dark:text-purple-300'],
]

function lineColor(line: string): string {
  for (const [re, cls] of LOG_COLORS) {
    if (re.test(line)) return cls
  }
  return 'text-gray-700 dark:text-gray-300'
}

function HighlightedLine({ line, query, isCurrentMatch }: { line: string, query: string, isCurrentMatch: boolean }) {
  if (!query) return <span>{line}</span>
  const parts = line.split(new RegExp(`(${query})`, 'gi'))
  return (
    <span>
      {parts.map((part, i) => 
        part.toLowerCase() === query.toLowerCase() ? (
          <mark key={i} className={`rounded px-0.5 ${isCurrentMatch ? "bg-orange-300 text-black" : "bg-yellow-200 text-black"}`}>{part}</mark>
        ) : (
          <span key={i}>{part}</span>
        )
      )}
    </span>
  )
}

interface Props {
  logs: string[]
  serverStopped: boolean
  connected: boolean
  serverType: string
}

export default function ConsoleViewer({ logs, serverStopped, connected, serverType }: Props) {
  const { t } = useI18n()
  const containerRef = useRef<HTMLDivElement>(null)
  const logsEndRef = useRef<HTMLDivElement>(null)
  const autoScroll = useRef(true)

  const [searchQuery, setSearchQuery] = useState('')
  const [matchIndices, setMatchIndices] = useState<number[]>([])
  const [currentMatchIdx, setCurrentMatchIdx] = useState(-1)
  const lineRefs = useRef<(HTMLDivElement | null)[]>([])

  const [selectedCategories, setSelectedCategories] = useState<string[]>([])
  const classifier = useMemo(() => getClassifier(serverType), [serverType])

  const filteredLogs = useMemo(() => {
    if (selectedCategories.length === 0) return logs
    return logs.filter(line => {
      const cats = classifier.getCategories(line)
      return selectedCategories.some(c => cats.includes(c))
    })
  }, [logs, selectedCategories, classifier])

  // 検索処理
  useEffect(() => {
    if (!searchQuery) {
      setMatchIndices([])
      setCurrentMatchIdx(-1)
      return
    }
    const lowerQuery = searchQuery.toLowerCase()
    const indices = filteredLogs.reduce((acc, line, idx) => {
      if (line.toLowerCase().includes(lowerQuery)) acc.push(idx)
      return acc
    }, [] as number[])
    setMatchIndices(indices)
    if (indices.length > 0) {
      setCurrentMatchIdx(0)
      scrollToLine(indices[0])
    } else {
      setCurrentMatchIdx(-1)
    }
  }, [searchQuery, filteredLogs])

  const scrollToLine = (index: number) => {
    const el = lineRefs.current[index]
    if (el && containerRef.current) {
      autoScroll.current = false
      el.scrollIntoView({ behavior: 'smooth', block: 'center' })
    }
  }

  const nextMatch = () => {
    if (matchIndices.length === 0) return
    const nextIdx = (currentMatchIdx + 1) % matchIndices.length
    setCurrentMatchIdx(nextIdx)
    scrollToLine(matchIndices[nextIdx])
  }

  const prevMatch = () => {
    if (matchIndices.length === 0) return
    const prevIdx = (currentMatchIdx - 1 + matchIndices.length) % matchIndices.length
    setCurrentMatchIdx(prevIdx)
    scrollToLine(matchIndices[prevIdx])
  }

  const handleScroll = (e: React.UIEvent<HTMLDivElement>) => {
    const el = e.currentTarget
    const isBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 50
    autoScroll.current = isBottom
  }

  useEffect(() => {
    if (autoScroll.current) {
      requestAnimationFrame(() => {
        setTimeout(() => {
          logsEndRef.current?.scrollIntoView({ behavior: 'auto' })
        }, 0)
      })
    }
  }, [filteredLogs])

  const scrollToTop = () => {
    containerRef.current?.scrollTo({ top: 0, behavior: 'smooth' })
    autoScroll.current = false
  }

  const scrollToBottom = () => {
    logsEndRef.current?.scrollIntoView({ behavior: 'smooth' })
    autoScroll.current = true
  }

  return (
    <div className="card-puffy p-0 overflow-hidden flex flex-col relative">
      {/* 検索・フィルタツールバー */}
      <div className="flex items-center gap-2 p-3 bg-pastel-blue/10 dark:bg-dream-surface border-b border-pastel-blue/20 dark:border-dream-border">
        <ConsoleFilter serverType={serverType} selectedCategories={selectedCategories} onChange={setSelectedCategories} />
        <div className="flex items-center gap-2 bg-white dark:bg-gray-900 px-3 py-1.5 rounded-xl flex-1 border border-pastel-blue/30 dark:border-gray-700">
          <Search size={14} className="text-gray-400" />
          <input
            value={searchQuery}
            onChange={e => setSearchQuery(e.target.value)}
            placeholder={t('console.search_placeholder')}
            className="bg-transparent border-none focus:outline-none text-sm w-full text-gray-700 dark:text-gray-200"
          />
          {matchIndices.length > 0 && (
            <span className="text-xs text-gray-400 whitespace-nowrap">
              {currentMatchIdx + 1} / {matchIndices.length}
            </span>
          )}
          {searchQuery && matchIndices.length === 0 && (
            <span className="text-xs text-gray-400 whitespace-nowrap">{t('console.search_no_results')}</span>
          )}
        </div>
        <div className="flex gap-1">
          <button onClick={prevMatch} disabled={matchIndices.length === 0} className="p-1.5 rounded-lg bg-white dark:bg-gray-800 border border-pastel-blue/30 dark:border-gray-700 disabled:opacity-50 hover:bg-pastel-blue/20 transition-colors" title={t('console.search_prev')}>
            <ChevronUp size={16} className="text-gray-600 dark:text-gray-300" />
          </button>
          <button onClick={nextMatch} disabled={matchIndices.length === 0} className="p-1.5 rounded-lg bg-white dark:bg-gray-800 border border-pastel-blue/30 dark:border-gray-700 disabled:opacity-50 hover:bg-pastel-blue/20 transition-colors" title={t('console.search_next')}>
            <ChevronDown size={16} className="text-gray-600 dark:text-gray-300" />
          </button>
        </div>
      </div>

      {/* ログ表示エリア */}
      <div
        ref={containerRef}
        onScroll={handleScroll}
        className="bg-white/50 dark:bg-gray-950 p-4 min-h-96 max-h-[600px] overflow-y-auto font-mono text-sm relative"
      >
        {serverStopped && filteredLogs.length === 0 ? (
          <p className="text-gray-500">{t('console.server_offline_hint')}</p>
        ) : filteredLogs.length === 0 ? (
          <p className="text-gray-500 dark:text-gray-600">
            {connected ? t('console.no_logs_connected') : t('console.no_logs_connecting')}
          </p>
        ) : (
          filteredLogs.map((line, i) => {
            const isMatch = matchIndices.includes(i)
            const isCurrentMatch = matchIndices[currentMatchIdx] === i
            return (
              <div
                key={i}
                ref={el => { lineRefs.current[i] = el }}
                className={`leading-relaxed whitespace-pre-wrap break-all ${lineColor(line)} ${isCurrentMatch ? 'bg-yellow-50 dark:bg-yellow-900/20' : ''}`}
              >
                <HighlightedLine line={line} query={searchQuery} isCurrentMatch={isCurrentMatch} />
              </div>
            )
          })
        )}
        <div ref={logsEndRef} />
      </div>

      {/* ジャンプボタン (FAB) */}
      <div className="absolute right-6 bottom-6 flex flex-col gap-2">
        <button onClick={scrollToTop} className="p-2 rounded-full bg-white dark:bg-gray-800 shadow-puffy border border-pastel-blue/30 dark:border-gray-700 text-gray-500 hover:text-blue-500 transition-colors" title={t('console.jump_top')}>
          <ArrowUpToLine size={18} />
        </button>
        <button onClick={scrollToBottom} className="p-2 rounded-full bg-white dark:bg-gray-800 shadow-puffy border border-pastel-blue/30 dark:border-gray-700 text-gray-500 hover:text-blue-500 transition-colors" title={t('console.jump_bottom')}>
          <ArrowDownToLine size={18} />
        </button>
      </div>
    </div>
  )
}
