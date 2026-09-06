'use client'
/**
 * 保存先ディレクトリ選択のためのファイルマネージャー風モーダル。
 *
 * 修正履歴:
 *   過去:
 *     (A) 不具合 ② / Google Drive のパスが folderId のままになる:
 *        - サーバー返しの `current_display_path` / `parent_display_path` を使い、
 *          パンくず・選択中・確定パスを人間可読にする。
 *     (B) 不具合 ① / フォルダ選択の ASCII codec エラー:
 *        - 編集画面 credentials が masked のまま adhoc browse へ送られると
 *          `Authorization: Bearer ••••••••` になり httpx が ASCII codec エラーを出す。
 *        - 保存済み destination は `browseSaved` を使い、DB の真値で browse する。
 *
 *   今回 (不具合 ② — `destination not found` が全種別で発生):
 *     原因:
 *        旧 `browseSaved` は DB スナップショットだけで destination を解決していたため、
 *        新規ターゲット追加直後 / credentials 編集中 / OAuth 直後など
 *        「DB に未保存の状態」では target_id が見つからず 404 になっていた。
 *
 *     修正:
 *        - `browseSaved` のリクエストボディに `override_target` を必ず添付。
 *          フロント現在 state の storage_type / credentials / remote_path / root_path_or_id
 *          を渡すことで、バックエンドは DB の保存済みシークレットだけ補完して browse する。
 *        - これにより全種別 (Google Drive / S3 / OneDrive / Dropbox / FTP / FTPS / SFTP /
 *          SMB / CIFS) で「接続確認は成功するのに picker だけ失敗する」現象が解消する。
 *        - エラー文言:
 *          - `i18n:backup.destination.browserDestinationNotFound` 等 i18n キーで返ってくる
 *            `i18n:` 接頭辞も解釈し、UI で日本語/英語に切り替える。
 *          - 404 `destination not found` を受け取ったら、最終フォールバックとして
 *            adhoc `browse` (DB を介さない) でリトライする (二段構え)。
 *
 *   今回修正 (不具合 ② — モバイルで「選択中」パスがつぶれる):
 *     原因:
 *        フッターの「選択中」表示部とパンくずが `truncate`
 *        (= white-space:nowrap; overflow:hidden; text-overflow:ellipsis) 固定だったため、
 *        スマホ幅だと右のボタン群が flex-wrap で下に折り返されても
 *        パス部分が min-width:0 + truncate で “…” 表示になり、
 *        どこを選んでいるのか見えなくなっていた。
 *
 *     修正:
 *        - 「選択中」パス表示部を、`overflow-x-auto whitespace-nowrap` の
 *          横スクロール可能領域に切り替え、`title` 属性でホバーした際にも
 *          フルパスを確認できるようにした。タップ領域を広く取り、
 *          スクロールヒントを i18n キーで提示する。
 *        - 上部のパンくず (breadcrumb) も同じく横スクロール可能にし、
 *          モバイルでもパスが読めるようにする。
 *        - Internal ID (folder ID など) も同様にスクロール可能とし、
 *          コピーしやすさを保つ。
 *        - Google Drive / S3 / OneDrive / Dropbox / FTP 等 すべての保存先種別で
 *          同じ modal コンポーネントを使うため、一括で修正される。
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import {
  ArrowUp,
  Check,
  ChevronRight,
  File as FileIcon,
  Folder,
  FolderOpen,
  Loader2,
  RefreshCcw,
  Search,
  ShieldAlert,
  X,
} from 'lucide-react'
import toast from 'react-hot-toast'

import { backupDestApi } from '@/lib/api'
import { BackupStorageType, BackupStorageTarget, BrowseResult, RemoteEntry } from '@/types'
import { canBrowseDestination, isOAuthType, SECRET_MASK } from '@/lib/authState'
import { useI18n } from '@/contexts/I18nContext'
import { useStorageTypeLabel } from '@/components/backup/destination/DestinationForms'

interface Props {
  open: boolean
  onClose: () => void
  /** path = folder ID (実体)、displayPath = 人間可読パス */
  onConfirm: (path: string, displayPath?: string) => void
  storageType: BackupStorageType
  credentials: Record<string, any>
  initialPath?: string
  title?: string

  /** 保存済みプロファイル所属ターゲットの場合、これらが揃っていれば
   *  `browseSaved` で DB credentials + override credentials を使う。 */
  serverId?: string
  profileId?: string
  targetId?: string
  /** target metadata (has_access_token 等の判定に使う) */
  target?: BackupStorageTarget
}

const INPUT =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-pink/60 dark:border-dream-border dark:bg-dream-bg dark:text-white'

/**
 * バックエンドから来た detail 文字列を、UI が翻訳できる i18n キーに正規化する。
 * 修正 (不具合 ②): `i18n:` プレフィックスでそのまま帰ってくるパターンと、
 *   生のメッセージの双方をハンドリングする。
 */
function humanizeBackendErrorKey(raw: string, storageType: BackupStorageType): string {
  const s = (raw || '').toString().trim()
  if (!s) return 'backup.destination.browserFetchFail'
  // バックエンドが既に i18n キーを返してきていればそれを使う
  if (s.startsWith('i18n:')) {
    return s.slice('i18n:'.length).split('?')[0]
  }
  if (s === "'access_token'" || s.includes('access_token')) {
    return 'backup.destination.browserAccessTokenMissing'
  }
  if (s.includes('token expired') || s.includes('401')) {
    return 'backup.destination.browserTokenExpired'
  }
  if (isOAuthType(storageType) && s.includes('401')) {
    return 'backup.destination.browserOauthFail'
  }
  if (s.toLowerCase().includes('destination not found')) {
    return 'backup.destination.browserDestinationNotFound'
  }
  // ASCII codec エラーが UI に漏れた場合の救済表示
  if (s.toLowerCase().includes('ascii') && s.toLowerCase().includes('codec')) {
    return 'backup.destination.browserAccessTokenMissing'
  }
  return ''
}

/**
 * adhoc browse 用に credentials から `••••••••` マスクを取り除く。
 */
function stripMaskedSecrets(creds: Record<string, any>): Record<string, any> {
  const out: Record<string, any> = {}
  for (const [k, v] of Object.entries(creds || {})) {
    if (v === SECRET_MASK) continue
    out[k] = v
  }
  return out
}

export default function DestinationBrowserModal({
  open,
  onClose,
  onConfirm,
  storageType,
  credentials,
  initialPath = '',
  title,
  serverId,
  profileId,
  targetId,
  target,
}: Props) {
  const { t } = useI18n()
  const storageTypeLabel = useStorageTypeLabel()
  const [path, setPath] = useState<string>(initialPath || '')
  const [data, setData] = useState<BrowseResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string>('')
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState<string>(initialPath || '')
  const [selectedDisplayPath, setSelectedDisplayPath] = useState<string>('')
  const historyRef = useRef<string[]>([])

  /** 保存済みプロファイル所属ターゲットなら useSaved=true。 */
  const useSaved = !!(serverId && profileId && targetId)

  const preflightError = useMemo<string>(() => {
    if (!open) return ''
    if (!canBrowseDestination(storageType, credentials, target)) {
      if (isOAuthType(storageType)) {
        return t('backup.destination.browserOauthMissingToken')
      }
      if (storageType === 's3') {
        return t('backup.destination.browserS3Missing')
      }
      return t('backup.destination.browserGenericMissing')
    }
    return ''
  }, [open, storageType, credentials, target, t])

  /**
   * 修正 (不具合 ②):
   *   browseSaved に渡す `override_target`。
   *   フロント現在 state の値をそのままバックエンドへ。
   *   バックエンド側で DB のシークレットだけ補完される。
   */
  const buildOverrideTarget = useCallback(
    () => ({
      storage_type: storageType,
      credentials: credentials || {},
      remote_path: initialPath || target?.remote_path || target?.root_path_or_id || '',
      root_path_or_id: initialPath || target?.root_path_or_id || target?.remote_path || '',
      name: target?.name,
    }),
    [storageType, credentials, initialPath, target],
  )

  const load = useCallback(
    async (targetPath: string, searchText = '') => {
      if (preflightError) return
      setLoading(true)
      setError('')
      try {
        let res: any
        if (useSaved && serverId && profileId && targetId) {
          // 修正 (不具合 ②): 保存済み destination でも `override_target` を必ず送ることで、
          //   DB スナップショットに無いターゲットでも browse できる。
          try {
            res = await backupDestApi.browseSaved(serverId, profileId, targetId, {
              path: targetPath || null,
              search: searchText || null,
              override_target: buildOverrideTarget(),
            })
          } catch (savedErr: any) {
            // 修正 (不具合 ②): 万一 404 destination not found が返った場合は
            //   adhoc browse にフォールバック (古い backend や ID 完全不一致への保険)。
            const detail =
              savedErr?.response?.data?.detail ||
              savedErr?.message ||
              ''
            const lowered = String(detail).toLowerCase()
            const is404 = savedErr?.response?.status === 404
            const isDestNotFound =
              lowered.includes('destination not found') ||
              lowered.includes('browserdestinationnotfound') ||
              detail === 'i18n:backup.destination.browserDestinationNotFound'
            if (!(is404 || isDestNotFound)) throw savedErr
            const safeCreds = stripMaskedSecrets(credentials)
            res = await backupDestApi.browse({
              type: storageType,
              credentials: safeCreds,
              remote_path: initialPath || '',
              path: targetPath || null,
              search: searchText || null,
            })
          }
        } else {
          // adhoc 経路: マスク済み credentials は除去してから送る。
          const safeCreds = stripMaskedSecrets(credentials)
          res = await backupDestApi.browse({
            type: storageType,
            credentials: safeCreds,
            remote_path: initialPath || '',
            path: targetPath || null,
            search: searchText || null,
          })
        }
        setData(res.data as BrowseResult)
      } catch (exc: any) {
        const raw = exc?.response?.data?.detail || exc?.message || t('backup.destination.browserFetchFail')
        const key = humanizeBackendErrorKey(String(raw), storageType)
        setError(key ? t(key) : String(raw))
        setData({ current: targetPath, parent: null, entries: [] })
      } finally {
        setLoading(false)
      }
    },
    [
      credentials,
      initialPath,
      storageType,
      preflightError,
      useSaved,
      serverId,
      profileId,
      targetId,
      buildOverrideTarget,
      t,
    ],
  )

  useEffect(() => {
    if (!open) return
    setPath(initialPath || '')
    setSelected(initialPath || '')
    setSelectedDisplayPath('')
    historyRef.current = []
    if (!preflightError) load(initialPath || '')
    else {
      setData({ current: '', parent: null, entries: [] })
      setLoading(false)
      setError('')
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, storageType, preflightError])

  const handleEnter = (entry: RemoteEntry) => {
    if (!entry.is_dir) return
    historyRef.current.push(path)
    setPath(entry.path)
    setSelected(entry.path)
    setSelectedDisplayPath(entry.display_path || entry.name || '')
    setSearch('')
    load(entry.path)
  }

  const handleUp = () => {
    const parent = data?.parent
    if (parent !== null && parent !== undefined) {
      historyRef.current.push(path)
      setPath(parent)
      setSelected(parent)
      setSelectedDisplayPath(data?.parent_display_path || '')
      load(parent)
    } else if (historyRef.current.length > 0) {
      const prev = historyRef.current.pop()!
      setPath(prev)
      setSelected(prev)
      setSelectedDisplayPath('')
      load(prev)
    }
  }

  const handleRefresh = () => load(path, search)
  const handleSearchSubmit = () => {
    load(path, search)
  }

  const handleConfirm = () => {
    const finalPath = selected || path
    if (!finalPath) {
      toast.error(t('backup.destination.browserSelectFirst'))
      return
    }
    const displayPath = selectedDisplayPath || data?.current_display_path || ''
    onConfirm(finalPath, displayPath)
    onClose()
  }

  const breadcrumbs = useMemo(
    () => buildBreadcrumbs(data?.current_display_path || '', data?.current || path),
    [data?.current_display_path, data?.current, path],
  )

  if (!open) return null

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-[60] flex items-center justify-center bg-black/50 p-4 backdrop-blur-sm"
      onClick={(ev) => ev.target === ev.currentTarget && onClose()}
    >
      <motion.div
        initial={{ scale: 0.94, y: 16 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.94, y: 16 }}
        className="card-puffy relative flex max-h-[88vh] w-full max-w-4xl flex-col p-0"
      >
        <div className="flex items-center justify-between gap-3 border-b border-pastel-blue/30 px-6 py-4 dark:border-dream-border">
          <div className="flex items-center gap-3">
            <FolderOpen size={18} className="text-pink-400" />
            <div>
              <h3 className="text-base font-black text-gray-800 dark:text-white">
                {title || t('backup.destination.browserTitle')}
              </h3>
              <p className="text-xs text-gray-400">
                {t('backup.destination.browserSubtitle', { type: storageTypeLabel(storageType) })}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-2xl p-2 text-gray-400 transition hover:bg-white/60 dark:hover:bg-dream-surface"
          >
            <X size={18} />
          </button>
        </div>

        {preflightError ? (
          <div className="flex flex-1 flex-col items-center justify-center px-6 py-16 text-center">
            <ShieldAlert size={36} className="mb-3 text-amber-500" />
            <h4 className="mb-2 text-base font-black text-gray-800 dark:text-white">
              {t('backup.destination.browserUnavailable')}
            </h4>
            <p className="max-w-md text-sm text-gray-600 dark:text-gray-300">{preflightError}</p>
            <button
              type="button"
              onClick={onClose}
              className="mt-6 inline-flex items-center gap-1 rounded-2xl bg-gradient-to-r from-pastel-blue to-pastel-pink px-5 py-2.5 text-sm font-black text-gray-700 shadow-btn"
            >
              {t('backup.destination.browserClose')}
            </button>
          </div>
        ) : (
          <>
            <div className="flex flex-wrap items-center gap-2 border-b border-pastel-blue/20 px-6 py-3 dark:border-dream-border">
              <button
                type="button"
                onClick={handleUp}
                className="inline-flex items-center gap-1 rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-xs font-black text-gray-600 transition hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-bg dark:text-gray-100"
                title={t('backup.destination.browserUp')}
              >
                <ArrowUp size={14} />
                {t('backup.destination.browserUp')}
              </button>
              <button
                type="button"
                onClick={handleRefresh}
                className="inline-flex items-center gap-1 rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-xs font-black text-gray-600 transition hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-bg dark:text-gray-100"
                title={t('backup.destination.browserRefresh')}
              >
                <RefreshCcw size={14} />
                {t('backup.destination.browserRefresh')}
              </button>

              <div className="flex flex-1 items-center gap-2 min-w-[12rem]" role="search">
                <div className="relative flex-1">
                  <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
                  <input
                    value={search}
                    onChange={(ev) => setSearch(ev.target.value)}
                    onKeyDown={(ev) => {
                      if (ev.key === 'Enter') {
                        ev.preventDefault()
                        ev.stopPropagation()
                        handleSearchSubmit()
                      }
                    }}
                    placeholder={t('backup.destination.browserSearchPlaceholder')}
                    className={`${INPUT} pl-9`}
                  />
                </div>
                <button
                  type="button"
                  onClick={handleSearchSubmit}
                  className="rounded-2xl bg-gradient-to-r from-pastel-blue to-pastel-pink px-4 py-2 text-xs font-black text-gray-700 shadow-btn"
                >
                  {t('backup.destination.browserSearch')}
                </button>
              </div>
            </div>

            {/*
              Breadcrumb — 修正 (不具合 ②):
                モバイルでもパスが読めるよう、横スクロール可能領域にする。
                flex-wrap をやめて flex-nowrap + overflow-x-auto + whitespace-nowrap
                にし、 「/」 区切りをそのまま保ちつつパス全長をたどれるようにする。
            */}
            <div
              className="flex flex-nowrap items-center gap-1 overflow-x-auto whitespace-nowrap border-b border-pastel-blue/20 px-4 py-2 text-xs text-gray-500 dark:border-dream-border dark:text-gray-300 sm:px-6"
              title={data?.current_display_path || data?.current || ''}
            >
              <span className="shrink-0 font-black text-gray-600 dark:text-gray-200">
                {t('backup.destination.browserPathLabel')}
              </span>
              {breadcrumbs.length === 0 ? (
                <span className="shrink-0">
                  {data?.current_display_path || data?.current || '/'}
                </span>
              ) : (
                breadcrumbs.map((crumb, i) => (
                  <span key={`${crumb.label}-${i}`} className="flex shrink-0 items-center gap-1">
                    {i > 0 && <ChevronRight size={12} className="text-gray-300" />}
                    <span className="rounded-lg px-1 text-gray-600 dark:text-gray-200">
                      {crumb.label || '/'}
                    </span>
                  </span>
                ))
              )}
            </div>

            <div className="flex-1 overflow-y-auto px-4 py-2">
              {loading ? (
                <div className="flex items-center justify-center gap-2 py-16 text-sm text-gray-400">
                  <Loader2 size={18} className="animate-spin" />
                  {t('backup.destination.browserLoading')}
                </div>
              ) : error ? (
                <div className="mx-4 my-6 rounded-2xl bg-red-50 px-4 py-3 text-sm font-bold text-red-600 dark:bg-red-500/10">
                  {error}
                </div>
              ) : !data || data.entries.length === 0 ? (
                <div className="py-16 text-center text-sm text-gray-400">
                  <Folder size={40} className="mx-auto mb-3 opacity-30" />
                  {t('backup.destination.browserEmpty')}
                </div>
              ) : (
                <ul className="grid grid-cols-1 gap-1 sm:grid-cols-2 lg:grid-cols-3">
                  {data.entries.map((entry) => (
                    <li key={entry.path}>
                      <button
                        type="button"
                        onDoubleClick={() => handleEnter(entry)}
                        onClick={() => {
                          if (entry.is_dir) {
                            setSelected(entry.path)
                            setSelectedDisplayPath(entry.display_path || entry.name || '')
                          }
                        }}
                        className={`flex w-full items-center gap-3 rounded-2xl border-2 px-3 py-2.5 text-left text-sm transition ${
                          selected === entry.path
                            ? 'border-pastel-pink bg-pastel-pink/20'
                            : 'border-transparent hover:border-pastel-blue/40 hover:bg-pastel-blue/10 dark:hover:bg-dream-surface/60'
                        } ${entry.is_dir ? 'cursor-pointer' : 'cursor-not-allowed opacity-60'}`}
                      >
                        {entry.is_dir ? (
                          <Folder size={16} className="shrink-0 text-yellow-400" />
                        ) : (
                          <FileIcon size={16} className="shrink-0 text-blue-400" />
                        )}
                        <span className="truncate font-bold text-gray-700 dark:text-gray-100">
                          {entry.name}
                        </span>
                        {entry.is_dir && (
                          <ChevronRight
                            size={14}
                            className="ml-auto text-gray-300"
                            onClick={(ev) => {
                              ev.stopPropagation()
                              handleEnter(entry)
                            }}
                          />
                        )}
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {/*
              修正 (不具合 ②): モバイルでパスとボタンが重ならないよう、
              コンテナを sm 以下では縦積み、sm 以上では横並びに切り替える。
              「選択中」パス部は overflow-x-auto + whitespace-nowrap で横スクロール
              可能とし、 title (ホバーツールチップ) でも全長を見られるようにする。
            */}
            <div className="flex flex-col items-stretch gap-3 border-t border-pastel-blue/30 px-4 py-4 dark:border-dream-border sm:flex-row sm:items-center sm:justify-between sm:gap-4 sm:px-6">
              <div className="min-w-0 flex-1">
                <p className="text-[10px] font-black uppercase tracking-wide text-gray-400">
                  {t('backup.destination.browserSelected')}
                </p>
                {(() => {
                  const fullPath =
                    selectedDisplayPath
                    || data?.current_display_path
                    || (selected ? selected : '')
                  const placeholder = t('backup.destination.browserUnselected')
                  return (
                    <p
                      className="max-w-full overflow-x-auto whitespace-nowrap pb-1 text-sm font-bold text-gray-700 dark:text-gray-100"
                      title={fullPath || placeholder}
                      aria-label={fullPath || placeholder}
                      tabIndex={0}
                    >
                      {fullPath || placeholder}
                    </p>
                  )
                })()}
                {selected && (selectedDisplayPath || data?.current_display_path) && (
                  <p
                    className="max-w-full overflow-x-auto whitespace-nowrap pb-0.5 text-[10px] font-mono text-gray-400"
                    title={selected}
                    aria-label={t('backup.destination.rootIdHint', { id: selected })}
                    tabIndex={0}
                  >
                    {t('backup.destination.rootIdHint', { id: selected })}
                  </p>
                )}
                {/* モバイルユーザー向けの補助ヒント (sm 以上では隠す) */}
                <p className="mt-0.5 text-[10px] text-gray-400 sm:hidden">
                  {t('backup.destination.browserSelectedScrollHint')}
                </p>
              </div>
              <div className="flex shrink-0 gap-2 self-stretch sm:self-auto">
                <button
                  type="button"
                  onClick={onClose}
                  className="flex-1 rounded-2xl border-2 border-gray-200 px-4 py-2.5 text-sm font-bold text-gray-500 transition hover:bg-gray-50 dark:border-dream-border dark:hover:bg-dream-surface sm:flex-initial sm:px-5"
                >
                  {t('backup.destination.browserCancel')}
                </button>
                <button
                  type="button"
                  onClick={handleConfirm}
                  disabled={!selected}
                  className="inline-flex flex-1 items-center justify-center gap-1 rounded-2xl bg-gradient-to-r from-pastel-blue to-pastel-pink px-4 py-2.5 text-sm font-black text-gray-700 shadow-btn transition hover:-translate-y-0.5 disabled:cursor-not-allowed disabled:opacity-50 sm:flex-initial sm:px-5"
                >
                  <Check size={14} />
                  {t('backup.destination.browserConfirm')}
                </button>
              </div>
            </div>
          </>
        )}
      </motion.div>
    </motion.div>
  )
}

/**
 * パンくずビルダー。
 *  - displayPath が指定されていれば " / " 区切りで分解 (Google Drive 用)。
 *  - 無ければ `/` または `\\` ベースで分解 (FTP / SMB / Local など)。
 */
function buildBreadcrumbs(displayPath: string, fallbackPath: string): { label: string; path: string }[] {
  if (displayPath) {
    const parts = displayPath.split(/\s*\/\s*/).filter(Boolean)
    let cursor = ''
    return parts.map((label) => {
      cursor = cursor ? `${cursor} / ${label}` : label
      return { label, path: cursor }
    })
  }
  const path = fallbackPath || ''
  if (!path) return []
  const isUnc = path.startsWith('\\\\')
  if (isUnc) {
    const parts = path.replace(/^\\+/, '').split('\\').filter(Boolean)
    const crumbs: { label: string; path: string }[] = []
    let cursor = '\\\\'
    parts.forEach((p, i) => {
      cursor = cursor + (i === 0 ? '' : '\\') + p
      crumbs.push({ label: p, path: cursor })
    })
    return crumbs
  }
  const sep = path.includes('\\') && !path.startsWith('/') ? '\\' : '/'
  const parts = path.split(sep).filter(Boolean)
  const crumbs: { label: string; path: string }[] = []
  if (path.startsWith('/')) crumbs.push({ label: '/', path: '/' })
  let cursor = path.startsWith('/') ? '' : ''
  parts.forEach((p) => {
    cursor = cursor + sep + p
    crumbs.push({ label: p, path: cursor.replace(/^\/+/, '/') })
  })
  return crumbs
}
