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
  [/\[Sector-?Tail\]/,        'text-cyan-600 dark:text-cyan-400'],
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

// [改修①-2/i18n] バックエンドがコンソールへ配信するユーザー向けシステム
// メッセージの形式。``[i18n:<key>?param=value&...]`` を検出して現在の表示言語
// (ja_JP / en_US) に翻訳する。従来形式 (生テキスト) のメッセージはそのまま表示する。
const I18N_LINE_RE = /^(\[Sector-?Tail\])\s*\[i18n:([a-zA-Z0-9_.]+)((?:\?[^\]]*)?)\]$/

function parseI18nLine(line: string): { prefix: string, key: string, params: Record<string, string> } | null {
  const m = line.match(I18N_LINE_RE)
  if (!m) return null
  const params: Record<string, string> = {}
  const q = m[3] || ''
  if (q.startsWith('?')) {
    for (const pair of q.slice(1).split('&')) {
      if (!pair) continue
      const eq = pair.indexOf('=')
      if (eq > 0) {
        params[decodeURIComponent(pair.slice(0, eq))] = decodeURIComponent(pair.slice(eq + 1))
      }
    }
  }
  return { prefix: m[1], key: m[2], params }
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

  // Search handling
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
    const container = containerRef.current
    if (el && container) {
      autoScroll.current = false
      // [改修①] scrollIntoView は祖先のスクロールコンテナ (ページ本体) まで
      // スクロールさせてしまい、ページ上部の「サーバー詳細に戻る」ボタンが
      // 画面外に押し出される原因となっていた。
      // スクロールをログ領域の内部に限定するため、offsetTop から目標位置を
      // 計算して container.scrollTo() を使う。
      // (container には relative が指定済みのため offsetTop はコンテナ基準)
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

  useEffect(() => {
    if (autoScroll.current) {
      requestAnimationFrame(() => {
        setTimeout(() => {
          // [改修①] 不具合の主因: logsEndRef.scrollIntoView() は祖先の
          // スクロールコンテナ (ページ本体) まで巻き込んでスクロールするため、
          // ログ受信のたびにページ全体が下へ引きずられ、戻るボタンが
          // ページ上部に隠れてしまっていた。
          // containerRef 上で scrollTop を直接設定し、スクロールをログ領域の
          // 内部に完全に閉じ込める。OS/ブラウザ非依存の DOM API 変更。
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
    // [改修①] scrollIntoView からコンテナ内 scrollTo へ変更し、
    // ページ本体を一切スクロールさせないようにする。
    const container = containerRef.current
    container?.scrollTo({ top: container.scrollHeight, behavior: 'smooth' })
    autoScroll.current = true
  }

  // [今回改修 ②] コンソールログ領域の高さ制御について
  //   親ページ (console/page.tsx) 側の h-[calc(100dvh-…)] + overflow-hidden +
  //   overscroll-contain 固定レイアウトを撤去したため、ログ表示領域の高さ制御は
  //   このコンポーネント側で完結させる。
  //     - min-h : ログが空でも最低限の高さは確保 (視認性維持)
  //     - max-h : ログが大量に届いても親ページを押し流さないよう上限を設ける
  //         * lg: (デスクトップ)   → 100vh - 24rem (ヘッダー行 / コマンド行分)
  //         * それ以外 (モバイル) → 100dvh - 22rem
  //           (dvh を使うことで、モバイルブラウザのアドレスバー表示/非表示や
  //            ソフトキーボードの開閉に追従できる。キーボード表示中はビューが
  //            自然に縮み、閉じたら元に戻る)
  //     - overflow-y-auto でこの領域内部のみをスクロールさせる。
  //   親側は通常フローなので、キーボードを閉じた後は指スクロールで
  //   「サーバー詳細に戻る」ボタンが必ず再表示される。
  //   min-h-0 / flex-1 のような親高さ依存 CSS は撤去 (親が固定高さでなくなった
  //   ため、これらは 0 高さに畳まれてログが見えなくなる)。
  //
  //   overscroll-contain はここに残す:
  //     - この要素の内部スクロールをページに連鎖させないだけで、
  //       ページ全体のスクロールロックは引き起こさないため安全。
  //     - モバイルで「ログの端まで来たら親ページが動く」チェイン挙動を防ぐ。
  return (
    <div className="card-puffy relative flex flex-col overflow-hidden p-0">
      {/* Search / filter toolbar */}
      <div className="flex shrink-0 items-center gap-2 p-3 bg-pastel-blue/10 dark:bg-dream-surface border-b border-pastel-blue/20 dark:border-dream-border">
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
          <button onClick={prevMatch} disabled={matchIndices.length === 0} className="p-1.5 rounded-lg bg-white dark:bg-gray-800 border border-pastel-blue/30 dark:border-gray-700 disabled:opacity-50 hover:bg-pastel-blue/20 transition-colors" title={t('console.search_prev')} aria-label={t('console.search_prev')}>
            <ChevronUp size={16} className="text-gray-600 dark:text-gray-300" />
          </button>
          <button onClick={nextMatch} disabled={matchIndices.length === 0} className="p-1.5 rounded-lg bg-white dark:bg-gray-800 border border-pastel-blue/30 dark:border-gray-700 disabled:opacity-50 hover:bg-pastel-blue/20 transition-colors" title={t('console.search_next')} aria-label={t('console.search_next')}>
            <ChevronDown size={16} className="text-gray-600 dark:text-gray-300" />
          </button>
        </div>
      </div>

      {/*
        [今回改修 ②] ログ表示領域。親ページ (console/page.tsx) を通常フローに
        戻したため、高さ制御はここで完結させる。
          - min-h-[16rem]                     : ログ空でも最低限見える
          - max-h-[calc(100dvh-22rem)]        : モバイルでキーボード開閉に追従
          - lg:max-h-[calc(100vh-24rem)]      : PC はビューポート基準
          - overflow-y-auto                   : ログはこの領域内でのみスクロール
          - overscroll-contain                : ページ本体へのスクロール連鎖を抑止
        これにより、ログが多くても親 UI (戻るボタン / ヘッダー / コマンド入力)
        は絶対に押し出されず、かつキーボードを閉じれば親ページも自由に
        スクロールできるため戻るボタンが必ず再表示できる。
      */}
      <div
        ref={containerRef}
        onScroll={handleScroll}
        className="relative min-h-[16rem] max-h-[calc(100dvh-22rem)] lg:max-h-[calc(100vh-24rem)] overflow-y-auto overscroll-contain bg-white/50 p-4 font-mono text-sm dark:bg-gray-950"
      >
        {serverStopped && filteredLogs.length === 0 ? (
          <p className="text-gray-500">{t('console.server_offline_hint')}</p>
        ) : filteredLogs.length === 0 ? (
          <p className="text-gray-500 dark:text-gray-600">
            {connected ? t('console.no_logs_connected') : t('console.no_logs_connecting')}
          </p>
        ) : (
          filteredLogs.map((rawLine, i) => {
            const isMatch = matchIndices.includes(i)
            const isCurrentMatch = matchIndices[currentMatchIdx] === i
            // [改修①-2/i18n] バックエンド配信の i18n 形式メッセージを現在言語へ翻訳する。
            // 翻訳キーが未定義の場合 (t() がキー文字列をそのまま返す) は
            // 生の行をそのまま表示して情報が失われないようにする。
            let line = rawLine
            const parsed = parseI18nLine(rawLine)
            if (parsed) {
              const translated = t(parsed.key, parsed.params)
              if (translated && translated !== parsed.key) {
                line = `${parsed.prefix} ⚠️ ${translated}`
              }
            }
            return (
              <div
                key={i}
                ref={el => { lineRefs.current[i] = el }}
                className={`leading-relaxed whitespace-pre-wrap break-all ${lineColor(rawLine)} ${isCurrentMatch ? 'bg-yellow-50 dark:bg-yellow-900/20' : ''}`}
              >
                <HighlightedLine line={line} query={searchQuery} isCurrentMatch={isCurrentMatch} />
              </div>
            )
          })
        )}
        <div ref={logsEndRef} />
      </div>

      {/* Jump buttons (FAB) */}
      <div className="absolute right-6 bottom-6 flex flex-col gap-2">
        <button onClick={scrollToTop} className="p-2 rounded-full bg-white dark:bg-gray-800 shadow-puffy border border-pastel-blue/30 dark:border-gray-700 text-gray-500 hover:text-blue-500 transition-colors" title={t('console.jump_top')} aria-label={t('console.jump_top')}>
          <ArrowUpToLine size={18} />
        </button>
        <button onClick={scrollToBottom} className="p-2 rounded-full bg-white dark:bg-gray-800 shadow-puffy border border-pastel-blue/30 dark:border-gray-700 text-gray-500 hover:text-blue-500 transition-colors" title={t('console.jump_bottom')} aria-label={t('console.jump_bottom')}>
          <ArrowDownToLine size={18} />
        </button>
      </div>
    </div>
  )
}
