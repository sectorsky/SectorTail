'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: About modal displaying app information, system versions, and third-party dependency licenses.
 * JA: アプリケーション情報、稼働バージョン、およびサードパーティ依存ライセンス一覧を表示する共通モーダル。
 */
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import Link from 'next/link'
import { AnimatePresence, motion } from 'framer-motion'
import { ArrowUpCircle, Award, ChevronDown, Heart, Info, Package, Search, Sparkles, X, ExternalLink } from 'lucide-react'
import toast from 'react-hot-toast'
import LoadingSpinner from '@/components/LoadingSpinner'

import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useSystemUpdateCheck } from '@/hooks/useSystemUpdateCheck'
import { getApiBase } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import { AppInfo, appInfo, resolveLocalizedText } from '@/lib/appInfo'

type TabKey = 'app' | 'node' | 'python'
type Ecosystem = 'node' | 'python'

interface LicenseSummary {
  app?: Partial<AppInfo> & { name: string; version: string }
  generated: { node: number; python: number }
  node: Array<Record<string, any>>
  python: Array<Record<string, any>>
  /**
   * EN: Version identifier for license change detection generated from mtime_ns and size.
   * JA: mtime_ns とファイルサイズから生成されるライセンス更新検知用バージョン識別子。
   */
  etag?: string
}

type DetailState =
  | { status: 'loading' }
  | { status: 'ok'; data: Record<string, any> }
  | { status: 'error'; message: string }

const TABS: { key: TabKey; labelKey: string }[] = [
  { key: 'app', labelKey: 'about.tab_app' },
  { key: 'node', labelKey: 'about.tab_node' },
  { key: 'python', labelKey: 'about.tab_python' },
]

/**
 * EN: Initial rendering count and incremental count per 'show more' action.
 * JA: 段階的描画の初期表示件数および「さらに表示」1 回あたりの追加表示件数。
 */
const INITIAL_VISIBLE_COUNT = 50
const VISIBLE_COUNT_STEP = 100

/**
 * EN: Polling interval for detecting license file updates while the modal is visible.
 * JA: モーダル表示中にライセンスファイルの更新を検知するためのポーリング間隔。
 */
const META_POLL_INTERVAL_MS = 30_000

/**
 * EN: Fetch with timeout using AbortSignal.timeout() falling back to setTimeout and controller.abort().
 * JA: AbortSignal.timeout() を優先し、非対応時は setTimeout と controller.abort() にフォールバックするフェッチ関数。
 */
async function fetchWithTimeout(url: string, timeoutMs: number): Promise<Response> {
  const controller = new AbortController()
  let timeoutId: ReturnType<typeof setTimeout> | null = null
  let signal: AbortSignal = controller.signal
  try {
    const anySignal = AbortSignal as any
    if (typeof anySignal?.timeout === 'function') {
      signal = anySignal.timeout(timeoutMs)
    } else {
      timeoutId = setTimeout(() => controller.abort(), timeoutMs)
    }
  } catch { /* noop */ }
  try {
    return await fetch(url, { signal })
  } finally {
    if (timeoutId) clearTimeout(timeoutId)
  }
}

/**
 * EN: Throws an HTTP error wrapping response detail for extraction by extractErrorMessage.
 * JA: extractErrorMessage で抽出可能な形式で HTTP エラーレスポンス detail をラップしてスローします。
 */
async function throwHttpError(res: Response): Promise<never> {
  let detail: unknown = null
  try { detail = (await res.json())?.detail } catch { /* noop */ }
  throw { response: { status: res.status, data: { detail } } }
}

/**
 * EN: Categorizes license fetch exceptions and maps them to localized error translation keys.
 * JA: ライセンス取得例外の種別を判定し、対応するローカライズエラーキーにマッピングします。
 */
function classifyLicenseError(
  err: unknown,
  t: (key: string, params?: Record<string, string | number>) => string,
): string {
  const e = err as any
  if (e?.name === 'AbortError' || e?.name === 'TimeoutError') {
    return t('licenses.api.timeout')
  }
  if (e?.response?.status != null) {
    return extractErrorMessage(e, t('licenses.api.unavailable'), t)
  }
  return t('licenses.api.network_error')
}

export default function AboutAppModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t, lang } = useI18n()
  const { user } = useAuth()
  const { info: updateInfo } = useSystemUpdateCheck()
  const isAdmin = Boolean(user && user.is_active && user.role === 'admin')
  const [tab, setTab] = useState<TabKey>('app')
  const [query, setQuery] = useState('')
  const [summary, setSummary] = useState<LicenseSummary | null>(null)

  const activeAppInfo: AppInfo = {
    ...appInfo,
    ...(summary?.app ?? {}),
    copyright: {
      ...appInfo.copyright,
      ...(summary?.app?.copyright ?? {}),
    },
    tagline: {
      ...appInfo.tagline,
      ...(summary?.app?.tagline ?? {}),
    },
    description: {
      ...appInfo.description,
      ...(summary?.app?.description ?? {}),
    },
    license: {
      ...appInfo.license,
      ...(summary?.app?.license ?? {}),
      summary: {
        ...appInfo.license.summary,
        ...(summary?.app?.license?.summary ?? {}),
      },
    },
    legal: {
      disclaimer: {
        ...(appInfo.legal?.disclaimer ?? {}),
        ...(summary?.app?.legal?.disclaimer ?? {}),
      },
      trademarks: {
        ...(appInfo.legal?.trademarks ?? {}),
        ...(summary?.app?.legal?.trademarks ?? {}),
      },
    },
  }
  const [summaryLoading, setSummaryLoading] = useState(false)
  const [summaryError, setSummaryError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)
  const [expandedKey, setExpandedKey] = useState<string | null>(null)
  const [details, setDetails] = useState<Record<string, DetailState>>({})
  // 詳細の二重フェッチ防止 (パッケージごとに 1 回のみ要求する)。
  const requestedRef = useRef<Set<string>>(new Set())
  const [isDesktop, setIsDesktop] = useState(false)
  // EN: Incremental rendering display count shared across tabs.
  // JA: タブ間で共通保持する段階的描画の表示件数。
  // タブ切替 / 検索クエリ変更時に初期値へリセットする)。
  const [visibleCount, setVisibleCount] = useState(INITIAL_VISIBLE_COUNT)
  // EN: ETag stored during summary retrieval for change detection.
  // JA: 更新検知ポーリングの比較元として保持する etag。
  const [summaryEtag, setSummaryEtag] = useState<string | null>(null)
  // EN: Ref mirroring latest t translator to exclude from effect dependencies.
  // JA: effect 依存配列から除外するための最新翻訳関数参照ミラー。
  // summary の有無判定は state でなくこの ref を使い、effect の自己キャンセルを防ぐ。
  const summaryRef = useRef<LicenseSummary | null>(null)
  const tRef = useRef(t)
  useEffect(() => {
    summaryRef.current = summary
    tRef.current = t
  })

  // EN: IntersectionObserver for infinite scrolling.
  // JA: 無限スクロール用 IntersectionObserver。
  const observerRef = useRef<IntersectionObserver | null>(null)
  const loadMoreRef = useCallback((node: HTMLDivElement | null) => {
    if (observerRef.current) {
      observerRef.current.disconnect()
      observerRef.current = null
    }
    if (node) {
      observerRef.current = new IntersectionObserver((entries) => {
        if (entries[0].isIntersecting) {
          setVisibleCount((c) => c + VISIBLE_COUNT_STEP)
        }
      }, { rootMargin: '100px' })
      observerRef.current.observe(node)
    }
  }, [])

  // PC / モバイルの出現アニメーション分岐用 (SSR 安全のため useEffect 内でのみ window を参照)。
  useEffect(() => {
    const mq = window.matchMedia('(min-width: 1024px)')
    const update = () => setIsDesktop(mq.matches)
    update()
    mq.addEventListener('change', update)
    return () => mq.removeEventListener('change', update)
  }, [])

  // Esc キーで閉じる + 背面スクロール抑止 (アンマウント時に必ず復元)。
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    document.addEventListener('keydown', onKey)
    const prevOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.removeEventListener('keydown', onKey)
      document.body.style.overflow = prevOverflow
    }
  }, [open, onClose])

  // EN: Preceding effect initializing loading indicator.
  // JA: ローディング表示を開始する先行 effect。
  // open / reloadKey が立ち上がったタイミングでだけローディング状態を初期化する。
  // summary の判定は state ではなく ref のミラーを使い、この effect の依存配列に
  // summary / summaryLoading / t を含めない (フェッチ effect との分離)。
  useEffect(() => {
    if (open && !summaryRef.current) setSummaryLoading(true)
  }, [open, reloadKey])

  // EN: Fetch summary on modal open using simple cache.
  // JA: open 時にサマリーを取得（取得済みなら再利用するキャッシュ方式）。
  // バックエンド未到達 (ログイン前・オフライン) でも例外を投げず、
  // EN: Fallback to categorized inline error display and retry button.
      // JA: エラー分類済みのインライン表示および再試行ボタンにフォールバック。
  // 中断はフラグではなく AbortController で行い、中断されていない限り
  // 成功結果は必ず state に反映する (成功した fetch を自分で捨てない)。
  useEffect(() => {
    if (!open || summaryRef.current) return
    const controller = new AbortController()
    const { signal } = controller
    setSummaryError(null)
    fetchWithTimeout(`${getApiBase()}/api/licenses/summary`, 8000)
      .then(async (res) => {
        if (!res.ok) await throwHttpError(res)
        return (await res.json()) as LicenseSummary
      })
      .then((data) => {
        // EN: Treat unparseable responses as corrupted even on HTTP 200.
        // JA: 200 応答でも配列構造が破損している場合はエラー扱いとする。
        if (!data || !Array.isArray(data.node) || !Array.isArray(data.python)) {
          throw { response: { status: 200, data: { detail: 'licenses:api.corrupt' } } }
        }
        if (signal.aborted) return
        setSummary(data)
        // EN: Retain ETag as base comparator for update polling.
        // JA: 更新検知ポーリングの比較元となる etag を保持。
        setSummaryEtag(typeof data.etag === 'string' ? data.etag : null)
      })
      .catch((err) => {
        if (signal.aborted) return
        // EN: Ignore abort controller cancellations without triggering errors.
        // JA: AbortController による中断はエラー表示しない。
        if ((err as any)?.name === 'AbortError' && signal.aborted) return
        setSummaryError(classifyLicenseError(err, tRef.current))
      })
      .finally(() => {
        if (signal.aborted) return
        setSummaryLoading(false)
      })
    return () => { controller.abort() }
  }, [open, reloadKey])

  // EN: Real-time update reflection for license JSON.
  // JA: ライセンス JSON 更新の即時反映。
  // モーダル表示中かつサマリー取得成功後のみ、GET /api/licenses/meta を定期ポーリングし、
  // etag 差分検知時にサマリー / 詳細キャッシュを破棄して自動再取得 + トースト通知する。
  // タブが非表示の間はポーリングしない (モバイルのバッテリ配慮)。
  // ポーリングの fetch 失敗時は何もしない (次回に委ねる。トーストも出さない)。
  useEffect(() => {
    if (!open || !summaryEtag) return
    const intervalId = setInterval(() => {
      if (document.visibilityState !== 'visible') return
      fetch(`${getApiBase()}/api/licenses/meta`)
        .then(async (res) => {
          if (!res.ok) return
          const data = (await res.json()) as { etag?: string }
          if (typeof data?.etag !== 'string' || data.etag === summaryEtag) return
          // 更新検知: 一時状態とキャッシュを破棄して reloadKey で再取得経路に乗せる。
          requestedRef.current.clear()
          setDetails({})
          setExpandedKey(null)
          setSummary(null)
          setSummaryError(null)
          setSummaryEtag(null)
          setReloadKey((k) => k + 1)
          toast.success(tRef.current('licenses.updated_toast'))
        })
        .catch(() => { /* 次回ポーリングに委ねる */ })
    }, META_POLL_INTERVAL_MS)
    return () => clearInterval(intervalId)
  }, [open, summaryEtag])

  // EN: Reset transient inspection states when modal closes.
    // JA: モーダルを閉じるタイミングで一時状態をリセット。
  // 詳細取得失敗の持ち越し (requestedRef 残存による再試行不能) を防ぐ。
  // EN: Preserve summary and summaryEtag to allow cached re-opening.
    // JA: 再オープン時の高速表示のため summary と summaryEtag は保持。
  // (開くたびの全件再取得は避ける)。
  useEffect(() => {
    if (open) return
    requestedRef.current.clear()
    setDetails({})
    setExpandedKey(null)
    setQuery('')
  }, [open])

  const retrySummary = () => {
    // EN: Full reset discarding detailed cache before re-fetching.
    // JA: 詳細キャッシュも含めて破棄してから完全再取得。
    requestedRef.current.clear()
    setDetails({})
    setExpandedKey(null)
    setSummary(null)
    setSummaryEtag(null)
    setSummaryError(null)
    setSummaryLoading(false)
    setReloadKey((k) => k + 1)
  }

  // アコーディオン展開時に詳細を遅延フェッチ (パッケージごとに 1 回のみ)。
  const loadDetail = useCallback(async (ecosystem: Ecosystem, id: string) => {
    const cacheKey = `${ecosystem}:${id}`
    if (requestedRef.current.has(cacheKey)) return
    requestedRef.current.add(cacheKey)
    setDetails((prev) => ({ ...prev, [cacheKey]: { status: 'loading' } }))
    try {
      const res = await fetchWithTimeout(
        `${getApiBase()}/api/licenses/${ecosystem}/detail?id=${encodeURIComponent(id)}`,
        8000,
      )
      if (!res.ok) await throwHttpError(res)
      const data = (await res.json()) as Record<string, any>
      setDetails((prev) => ({ ...prev, [cacheKey]: { status: 'ok', data } }))
    } catch (err) {
      // 再試行できるよう要求済みマークを戻す。
      requestedRef.current.delete(cacheKey)
      setDetails((prev) => ({
        ...prev,
        [cacheKey]: { status: 'error', message: classifyLicenseError(err, tRef.current) },
      }))
    }
  }, [])

  const toggleRow = useCallback((ecosystem: Ecosystem, id: string) => {
    const cacheKey = `${ecosystem}:${id}`
    if (expandedKey === cacheKey) {
      setExpandedKey(null)
      return
    }
    setExpandedKey(cacheKey)
    void loadDetail(ecosystem, id)
  }, [expandedKey, loadDetail])

  // 検索フィルタ (パッケージ名・ライセンス名の部分一致・大文字小文字無視・クライアント側)。
  const normalizedQuery = query.trim().toLowerCase()
  const nodeItems = (summary?.node ?? []).filter((p) =>
    !normalizedQuery
    || String(p.id ?? '').toLowerCase().includes(normalizedQuery)
    || String(p.licenses ?? '').toLowerCase().includes(normalizedQuery),
  )
  const pythonItems = (summary?.python ?? []).filter((p) =>
    !normalizedQuery
    || String(p.id ?? '').toLowerCase().includes(normalizedQuery)
    || String(p.Name ?? '').toLowerCase().includes(normalizedQuery)
    || String(p.License ?? '').toLowerCase().includes(normalizedQuery),
  )

  const renderDetailRow = (label: string, value: ReactNode) => (
    <div className="flex flex-col gap-0.5">
      <p className="text-[11px] font-black uppercase tracking-wider text-gray-400">{label}</p>
      <div className="text-sm font-semibold text-gray-700 dark:text-gray-200 break-all">{value}</div>
    </div>
  )

  const renderExternalLink = (url: string) => (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      className="text-blue-500 underline decoration-dotted underline-offset-2 hover:text-blue-600"
    >
      {url}
    </a>
  )

  const renderLicenseText = (text: unknown) => (
    <div className="flex flex-col gap-1">
      <p className="text-[11px] font-black uppercase tracking-wider text-gray-400">
        {t('about.license_text_heading')}
      </p>
      {typeof text === 'string' && text ? (
        // XSS 防止: 必ず文字列として描画する (dangerouslySetInnerHTML 不使用)。
        <pre className="max-h-64 overflow-y-auto whitespace-pre-wrap break-all rounded-xl bg-gray-50 p-3 font-mono text-xs text-gray-600 dark:bg-dream-bg dark:text-gray-300">
          {text}
        </pre>
      ) : (
        <p className="inline-flex w-fit items-center rounded-full bg-amber-100 px-3 py-1 text-xs font-bold text-amber-700 dark:bg-amber-900/40 dark:text-amber-300">
          {t('licenses.missing_text')}
        </p>
      )}
    </div>
  )

  const renderBundled = (bundled: unknown) => {
    if (!Array.isArray(bundled) || bundled.length === 0) return null
    return (
      <div className="flex flex-col gap-1">
        <p className="text-[11px] font-black uppercase tracking-wider text-gray-400">
          {t('about.detail_label_bundled')}
        </p>
        <div className="space-y-2">
          {bundled.map((item: any, idx: number) => (
            <div key={idx} className="rounded-xl bg-gray-50 p-3 dark:bg-dream-bg">
              <p className="text-xs font-bold text-gray-700 dark:text-gray-200">
                {String(item?.name ?? item?.package ?? '')}
                {item?.licenses ? ` (${String(item.licenses)})` : ''}
              </p>
              {typeof item?.licenseText === 'string' && item.licenseText && (
                <pre className="mt-1 max-h-40 overflow-y-auto whitespace-pre-wrap break-all font-mono text-[11px] text-gray-500 dark:text-gray-400">
                  {item.licenseText}
                </pre>
              )}
            </div>
          ))}
        </div>
      </div>
    )
  }

  const renderNodeDetail = (data: Record<string, any>) => {
    const repo = typeof data.repository === 'string'
      ? data.repository
      : (data.repository?.url ?? data.repository?.URL ?? null)
    return (
      <div className="space-y-3">
        {(data.publisher || data.email) &&
          renderDetailRow(
            t('about.detail_label_publisher'),
            [data.publisher, data.email].filter(Boolean).join(' / '),
          )}
        {repo && renderDetailRow(t('about.detail_label_repository'), renderExternalLink(String(repo)))}
        {data.copyrightHolder &&
          renderDetailRow(t('about.detail_label_copyright_holder'), String(data.copyrightHolder))}
        {renderLicenseText(data.licenseText)}
        {typeof data.noticeText === 'string' && data.noticeText && (
          <div className="flex flex-col gap-1">
            <p className="text-[11px] font-black uppercase tracking-wider text-gray-400">
              {t('about.detail_label_notice')}
            </p>
            <pre className="max-h-40 overflow-y-auto whitespace-pre-wrap break-all rounded-xl bg-gray-50 p-3 font-mono text-xs text-gray-600 dark:bg-dream-bg dark:text-gray-300">
              {data.noticeText}
            </pre>
          </div>
        )}
        {renderBundled(data.bundledLicenses)}
      </div>
    )
  }

  const renderPythonDetail = (data: Record<string, any>) => (
    <div className="space-y-3">
      {data.License && renderDetailRow(t('about.detail_label_license'), String(data.License))}
      {data.URL && renderDetailRow(t('about.detail_label_repository'), renderExternalLink(String(data.URL)))}
      {data.CopyrightHolder &&
        renderDetailRow(t('about.detail_label_copyright_holder'), String(data.CopyrightHolder))}
      {renderLicenseText(data.LicenseText)}
      {typeof data.NoticeText === 'string' && data.NoticeText && (
        <div className="flex flex-col gap-1">
          <p className="text-[11px] font-black uppercase tracking-wider text-gray-400">
            {t('about.detail_label_notice')}
          </p>
          <pre className="max-h-40 overflow-y-auto whitespace-pre-wrap break-all rounded-xl bg-gray-50 p-3 font-mono text-xs text-gray-600 dark:bg-dream-bg dark:text-gray-300">
            {data.NoticeText}
          </pre>
        </div>
      )}
      {renderBundled(data.bundledLicenses)}
    </div>
  )

  const renderRow = (ecosystem: Ecosystem, item: Record<string, any>) => {
    const id = String(item.id ?? '')
    const license = ecosystem === 'node' ? item.licenses : item.License
    // EN: Retain stable key so expanded accordion items remain mounted.
    // JA: 展開中行が unmount されないよう安定キーを維持。
    // 現行どおり `${ecosystem}:${id}` を key に使う。
    const cacheKey = `${ecosystem}:${id}`
    const expanded = expandedKey === cacheKey
    const detail = details[cacheKey]
    return (
      <div
        key={cacheKey}
        // EN: Skip layout and painting for offscreen items via CSS content-visibility.
        // JA: 画面外行のレイアウト・ペイントをスキップさせる content-visibility 制御。
        // (Chrome/Edge/Firefox 108+ / Safari 17+ で有効、非対応環境では無害に無視される)。
        style={{ contentVisibility: 'auto', containIntrinsicSize: '0 44px' }}
        className="overflow-hidden rounded-2xl border border-pastel-blue/20 dark:border-dream-border"
      >
        <button
          type="button"
          onClick={() => toggleRow(ecosystem, id)}
          className="flex w-full items-center gap-2 px-4 py-2.5 text-left transition-colors hover:bg-pastel-blue/10 dark:hover:bg-dream-surface"
        >
          <Package size={14} className="flex-shrink-0 text-pastel-blue" />
          <span className="min-w-0 flex-1 truncate text-sm font-bold text-gray-700 dark:text-gray-200">
            {id}
          </span>
          {item.licenseTextMissing && (
            <span
              title={t('licenses.missing_text')}
              className="flex-shrink-0 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-black text-amber-700 dark:bg-amber-900/40 dark:text-amber-300"
            >
              !
            </span>
          )}
          {license && (
            <span className="flex-shrink-0 rounded-full bg-pastel-blue/20 px-2 py-0.5 text-[10px] font-black text-blue-700 dark:text-blue-300">
              {String(license)}
            </span>
          )}
          <ChevronDown
            size={16}
            className={`flex-shrink-0 text-gray-400 transition-transform ${expanded ? 'rotate-180' : ''}`}
          />
        </button>
        <AnimatePresence initial={false}>
          {expanded && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: 'auto', opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              transition={{ duration: 0.2 }}
              className="overflow-hidden"
            >
              <div className="border-t border-pastel-blue/20 px-4 pb-4 pt-3 dark:border-dream-border">
                {!detail || detail.status === 'loading' ? (
                  <p className="py-2 text-center text-sm font-bold text-gray-400">
                    {t('common.loading')}
                  </p>
                ) : detail.status === 'error' ? (
                  <div className="space-y-2 py-1">
                    <p className="text-sm font-bold text-red-500">{detail.message}</p>
                    <button
                      type="button"
                      onClick={() => void loadDetail(ecosystem, id)}
                      className="rounded-xl bg-pastel-blue/20 px-3 py-1.5 text-xs font-black text-blue-700 transition-colors hover:bg-pastel-blue/40 dark:text-blue-300"
                    >
                      {t('common.retry')}
                    </button>
                  </div>
                ) : ecosystem === 'node' ? (
                  renderNodeDetail(detail.data)
                ) : (
                  renderPythonDetail(detail.data)
                )}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    )
  }

  const renderOssTab = (ecosystem: Ecosystem) => {
    if (summaryLoading) {
      return (
        <p className="py-10 text-center text-sm font-bold text-gray-400">{t('common.loading')}</p>
      )
    }
    if (summaryError) {
      return (
        <div className="space-y-3 py-10 text-center">
          <p className="text-sm font-bold text-red-500">{summaryError}</p>
          <button
            type="button"
            onClick={retrySummary}
            className="rounded-2xl bg-pastel-blue/20 px-4 py-2 text-sm font-black text-blue-700 transition-colors hover:bg-pastel-blue/40 dark:text-blue-300"
          >
            {t('common.retry')}
          </button>
        </div>
      )
    }
    const items = ecosystem === 'node' ? nodeItems : pythonItems
    // EN: Incremental rendering showing initial batch first.
    // JA: 初回件数を制限して描画する段階的表示制御。
    // 残りは「さらに表示」押下で VISIBLE_COUNT_STEP 件ずつ追加する。
    const shownCount = Math.min(visibleCount, items.length)
    const visibleItems = items.slice(0, shownCount)
    const remaining = items.length - shownCount
    return (
      <div className="space-y-3">
        <h3 className="text-sm font-black text-gray-700 dark:text-gray-200">
          {t('about.oss_heading')}
        </h3>
        <div className="relative">
          <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            type="text"
            value={query}
            onChange={(e) => {
              // EN: Reset visible count on search query modification.
              // JA: 検索クエリ変更時は表示件数を初期値へリセット。
              setQuery(e.target.value)
              setVisibleCount(INITIAL_VISIBLE_COUNT)
            }}
            placeholder={t('about.search_placeholder')}
            className="w-full rounded-2xl border-2 border-pastel-blue/50 bg-white/80 py-2.5 pl-9 pr-4 text-sm font-semibold text-gray-800 transition-colors focus:border-pastel-blue focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
          />
        </div>
        <p className="text-xs font-bold text-gray-400">
          {t('about.packages_count', { count: items.length })}
        </p>
        {items.length > INITIAL_VISIBLE_COUNT && (
          <p className="text-xs font-semibold text-gray-400">
            {t('about.showing_count', { total: items.length, shown: shownCount })}
          </p>
        )}
        {items.length === 0 ? (
          <p className="py-6 text-center text-sm font-bold text-gray-400">{t('about.empty')}</p>
        ) : (
          <>
            <div className="space-y-2">{visibleItems.map((item) => renderRow(ecosystem, item))}</div>
            {remaining > 0 && (
              <div ref={loadMoreRef} className="py-4 flex justify-center">
                <LoadingSpinner size="sm" message={t('common.loading')} className="justify-center" />
              </div>
            )}
          </>
        )}
      </div>
    )
  }

  const renderAppTab = () => {
    const isJa = lang.startsWith('ja')
    const licenseName = isJa && activeAppInfo.license.name_ja
      ? activeAppInfo.license.name_ja
      : activeAppInfo.license.name

    return (
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-4 min-w-0">
            <div className="h-14 w-14 flex-shrink-0 overflow-hidden rounded-2xl shadow-btn">
              <img src={activeAppInfo.logo} alt={t('common.logo_alt')} className="h-full w-full object-contain" />
            </div>
            <div className="min-w-0">
              <p className="text-xl font-black text-gray-800 dark:text-white">{activeAppInfo.name}</p>
              <p className="text-sm font-semibold text-gray-500 dark:text-gray-400">
                {t('about.version_label')}: v{updateInfo?.current_version || activeAppInfo.version}
              </p>
              <p className="text-xs font-bold text-gray-400 dark:text-gray-500">
                © {activeAppInfo.copyright.year} {activeAppInfo.copyright.holder}
              </p>
            </div>
          </div>

          {isAdmin && (
            <Link
              href="/admin/update"
              onClick={() => {
                onClose()
                if (typeof window !== 'undefined' && window.location.pathname !== '/admin/update') {
                  window.dispatchEvent(new CustomEvent('navigation-start'))
                }
              }}
              className={
                updateInfo?.has_update
                  ? 'inline-flex items-center gap-2 rounded-2xl border border-amber-300/80 dark:border-dream-neon-yellow/50 bg-pastel-yellow/80 dark:bg-dream-neon-yellow/20 px-4 py-2 text-xs font-black text-amber-800 dark:text-dream-neon-yellow shadow-btn hover:scale-[1.02] transition-all'
                  : 'btn-puffy inline-flex items-center gap-2 px-4 py-2 text-xs font-black text-gray-800'
              }
            >
              {updateInfo?.has_update ? (
                <>
                  <Sparkles size={14} className="flex-shrink-0" />
                  <span>
                    v{updateInfo.current_version} → v{updateInfo.latest_version} ({t('update.badge_available')})
                  </span>
                </>
              ) : (
                <>
                  <ArrowUpCircle size={15} className="flex-shrink-0" />
                  <span>{t('about.open_system_update')}</span>
                </>
              )}
            </Link>
          )}
        </div>

        <p className="text-sm font-bold text-gray-700 dark:text-gray-200">
          {resolveLocalizedText(activeAppInfo.tagline, lang)}
        </p>

        <p className="text-sm leading-relaxed text-gray-600 dark:text-gray-300">
          {resolveLocalizedText(activeAppInfo.description, lang)}
        </p>

        <div className="rounded-2xl border border-pastel-blue/20 p-4 dark:border-dream-border">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-black text-gray-700 dark:text-gray-200">
              {t('about.app_license_heading')}
            </h3>
            <span className="rounded-full bg-pastel-blue/20 px-2.5 py-0.5 text-xs font-black text-blue-700 dark:text-blue-300">
              {activeAppInfo.license.spdx}
            </span>
          </div>

          <div className="mb-3 space-y-1">
            <p className="text-xs font-bold text-gray-700 dark:text-gray-200">
              {licenseName}
            </p>
            {activeAppInfo.license.url && (
              <a
                href={activeAppInfo.license.url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-xs font-semibold text-blue-500 underline decoration-dotted underline-offset-2 hover:text-blue-600"
              >
                <span>{activeAppInfo.license.url}</span>
                <ExternalLink size={12} className="flex-shrink-0" />
              </a>
            )}
          </div>

          <p className="whitespace-pre-line text-xs leading-relaxed text-gray-600 dark:text-gray-300">
            {resolveLocalizedText(activeAppInfo.license.summary, lang)}
          </p>
        </div>
        <div className="rounded-2xl border border-pastel-blue/20 bg-white/60 p-4 shadow-sm dark:border-dream-border dark:bg-dream-surface/60">
          <h4 className="mb-1.5 text-xs font-black text-gray-700 dark:text-gray-200">
            {t('about.disclaimer_heading')}
          </h4>
          <p className="whitespace-pre-line text-xs leading-relaxed text-gray-600 dark:text-gray-300">
            {resolveLocalizedText(activeAppInfo.legal?.disclaimer, lang, t('about.mojang_disclaimer'))}
          </p>
          <p className="mt-1.5 whitespace-pre-line text-xs leading-relaxed text-gray-500 dark:text-gray-400">
            {resolveLocalizedText(activeAppInfo.legal?.trademarks, lang, t('about.trademark_notice'))}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Link
            href="/support"
            onClick={() => onClose()}
            className="btn-puffy inline-flex items-center gap-1.5 rounded-2xl bg-gradient-to-r from-pastel-pink/70 to-pastel-purple/70 px-3.5 py-2 text-xs font-black text-gray-800 dark:from-dream-neon-pink/30 dark:to-dream-neon-purple/30 dark:text-white"
          >
            <Heart size={13} />
            <span>{t('about.support_link')}</span>
          </Link>
          <Link
            href="/contributors"
            onClick={() => onClose()}
            className="btn-puffy inline-flex items-center gap-1.5 rounded-2xl px-3.5 py-2 text-xs font-black text-gray-800 dark:text-white"
          >
            <Award size={13} />
            <span>{t('about.contributors_link')}</span>
          </Link>
        </div>
      </div>
    )
  }

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          // NavigationOverlay (z-[9999]) より上位に配置し、モバイルドロワーからも開けるようにする。
          className="fixed inset-0 z-[10000] flex items-end justify-center bg-black/40 backdrop-blur-sm lg:items-center lg:p-4"
          onClick={(e) => e.target === e.currentTarget && onClose()}
        >
          <motion.div
            initial={isDesktop ? { scale: 0.95, opacity: 0 } : { y: '100%' }}
            animate={isDesktop ? { scale: 1, opacity: 1 } : { y: 0 }}
            exit={isDesktop ? { scale: 0.95, opacity: 0 } : { y: '100%' }}
            transition={{ type: 'spring', damping: 26, stiffness: 320 }}
            // PC: 中央ダイアログ / モバイル: ボトムシート (dvh でアドレスバー変動に追従)。
            // ヘッダー固定 (flex-shrink-0) + 本文のみスクロール (flex-1 overflow-y-auto)。
            className="card-puffy flex h-[92dvh] w-full max-w-2xl flex-col overflow-hidden rounded-t-3xl lg:h-auto lg:max-h-[85vh] lg:rounded-3xl"
          >
            <div className="flex-shrink-0 border-b border-pastel-blue/20 dark:border-dream-border">
              <div className="flex items-center justify-between px-5 pb-2 pt-4">
                <h2 className="flex items-center gap-2 text-lg font-black text-gray-800 dark:text-white">
                  <Info size={18} className="text-pastel-blue" />
                  {t('about.title')}
                </h2>
                <button
                  type="button"
                  onClick={onClose}
                  aria-label={t('common.close')}
                  className="rounded-xl p-1.5 text-gray-400 transition-colors hover:bg-gray-100 dark:hover:bg-dream-bg"
                >
                  <X size={18} />
                </button>
              </div>
              <div className="flex gap-1 overflow-x-auto px-5 pb-3">
                {TABS.map(({ key, labelKey }) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => {
                      setTab(key)
                      // EN: Reset visible count when switching tabs.
                      // JA: タブ切替時は表示件数を初期値へリセット。
                      setQuery('')
                      setExpandedKey(null)
                      setVisibleCount(INITIAL_VISIBLE_COUNT)
                    }}
                    className={`flex-shrink-0 whitespace-nowrap rounded-full px-3 py-1.5 text-xs font-black transition-all ${
                      tab === key
                        ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-gray-800 shadow-btn'
                        : 'text-gray-500 hover:bg-pastel-blue/20 dark:text-gray-400 dark:hover:bg-dream-surface'
                    }`}
                  >
                    {t(labelKey)}
                  </button>
                ))}
              </div>
            </div>
            <div className="flex-1 overflow-y-auto px-5 py-4">
              {tab === 'app' ? renderAppTab() : renderOssTab(tab)}
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}
