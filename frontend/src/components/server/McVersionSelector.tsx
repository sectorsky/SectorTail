'use client'
/**
 * [TSK-01] MC バージョン選択の共通コンポーネント (新規)。
 *
 * これまで CreateModal 内にインライン実装されていた
 * 「Mojang version_manifest_v2 由来のバージョン一覧 + スナップショットトグル +
 *   <select> 化」ロジックを切り出し、CreateModal / ImportModal の双方で共有する。
 *
 * 仕様:
 *   - マウント時に serverApi.getMcVersions() で全バージョン (release/snapshot) を取得。
 *   - 取得失敗時は既知の安定版フォールバックリストで縮退する。
 *   - value が空になった場合は先頭 (最新リリース) を自動選択する
 *     (バックエンドは mc_version 空を 400 で拒否するため、常に非空を保つ)。
 *   - 検出値 (孤児サーバーの server.properties 由来) など一覧に無い現在値は
 *     option として残し、ユーザーが確認してから変更できるようにする。
 *   - スナップショットトグルは bedrock / forge / neoforge / paper では非表示
 *     (従来の CreateModal の条件を踏襲)。
 */
import { useEffect, useState } from 'react'
import { serverApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'

const INPUT_CLS = 'w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue text-sm'

// version_manifest_v2 取得失敗時のフォールバック (既知の安定版)。
const FALLBACK_RELEASES = ['1.21.11', '1.21.4', '1.21.1', '1.20.4', '1.20.1', '1.19.4', '1.18.2']

// スナップショットトグルを表示しないサーバー種別 (従来挙動を踏襲)。
const NO_SNAPSHOT_TYPES = ['bedrock', 'forge', 'neoforge', 'paper']

interface Props {
  /** 現在選択中の MC バージョン */
  value: string
  /** サーバー種別 (vanilla / fabric 等でトグル表示を切替) */
  serverType: string
  /** バージョン変更時コールバック */
  onChange: (version: string) => void
  /** スナップショット表示状態 (親で保持) */
  showSnapshot: boolean
  setShowSnapshot: (v: boolean) => void
  /** バージョン一覧の取得状態を親へ通知する (submit 無効化判定用)。省略可。 */
  onLoadingChange?: (loading: boolean) => void
  disabled?: boolean
}

export default function McVersionSelector({
  value,
  serverType,
  onChange,
  showSnapshot,
  setShowSnapshot,
  onLoadingChange,
  disabled,
}: Props) {
  const { t } = useI18n()
  const [allVersions, setAllVersions] = useState<{ id: string; type: string }[]>([])
  const [loading, setLoading] = useState(true)

  // MC バージョン一覧 (Mojang version_manifest_v2 から全バージョン取得)。
  useEffect(() => {
    let cancelled = false
    setLoading(true)
    onLoadingChange?.(true)
    serverApi.getMcVersions()
      .then(res => {
        if (cancelled) return
        const versions = (res.data?.versions || []) as { id: string; type: string }[]
        if (versions.length > 0) {
          setAllVersions(versions)
        } else {
          setAllVersions(FALLBACK_RELEASES.map(id => ({ id, type: 'release' })))
        }
        // 初期値が空なら最新リリースを選択
        if (!value) {
          const latest = res.data?.latest_release
            || (versions.find(v => v.type === 'release') || {}).id
            || FALLBACK_RELEASES[0]
          if (latest) onChange(latest)
        }
      })
      .catch(() => {
        if (cancelled) return
        setAllVersions(FALLBACK_RELEASES.map(id => ({ id, type: 'release' })))
        if (!value) onChange(FALLBACK_RELEASES[0])
      })
      .finally(() => {
        if (cancelled) return
        setLoading(false)
        onLoadingChange?.(false)
      })
    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const versions = showSnapshot
    ? allVersions.map(v => v.id)
    : allVersions.filter(v => v.type === 'release').map(v => v.id)

  // スナップショットトグル等で現在値が一覧から外れた場合は先頭へ合わせる。
  // 値が空になった場合も先頭 (最新リリース) を自動選択し、常に非空を保つ。
  useEffect(() => {
    if (versions.length === 0) return
    if (!value) {
      onChange(versions[0])
    } else if (!versions.includes(value)) {
      onChange(versions[0])
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [showSnapshot, allVersions, value])

  const showToggle = !NO_SNAPSHOT_TYPES.includes(serverType)

  return (
    <div>
      <label className="text-xs font-bold text-gray-500 mb-1 block">
        <span className="flex items-center justify-between gap-2">
          <span>
            {t('servers.mc_version')} {loading && <span className="text-gray-300 ml-1">{t('servers.version_loading')}</span>}
          </span>
          {showToggle && (
            <label className="flex items-center gap-1 cursor-pointer">
              <input
                type="checkbox"
                checked={showSnapshot}
                onChange={e => setShowSnapshot(e.target.checked)}
                className="w-3 h-3 rounded accent-pastel-pink"
              />
              <span className="text-[10px] text-gray-400 font-normal">{t('servers.show_snapshot')}</span>
            </label>
          )}
        </span>
      </label>
      {versions.length > 0 ? (
        <select
          value={value}
          onChange={e => onChange(e.target.value)}
          disabled={disabled}
          className={INPUT_CLS}
        >
          {/* 検出値 (孤児サーバー由来) など一覧に無い現在値も失わないよう残す */}
          {value && !versions.includes(value) && <option value={value}>{value}</option>}
          {versions.map(v => <option key={v} value={v}>{v}</option>)}
        </select>
      ) : (
        <div className="px-3 py-2.5 rounded-xl bg-pastel-blue/10 text-gray-400 text-sm">
          {t('servers.import_mc_version_hint')}
        </div>
      )}
    </div>
  )
}
