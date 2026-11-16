'use client'

/**
 * EN: Real-time server console viewer with syntax coloring, search navigation, and responsive viewport sizing.
 * JA: 構文ハイライト、検索ナビゲーション、およびレスポンシブな高さ制御を備えたリアルタイムコンソールログビューア。
 */

import { useEffect, useMemo, useRef, useState } from 'react'
import { ArrowDownToLine, ArrowUpToLine, ChevronDown, ChevronUp, Search } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import {
  CONSOLE_HEADER_BG_CLS,
  CONSOLE_VIEWPORT_BG_CLS,
  getClassifier,
  getLogLineColorClass,
} from '@/lib/logClassifier'
import ConsoleFilter from './ConsoleFilter'

// EN: Regex identifying parameterized system messages matching '[SectorTail] [i18n:<key>?params]'.
// JA: '[SectorTail] [i18n:<key>?params]' 形式のパラメータ付きシステムメッセージを検出する正規表現。
const I18N_LINE_RE = /^(\[Sector-?Tail\])\s*\[i18n:([a-zA-Z0-9_.]+)((?:\?[^\]]*)?)\]$/

/**
 * EN: Parse a parameterized '[SectorTail] [i18n:...]' system log line into prefix, translation key, and query parameters.
 * JA: '[SectorTail] [i18n:...]' 形式のシステムログ行をプレフィックス、翻訳キー、およびパラメータ辞書へ分解する。
 */
function parseI18nLine(line: string): { prefix: string; key: string; params: Record<string, string> } | null {
  const m = line.match(I18N_LINE_RE)
  if (!m) return null
  const safeDecode = (raw: string): string => {
    try {
      return decodeURIComponent(raw)
    } catch {
      return raw
    }
  }
  const params: Record<string, string> = {}
  const q = m[3] || ''
  if (q.startsWith('?')) {
    for (const pair of q.slice(1).split('&')) {
      if (!pair) continue
      const eq = pair.indexOf('=')
      if (eq > 0) {
        params[safeDecode(pair.slice(0, eq))] = safeDecode(pair.slice(eq + 1))
      }
    }
  }
  return { prefix: m[1], key: m[2], params }
}

/**
 * EN: Render a console log line with highlighted substring matches for the active search query.
 * JA: 検索クエリに一致する部分文字列をハイライトしてコンソールログ行を描画する。
 */
function HighlightedLine({ line, query, isCurrentMatch }: { line: string; query: string; isCurrentMatch: boolean }) {
  if (!query) return <span>{line}</span>
  const escaped = query.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  const parts = line.split(new RegExp(`(${escaped})`, 'gi'))
  return (
    <span>
      {parts.map((part, i) =>
        part.toLowerCase() === query.toLowerCase() ? (
          <mark
            key={i}
            className={`rounded px-0.5 font-bold ${
              isCurrentMatch
                ? 'bg-orange-300 text-black dark:bg-orange-400 dark:text-gray-950'
                : 'bg-yellow-200 text-black dark:bg-yellow-300/90 dark:text-gray-950'
            }`}
          >
            {part}
          </mark>
        ) : (
          <span key={i}>{part}</span>
        ),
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
    return logs.filter((line) => {
      const cats = classifier.getCategories(line)
      return selectedCategories.some((c) => cats.includes(c))
    })
  }, [logs, selectedCategories, classifier])

  // EN: Recompute matching line indices and scroll to the first match when the search query or log list changes.
  // JA: 検索クエリまたはログ一覧が変化した際に一致行インデックスを再計算し、先頭の一致行へスクロールする。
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

  // EN: Confine scrolling strictly within containerRef using offsetTop so the outer page header never scrolls out of view.
  // JA: 親ページ全体の巻き込みスクロールを防ぐため、offsetTop から目標位置を算出して containerRef 内部のみをスクロールさせる。
  const scrollToLine = (index: number) => {
    const el = lineRefs.current[index]
    const container = containerRef.current
    if (el && container) {
      autoScroll.current = false
      container.scrollTo({
        top: el.offsetTop - container.clientHeight / 2 + el.clientHeight / 2,
        behavior: 'smooth',
      })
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

  // EN: Auto-scroll the log container to the bottom when new lines arrive while following tail output.
  // JA: 末尾追従が有効な状態で新規ログを受信した際、コンテナ内部のスクロール位置を最下部へ更新する。
  useEffect(() => {
    if (autoScroll.current) {
      requestAnimationFrame(() => {
        setTimeout(() => {
          const container = containerRef.current
          if (container) {
            container.scrollTop = container.scrollHeight
          }
        }, 0)
      })
    }
  }, [filteredLogs])

  const scrollToTop = () => {
    containerRef.current?.scrollTo({ top: 0, behavior: 'smooth' })
    autoScroll.current = false
  }

  const scrollToBottom = () => {
    const container = containerRef.current
    container?.scrollTo({ top: container.scrollHeight, behavior: 'smooth' })
    autoScroll.current = true
  }

  // EN: Manage viewport height within this component using dvh/vh caps and overscroll-contain to prevent scroll chaining on mobile and desktop.
  // JA: モバイルおよびデスクトップでのスクロール連鎖を防ぐため、dvh/vh 上限と overscroll-contain を用いて表示高さをこのコンポーネント内で完結させる。
  return (
    <div className="card-puffy relative flex flex-col overflow-hidden p-0">
      {/* EN: Search and category filter toolbar. / JA: 検索およびカテゴリフィルタツールバー。 */}
      <div className={`flex shrink-0 items-center gap-2 p-3 ${CONSOLE_HEADER_BG_CLS}`}>
        <ConsoleFilter serverType={serverType} selectedCategories={selectedCategories} onChange={setSelectedCategories} />
        <div className="flex flex-1 items-center gap-2 rounded-xl border border-pastel-blue/30 bg-white px-3 py-1.5 dark:border-gray-700 dark:bg-gray-900">
          <Search size={14} className="text-gray-400" />
          <input
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder={t('console.search_placeholder')}
            className="w-full border-none bg-transparent text-sm text-gray-700 focus:outline-none dark:text-gray-200"
          />
          {matchIndices.length > 0 && (
            <span className="whitespace-nowrap text-xs text-gray-400">
              {currentMatchIdx + 1} / {matchIndices.length}
            </span>
          )}
          {searchQuery && matchIndices.length === 0 && (
            <span className="whitespace-nowrap text-xs text-gray-400">{t('console.search_no_results')}</span>
          )}
        </div>
        <div className="flex gap-1">
          <button onClick={prevMatch} disabled={matchIndices.length === 0} className="rounded-lg border border-pastel-blue/30 bg-white p-1.5 transition-colors hover:bg-pastel-blue/20 disabled:opacity-50 dark:border-gray-700 dark:bg-gray-800" title={t('console.search_prev')} aria-label={t('console.search_prev')}>
            <ChevronUp size={16} className="text-gray-600 dark:text-gray-300" />
          </button>
          <button onClick={nextMatch} disabled={matchIndices.length === 0} className="rounded-lg border border-pastel-blue/30 bg-white p-1.5 transition-colors hover:bg-pastel-blue/20 disabled:opacity-50 dark:border-gray-700 dark:bg-gray-800" title={t('console.search_next')} aria-label={t('console.search_next')}>
            <ChevronDown size={16} className="text-gray-600 dark:text-gray-300" />
          </button>
        </div>
      </div>

      {/* EN: Scrollable log viewer container with light/dark surface contrast and viewport boundary constraints.
          JA: ライト・ダーク両対応の背景コントラストとビューポート境界制約を備えたスクロール可能なログ表示コンテナ。 */}
      <div
        ref={containerRef}
        onScroll={handleScroll}
        className={`relative min-h-[16rem] max-h-[calc(100dvh-22rem)] overflow-y-auto overscroll-contain p-4 font-mono text-sm lg:max-h-[calc(100vh-24rem)] ${CONSOLE_VIEWPORT_BG_CLS}`}
      >
        {serverStopped && filteredLogs.length === 0 ? (
          <p className="text-gray-500 dark:text-gray-400">{t('console.server_offline_hint')}</p>
        ) : filteredLogs.length === 0 ? (
          <p className="text-gray-500 dark:text-gray-400">
            {connected ? t('console.no_logs_connected') : t('console.no_logs_connecting')}
          </p>
        ) : (
          filteredLogs.map((rawLine, i) => {
            const isCurrentMatch = matchIndices[currentMatchIdx] === i
            // EN: Translate backend '[SectorTail] [i18n:...]' system messages into the active user locale when defined.
            // JA: バックエンド配信の '[SectorTail] [i18n:...]' 形式システムメッセージを現在言語へ翻訳する。
            let line = rawLine
            const parsed = parseI18nLine(rawLine)
            if (parsed) {
              const translated = t(parsed.key, parsed.params)
              if (translated && translated !== parsed.key) {
                line = `${parsed.prefix} [!] ${translated}`
              }
            }
            return (
              <div
                key={i}
                ref={(el) => {
                  lineRefs.current[i] = el
                }}
                className={`whitespace-pre-wrap break-all leading-relaxed ${getLogLineColorClass(rawLine)} ${
                  isCurrentMatch ? 'bg-yellow-50 dark:bg-yellow-900/20' : ''
                }`}
              >
                <HighlightedLine line={line} query={searchQuery} isCurrentMatch={isCurrentMatch} />
              </div>
            )
          })
        )}
        <div ref={logsEndRef} />
      </div>

      {/* EN: Top and bottom jump action buttons. / JA: 最上部および最下部ジャンプボタン。 */}
      <div className="absolute right-6 bottom-6 flex flex-col gap-2">
        <button
          onClick={scrollToTop}
          className="rounded-full border border-pastel-blue/30 bg-white p-2 text-gray-500 shadow-puffy transition-colors hover:text-blue-500 dark:border-gray-700 dark:bg-gray-800"
          title={t('console.jump_top')}
          aria-label={t('console.jump_top')}
        >
          <ArrowUpToLine size={18} />
        </button>
        <button
          onClick={scrollToBottom}
          className="rounded-full border border-pastel-blue/30 bg-white p-2 text-gray-500 shadow-puffy transition-colors hover:text-blue-500 dark:border-gray-700 dark:bg-gray-800"
          title={t('console.jump_bottom')}
          aria-label={t('console.jump_bottom')}
        >
          <ArrowDownToLine size={18} />
        </button>
      </div>
    </div>
  )
}
