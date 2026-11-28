'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server scope editor configuring accessible Minecraft servers per role.
 * JA: ロールごとにアクセス可能な Minecraft サーバーの範囲を設定するサーバースコープエディター。
 */

import { forwardRef, useEffect, useImperativeHandle, useState } from 'react'
import toast from 'react-hot-toast'
import { serverApi, serverScopeApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'
import type { MinecraftServer, ServerScope } from '@/types'

interface Props {
  /**
   * EN: Target entity scope kind (role-based).
   * JA: スコープ対象の種別（ロール単位）。
   */
  kind: 'role'
  /**
   * EN: Role ID to configure, or empty string during creation mode.
   * JA: 設定対象のロール ID（新規作成時は空文字列）。
   */
  targetId: string
  onChanged?: () => void
  /**
   * EN: Whether controls are disabled in read-only mode.
   * JA: 参照専用モードとして全コントロールを無効化するかどうか。
   */
  disabled?: boolean
  /**
   * EN: Whether to render internal save button or rely on parent form.
   * JA: 内部の保存ボタンを描画するか、親フォームの保存に委譲するか。
   */
  showSaveButton?: boolean
  /**
   * EN: Optional pre-populated scope payload used in creation mode (for role cloning).
   * JA: 作成モード時に複製元などから初期適用する任意のサーバースコープ設定。
   */
  initialScope?: { allow_all: boolean; server_ids: string[] }
}

/**
 * EN: Imperative handle exposing save and payload extraction to parent forms.
 * JA: 親フォームから保存実行および設定ペイロード取得を行うための命令的ハンドル。
 */
export interface ServerScopeEditorHandle {
  /**
   * EN: Saves current scope configuration via API.
   * JA: 編集されたスコープ設定を API 経由で保存する。
   */
  save: () => Promise<boolean>
  /**
   * EN: Returns current scope payload formatted for creation requests.
   * JA: ロール作成リクエスト用のスコープ設定ペイロードを返す。
   */
  getPayload: () => { allow_all: boolean; server_ids: string[] }
}

const ServerScopeEditor = forwardRef<ServerScopeEditorHandle, Props>(
  function ServerScopeEditor(
    { kind, targetId, onChanged, disabled = false, showSaveButton = true, initialScope },
    ref,
  ) {
    const { t } = useI18n()
    // 新規作成モード判定: targetId が空なら API を呼ばずローカル state のみ。
    const isCreateMode = !targetId
    const [loading, setLoading] = useState(!isCreateMode)
    const [saving, setSaving] = useState(false)
    // EN: Default to granting all servers when creating a new role unless initialScope is supplied.
    // JA: 初期スコープ指定がある場合を除き、新規作成モードでは「すべてのサーバー」を既定値とする。
    const [allowAll, setAllowAll] = useState(
      isCreateMode ? (initialScope ? initialScope.allow_all : true) : false,
    )
    const [selected, setSelected] = useState<Set<string>>(
      () => new Set(isCreateMode && initialScope && !initialScope.allow_all ? initialScope.server_ids : []),
    )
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
