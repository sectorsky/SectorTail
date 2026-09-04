'use client'
/**
 * 「アクセス可能なサーバー」編集コンポーネント (ロール単位)。
 *
 * ・「すべてのサーバー」(allow_all) / 「指定したサーバーのみ」(個別選択) /
 *   「アクセスなし」(個別選択で未選択) の 3 状態を表現する。
 * ・バックエンド API との対応:
 *     - ロール編集:   GET/PUT /api/roles/{role_id}/server-scope
 *     - ロール新規作成: roleId 未指定 (targetId="") の場合は API を呼ばず、
 *       初期状態 allow_all=true (すべてのサーバー) で表示し、getPayload() 経由で
 *       親フォーム (POST /api/roles/ の server_scope) に値を委譲する。
 * ・表示文言はすべて i18n キー (server_scope.* / common.*) 経由で、
 *   ja_JP / en_US の両言語に対応する (ハードコーディングなし)。
 *
 * ▼ 今回の改修:
 *   - [仕様変更] ユーザー単位スコープ (kind='user') を廃止し、ロール単位のみに集約。
 *     「アクセス可能なサーバー」の管理はロール単位のみで行う。
 *   - [新規] 作成モード対応: targetId="" のとき API 通信を行わずローカル state のみ
 *     保持し、getPayload() で親に値を渡す (ロール新規作成画面でスコープ設定可能に)。
 *   - ラベル名は i18n キー server_scope.role_title (「アクセス可能なサーバー」) で
 *     表示する (旧名称「サーバースコープ」から改称)。
 *
 * OS 互換性: ブラウザ上の React コンポーネントのみの変更であり、
 * Windows / Ubuntu / Termux での挙動差は発生しない。
 */
import { forwardRef, useEffect, useImperativeHandle, useState } from 'react'
import toast from 'react-hot-toast'
import { serverApi, serverScopeApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'
import type { MinecraftServer, ServerScope } from '@/types'

interface Props {
  /** [今回改修] ロール単位のみ (ユーザー単位スコープは廃止)。 */
  kind: 'role'
  /** ロール ID。新規作成時は空文字を渡す (API 通信せずローカル state のみ)。 */
  targetId: string
  onChanged?: () => void
  /** true のとき全コントロールを操作不可 (参照専用) にする。 */
  disabled?: boolean
  /** false のとき内部の保存ボタンを描画しない (親フォームの保存に集約)。 */
  showSaveButton?: boolean
}

/** 親フォームから保存 / 値取得を委譲するためのハンドル。 */
export interface ServerScopeEditorHandle {
  /** 現在の編集内容を保存する。成功=true / 失敗=false (失敗時はトースト表示済み)。
      作成モード (targetId 空) では常に true (API 保存は親のロール作成に同梱)。 */
  save: () => Promise<boolean>
  /** 現在の編集内容を API ペイロード形式で返す (ロール新規作成時の同梱用)。 */
  getPayload: () => { allow_all: boolean; server_ids: string[] }
}

const ServerScopeEditor = forwardRef<ServerScopeEditorHandle, Props>(
  function ServerScopeEditor({ kind, targetId, onChanged, disabled = false, showSaveButton = true }, ref) {
    const { t } = useI18n()
    // 新規作成モード判定: targetId が空なら API を呼ばずローカル state のみ。
    const isCreateMode = !targetId
    const [loading, setLoading] = useState(!isCreateMode)
    const [saving, setSaving] = useState(false)
    // [今回改修] 作成モードの既定は「すべてのサーバー」(従来の既定動作と同一)。
    const [allowAll, setAllowAll] = useState(isCreateMode ? true : false)
    const [selected, setSelected] = useState<Set<string>>(new Set())
    const [servers, setServers] = useState<MinecraftServer[]>([])

    useEffect(() => {
      let alive = true
      if (isCreateMode) {
        // 作成モード: スコープ取得 API は呼ばず、サーバー一覧のみ取得する。
        serverApi.list()
          .then(res => { if (alive) setServers(res.data as MinecraftServer[]) })
          .catch(() => {})
          .finally(() => { if (alive) setLoading(false) })
        return () => { alive = false }
      }
      setLoading(true)
      Promise.all([serverScopeApi.getRoleScope(targetId), serverApi.list()])
        .then(([scopeRes, serversRes]) => {
          if (!alive) return
          const scope = scopeRes.data as ServerScope
          setAllowAll(!!scope.allow_all)
          setSelected(new Set(scope.server_ids || []))
          setServers(serversRes.data as MinecraftServer[])
        })
        .catch(err => toast.error(extractErrorMessage(err, t('server_scope.load_error'), t)))
        .finally(() => { if (alive) setLoading(false) })
      return () => { alive = false }
    }, [kind, targetId, isCreateMode, t])

    const toggle = (id: string) => {
      if (disabled) return
      setSelected(prev => {
        const n = new Set(prev)
        if (n.has(id)) n.delete(id)
        else n.add(id)
        return n
      })
    }

    const getPayload = () => ({
      allow_all: allowAll,
      server_ids: allowAll ? [] : Array.from(selected),
    })

    const save = async (): Promise<boolean> => {
      // 参照専用 (admin) / 作成モード (親のロール作成に同梱) のときは保存不要 (成功扱い)。
      if (disabled || isCreateMode) return true
      setSaving(true)
      try {
        await serverScopeApi.setRoleScope(targetId, getPayload())
        toast.success(t('server_scope.update_success'))
        onChanged?.()
        return true
      } catch (err: any) {
        toast.error(extractErrorMessage(err, t('server_scope.update_error'), t))
        return false
      } finally {
        setSaving(false)
      }
    }

    // 親フォームの保存ボタンから save() / getPayload() を呼べるように公開する。
    useImperativeHandle(ref, () => ({ save, getPayload }))

    if (loading) {
      return <p className="text-sm text-gray-400">{t('common.loading')}</p>
    }

    const inputCls =
      'w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border ' +
      'dark:bg-dream-surface dark:text-white font-semibold focus:outline-none disabled:opacity-60'

    return (
      <div className="space-y-3">
        <select
          value={allowAll ? 'all' : 'selected'}
          onChange={e => setAllowAll(e.target.value === 'all')}
          disabled={disabled}
          className={inputCls}
        >
          <option value="all">{t('server_scope.allow_all')}</option>
          <option value="selected">{t('server_scope.selected_only')}</option>
        </select>

        {!allowAll && (
          <div className={`max-h-48 overflow-y-auto border border-pastel-blue/20 dark:border-dream-border rounded-2xl p-2 space-y-1 ${disabled ? 'opacity-60' : ''}`}>
            {servers.length === 0 ? (
              <p className="text-xs text-gray-400 px-1 py-1">{t('server_scope.no_servers')}</p>
            ) : servers.map(s => (
              <label
                key={s.id}
                className={`flex items-center gap-2 px-1 py-0.5 rounded ${disabled ? 'cursor-not-allowed' : 'hover:bg-pastel-blue/10 dark:hover:bg-dream-surface/70 cursor-pointer'}`}
              >
                <input
                  type="checkbox"
                  checked={selected.has(s.id)}
                  onChange={() => toggle(s.id)}
                  disabled={disabled}
                />
                <span className="text-xs font-bold text-gray-700 dark:text-gray-200 truncate">
                  {s.display_name || s.name}
                </span>
              </label>
            ))}
          </div>
        )}
        {/* 参照専用 (disabled) 時は「未選択=アクセスなし」警告を出さない
            (admin には意味を持たない案内のため)。
            代わりに親側が admin 固定ヒント (i18n) を表示する。 */}
        {!disabled && !allowAll && selected.size === 0 && (
          <p className="text-[11px] text-orange-500 font-bold">{t('server_scope.empty_hint')}</p>
        )}
        {!disabled && <p className="text-[11px] text-gray-400">{t('server_scope.hint_or')}</p>}

        {/* 内部保存ボタンは showSaveButton=true かつ操作可能かつ編集モードの場合のみ描画。
            親フォームに保存を集約する場合は showSaveButton=false を指定する。 */}
        {showSaveButton && !disabled && !isCreateMode && (
          <button
            type="button"
            onClick={() => { void save() }}
            disabled={saving}
            className="w-full btn-puffy py-2.5 text-gray-700 font-black disabled:opacity-70"
          >
            {saving ? t('common.saving') : t('common.save')}
          </button>
        )}
      </div>
    )
  }
)

export default ServerScopeEditor
