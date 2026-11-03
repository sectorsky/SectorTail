'use client'
/**
 * AboutAppModal — 「アプリについて」共通モーダル
 *
 * [今回追加: ライセンス画面 TSK-02]
 *   - ログイン前 (app/page.tsx) / ログイン後 (Sidebar.tsx) の双方から同一コンポーネントを開く。
 *   - コンテンツ構成 (タブ切り替え):
 *       タブ1 アプリ情報 (アプリ名 / バージョン / ライセンス・利用規約 [仮おき文言])
 *       タブ2 フロントエンド (Node.js) / タブ3 バックエンド (Python)
 *       → /api/licenses/summary の一覧をアコーディオン表示し、展開時に
 *         /node/detail / python/detail を遅延フェッチして本文・NOTICE・内包ライブラリを描画。
 *   - 閉じる操作: ①×ボタン ②オーバーレイクリック (e.target === e.currentTarget) ③Esc キー。
 *   - 表示中は document.body.style.overflow を切り替えて背面スクロールを抑止
 *     (クリーンアップで必ず復元)。
 *   - レスポンシブ: PC (lg 以上) は中央ダイアログ (max-w-2xl / max-h-[85vh])、
 *     モバイルは画面下部ボトムシート (h-[92dvh]・上辺のみ角丸・y スライドイン)。
 *     dvh 単位でモバイルブラウザのアドレスバー変動に追従する。
 *   - XSS 対策: ライセンス本文 / NOTICE は必ず文字列として描画
 *     (dangerouslySetInnerHTML 不使用・pre-wrap の <pre> 要素)。
 *   - 既存のモーダル規約 (card-puffy / AnimatePresence / dark: クラス) に準拠し、
 *     新規依存は追加しない (framer-motion / lucide-react / react-hot-toast は既存依存)。
 *   - 全文言は useI18n() の t() 経由 (about.* / licenses.* キー。ハードコード禁止)。
 *
 * [TSK-01: サマリー取得 useEffect の自己キャンセル (デッドロック) 修正]
 *   従来はフェッチ effect 内で setSummaryLoading(true) を呼び、依存配列に
 *   summaryLoading / summary / t を含めていたため、state 更新による effect 再実行で
 *   クリーンアップの cancelled = true が立ち、成功した fetch の結果が一切 state に
 *   反映されず「読み込み中...」のまま固定されていた (言語切替の t 参照変化でも同様)。
 *   修正後は:
 *     - ローディング開始を独立した先行 effect に分離し、フェッチ effect の依存は
 *       [open, reloadKey] のみとする (summary / summaryLoading / t への依存を排除)。
 *     - fetch の中断はフラグではなく AbortController で行い、中断されていない限り
 *       成功結果は必ず state に反映する。
 *     - 文言解決 (t) は tRef 経由で最新参照を使うため言語切替で effect が再実行されない。
 *
 * [TSK-02: 大量一覧の描画性能]
 *   新規 npm 依存は追加せず、CSS content-visibility: auto + 段階的描画
 *   (初期 INITIAL_VISIBLE_COUNT 件 +「さらに表示」で +VISIBLE_COUNT_STEP 件) で
 *   初回レンダリングコストを抑制する。検索・タブ切替時に表示件数を初期値へリセット。
 *
 * [TSK-03: ライセンス JSON 更新の即時反映]
 *   サマリー取得成功時に etag を保持し、モーダル表示中のみ META_POLL_INTERVAL_MS 間隔で
 *   GET /api/licenses/meta をポーリング (タブ非表示時はスキップ)。etag 差分検知時は
 *   サマリー・詳細キャッシュを破棄して自動再取得し、トーストで更新を通知する。
 *
 * [TSK-04: エラー識別 + モーダル再オープン時の状態リセット]
 *   タイムアウト (licenses.api.timeout) / HTTP エラー (バックエンド detail キー) /
 *   ネットワーク到達不能 (licenses.api.network_error) を識別して表示する。
 *   モーダルを閉じる (open: true → false) タイミングで details / requestedRef /
 *   expandedKey / query をリセットし、前回の失敗状態を持ち越さない
 *   (summary / summaryEtag は TSK-03 の即時反映機構が担保するため保持する)。
 */
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import Link from 'next/link'
import { AnimatePresence, motion } from 'framer-motion'
import { ArrowUpCircle, ChevronDown, Info, Package, Search, Sparkles, X, RefreshCw, ExternalLink } from 'lucide-react'
import toast from 'react-hot-toast'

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
  /** [TSK-03] 更新検知用バージョン識別子 (バックエンドが mtime_ns + size から生成) */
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

/** [TSK-02] 段階的描画の初期表示件数 / 「さらに表示」1 回あたりの追加件数。 */
const INITIAL_VISIBLE_COUNT = 50
const VISIBLE_COUNT_STEP = 100

/** [TSK-03] ライセンス更新検知ポーリング間隔 (モーダル表示中のみ)。 */
const META_POLL_INTERVAL_MS = 30_000

/**
 * [F-151 準拠] fetch タイムアウト。AbortSignal.timeout() を優先し、
 * 非対応環境では setTimeout + controller.abort() にフォールバックする
 * (いずれも Web 標準 API のみで OS 非依存)。I18nContext と同様に 8 秒。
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

/** HTTP エラーレスポンスの detail を extractErrorMessage で解決できる形に包んで投げる。 */
async function throwHttpError(res: Response): Promise<never> {
  let detail: unknown = null
  try { detail = (await res.json())?.detail } catch { /* noop */ }
  throw { response: { status: res.status, data: { detail } } }
}

/**
 * [TSK-04] エラー分類: 例外の種別を判別して適切な i18n キーにマッピングする。
 *   - AbortError (タイムアウト含む) → licenses.api.timeout
 *   - HTTP エラー (err.response.status を持つ) → バックエンド detail の
 *     licenses:api.* キーを extractErrorMessage で解決
 *   - 上記以外 (TypeError: Failed to fetch 等) → licenses.api.network_error
 * licenses.api.timeout / licenses.api.network_error はフロント側ローカル解決専用キー
 * (バックエンドのエラーコード体系 licenses:api.* とは競合しない)。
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
  }
  const [summaryLoading, setSummaryLoading] = useState(false)
  const [summaryError, setSummaryError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)
  const [expandedKey, setExpandedKey] = useState<string | null>(null)
  const [details, setDetails] = useState<Record<string, DetailState>>({})
  // 詳細の二重フェッチ防止 (パッケージごとに 1 回のみ要求する)。
  const requestedRef = useRef<Set<string>>(new Set())
  const [isDesktop, setIsDesktop] = useState(false)
  // [TSK-02] 段階的描画の表示件数 (タブごとではなく共通で持ち、
  // タブ切替 / 検索クエリ変更時に初期値へリセットする)。
  const [visibleCount, setVisibleCount] = useState(INITIAL_VISIBLE_COUNT)
  // [TSK-03] サマリー取得時に保持する etag (更新検知ポーリングの比較元)。
  const [summaryEtag, setSummaryEtag] = useState<string | null>(null)
  // [TSK-01] 依存配列に state / t を含めないための最新値ミラー。
  // summary の有無判定は state でなくこの ref を使い、effect の自己キャンセルを防ぐ。
  const summaryRef = useRef<LicenseSummary | null>(null)
  const tRef = useRef(t)
  useEffect(() => {
    summaryRef.current = summary
    tRef.current = t
  })

  // [今回追加] 無限スクロール用 IntersectionObserver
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

  // [TSK-01] ローディング開始の先行 effect。
  // open / reloadKey が立ち上がったタイミングでだけローディング状態を初期化する。
  // summary の判定は state ではなく ref のミラーを使い、この effect の依存配列に
  // summary / summaryLoading / t を含めない (フェッチ effect との分離)。
  useEffect(() => {
    if (open && !summaryRef.current) setSummaryLoading(true)
  }, [open, reloadKey])

  // [TSK-01] open 時にサマリーを 1 回だけ取得 (取得済みなら再利用する簡易キャッシュ)。
  // バックエンド未到達 (ログイン前・オフライン) でも例外を投げず、
  // エラー分類済みのインライン表示 + 再試行ボタンにフォールバックする (TSK-04)。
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
        // [TSK-01 エッジケース] 200 でも期待する配列構造でない場合は破損扱いとする。
        if (!data || !Array.isArray(data.node) || !Array.isArray(data.python)) {
          throw { response: { status: 200, data: { detail: 'licenses:api.corrupt' } } }
        }
        if (signal.aborted) return
        setSummary(data)
        // [TSK-03] 更新検知ポーリングの比較元となる etag を保持する。
        setSummaryEtag(typeof data.etag === 'string' ? data.etag : null)
      })
      .catch((err) => {
        if (signal.aborted) return
        // AbortController 由来の中断はエラー表示にしない (TSK-01)。
        if ((err as any)?.name === 'AbortError' && signal.aborted) return
        setSummaryError(classifyLicenseError(err, tRef.current))
      })
      .finally(() => {
        if (signal.aborted) return
        setSummaryLoading(false)
      })
    return () => { controller.abort() }
  }, [open, reloadKey])

  // [TSK-03] ライセンス JSON 更新の即時反映。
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

  // [TSK-04] モーダルを閉じる (open: true → false) タイミングで一時状態をリセットする。
  // 詳細取得失敗の持ち越し (requestedRef 残存による再試行不能) を防ぐ。
  // summary / summaryEtag は TSK-03 の即時反映機構が担保するため保持する
  // (開くたびの全件再取得は避ける)。
  useEffect(() => {
    if (open) return
    requestedRef.current.clear()
    setDetails({})
    setExpandedKey(null)
    setQuery('')
  }, [open])

  const retrySummary = () => {
    // [TSK-01] 完全リセット: 詳細キャッシュも含めて破棄してから再取得する。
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
    </div>
  )

  const renderRow = (ecosystem: Ecosystem, item: Record<string, any>) => {
    const id = String(item.id ?? '')
    const license = ecosystem === 'node' ? item.licenses : item.License
    // [TSK-02] 安定キー維持: 「さらに表示」の追加描画で展開中行が unmount されないよう
    // 現行どおり `${ecosystem}:${id}` を key に使う。
    const cacheKey = `${ecosystem}:${id}`
    const expanded = expandedKey === cacheKey
    const detail = details[cacheKey]
    return (
      <div
        key={cacheKey}
        // [TSK-02] 画面外行のレイアウト・ペイントをスキップさせる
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
    // [TSK-02] 段階的描画: 初回 INITIAL_VISIBLE_COUNT 件のみ描画し、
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
              // [TSK-02] 検索クエリ変更時は表示件数を初期値へリセットする。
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
              <div ref={loadMoreRef} className="py-4 text-center">
                <span className="inline-flex items-center gap-1.5 text-xs font-bold text-gray-400">
                  <RefreshCw size={14} className="animate-spin" />
                  {t('common.loading')}
                </span>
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
                      // [TSK-02] タブ切替時は表示件数を初期値へリセットする。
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
