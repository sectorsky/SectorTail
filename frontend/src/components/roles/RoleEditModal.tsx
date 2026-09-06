'use client'
/**
 * ロール作成 / 編集モーダル。
 *
 * ・mode="create": 新規作成モード。
 * ・mode="edit":   既存ロールの編集モード (role が必須)。
 *
 * システムロール (is_system_role) の場合は名称変更を無効化する
 * (バックエンドの roles/update でも同じ制約を強制する)。
 *
 * ▼ 今回の改修:
 *   [セクション分割] 権限チェックボックスを「サーバー関連権限」と
 *     「その他の権限 (サーバー非依存)」の 2 セクションに分割して表示する。
 *     サーバー関連権限はロールごとの「アクセス可能なサーバー」の範囲内でのみ
 *     有効であり、それ以外は従来通りロール間 OR で評価される
 *     (frontend/src/lib/permissions.ts の isServerScopedPermission で分類)。
 *   [作成時スコープ] 新規作成モードでも「アクセス可能なサーバー」
 *     (旧称: サーバースコープ) を設定できるようにした。
 *     作成モードの ServerScopeEditor は API を呼ばず、getPayload() 経由で
 *     POST /api/roles/ の server_scope に同梱される (省略時は全サーバー許可)。
 *   [改修③] システム admin ロールは常に全権限・全サーバーアクセスを保持するため、
 *     権限チェックボックスと「アクセス可能なサーバー」を操作不可 (参照専用) にする。
 *     保存時も permission_keys / スコープ保存 API は送信しない。
 *   [改修④] 保存ボタンをモーダル下部の 1 つに集約。
 *     ServerScopeEditor 内部の保存ボタンは非表示化し、スコープの保存は
 *     ref 経由でモーダルの submit から呼び出す (作成時は POST 同梱)。
 *   [改修⑤] 権限リストの表示から Primary key (permission key 文字列) を外し、
 *     各言語の説明文 (perm_desc.* / DB description) のみを表示する。
 *     key は title 属性 (ホバー) でのみ確認できる。
 *
 * ▼ 今回の改修 (改修③):
 *   ロール追加 / 編集モーダル下部の保存ボタンに加えてキャンセルボタンを追加した。
 *   キャンセルは変更を保存せずモーダルを閉じるだけ (API は呼ばない)。
 *   文言はすべて i18n キー (ja_JP / en_US) 経由でハードコーディングなし。
 */
import { useEffect, useMemo, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import { X, Lock, Server, SlidersHorizontal } from 'lucide-react'
import toast from 'react-hot-toast'
import { roleApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'
import { isServerScopedPermission } from '@/lib/permissions'
import type { Permission, Role } from '@/types'
import ServerScopeEditor, { ServerScopeEditorHandle } from '@/components/server-scope/ServerScopeEditor'

interface Props {
  mode: 'create' | 'edit'
  role?: Role
  onClose: () => void
  onSaved: () => void
}

export default function RoleEditModal({ mode, role, onClose, onSaved }: Props) {
  const { t } = useI18n()
  const [name, setName] = useState(role?.name || '')
  const [description, setDescription] = useState(role?.description || '')
  const [selected, setSelected] = useState<Set<string>>(new Set(role?.permissions || []))
  const [allPerms, setAllPerms] = useState<Permission[]>([])
  const [submitting, setSubmitting] = useState(false)
  const [loadingPerms, setLoadingPerms] = useState(false)
  // [改修④] ServerScopeEditor の保存 / 値取得をモーダルの保存ボタンから呼ぶための ref。
  const scopeRef = useRef<ServerScopeEditorHandle>(null)

  const isSystem = mode === 'edit' && !!role?.is_system_role
  // [改修③] システム admin ロール判定。admin は常に全権限・全サーバーアクセスを
  // 保持するため、権限と「アクセス可能なサーバー」は操作不可とする。
  const isSystemAdmin = mode === 'edit' && !!role?.is_system_role && role?.name === 'admin'

  useEffect(() => {
    let alive = true
    setLoadingPerms(true)
    roleApi.permissions()
      .then(res => { if (alive) setAllPerms(res.data as Permission[]) })
      .catch(() => {})
      .finally(() => { if (alive) setLoadingPerms(false) })
    return () => { alive = false }
  }, [])

  // [セクション分割] resource ごとにグルーピングしつつ、
  // 「サーバー関連権限」と「その他の権限 (サーバー非依存)」に分割する。
  const grouped = useMemo(() => {
    const serverGroups: Record<string, Permission[]> = {}
    const otherGroups: Record<string, Permission[]> = {}
    for (const p of allPerms) {
      const resource = p.key.split('.')[0] || 'other'
      const target = isServerScopedPermission(p.key) ? serverGroups : otherGroups
      if (!target[resource]) target[resource] = []
      target[resource].push(p)
    }
    const sortEntries = (g: Record<string, Permission[]>) =>
      Object.entries(g).sort((a, b) => a[0].localeCompare(b[0]))
    return { server: sortEntries(serverGroups), other: sortEntries(otherGroups) }
  }, [allPerms])

  const toggle = (key: string) => {
    setSelected(prev => {
      const n = new Set(prev)
      if (n.has(key)) n.delete(key)
      else n.add(key)
      return n
    })
  }

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitting(true)
    try {
      const permission_keys = Array.from(selected)
      if (mode === 'create') {
        // [作成時スコープ] 「アクセス可能なサーバー」はロール作成と同時に
        // server_scope として同梱する (省略時はバックエンド既定: 全サーバー許可)。
        const scopePayload = scopeRef.current?.getPayload()
        await roleApi.create({
          name, description, permission_keys,
          ...(scopePayload ? { server_scope: scopePayload } : {}),
        })
        toast.success(t('roles.create_success'))
      } else if (role) {
        const payload: any = { description }
        if (!isSystem) payload.name = name
        // [改修③] システム admin ロールは常に全権限を保持するため、
        // permission_keys は送信しない (UI も操作不可)。
        if (!isSystemAdmin) payload.permission_keys = permission_keys
        await roleApi.update(role.id, payload)
        // [改修④] 「アクセス可能なサーバー」の保存もこのモーダルの保存ボタンに集約。
        // [改修③] admin ロールは全サーバーアクセス固定のためスコープ保存は行わない。
        if (!isSystemAdmin) {
          const scopeSaved = await scopeRef.current?.save()
          // 失敗時は ServerScopeEditor 側でエラートースト表示済みのため中断する。
          if (scopeSaved === false) return
        }
        toast.success(t('roles.update_success'))
      }
      onSaved()
    } catch (err: any) {
      const fallback = mode === 'create' ? t('roles.create_error') : t('roles.update_error')
      toast.error(extractErrorMessage(err, fallback, t))
    } finally {
      setSubmitting(false)
    }
  }

  const inputCls =
    'w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border ' +
    'dark:bg-dream-surface dark:text-white font-semibold focus:outline-none disabled:opacity-50'

  /** [セクション分割] 1 セクション分の権限チェックボックス群を描画する。 */
  const renderSection = (groups: [string, Permission[]][], titleKey: string, hintKey: string, icon: 'server' | 'general') => (
    <div className="border border-pastel-blue/20 dark:border-dream-border rounded-2xl p-3 space-y-3">
      <p className="text-xs font-black text-gray-600 dark:text-gray-300 flex items-center gap-1.5">
        {icon === 'server' ? <Server size={13} /> : <SlidersHorizontal size={13} />}
        {t(titleKey)}
      </p>
      <p className="text-[11px] text-gray-400 leading-tight">{t(hintKey)}</p>
      {groups.length === 0 ? (
        <p className="text-xs text-gray-300">{t('roles.no_permissions')}</p>
      ) : groups.map(([resource, perms]) => (
        <div key={resource}>
          {/* [今回改修] グループ見出し (resource 名) も i18n 化。
              未登録の resource は従来通り生の名前にフォールバックする。 */}
          <p className="text-[11px] font-black text-gray-400 uppercase tracking-wider mb-1">
            {t(`roles.resource_group.${resource}`) !== `roles.resource_group.${resource}`
              ? t(`roles.resource_group.${resource}`)
              : resource}
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-1">
            {perms.map(p => {
              // [改修⑤] Primary key (p.key) は UI に表示せず、
              // 各言語の説明文のみを表示する。
              // 説明文は perm_desc.* i18n キーを優先し、
              // 未登録キーは DB の description (後方互換)、
              // それも無ければ key 自体にフォールバックする。
              // key は title 属性 (ホバー) でのみ確認できる。
              const desc = t(`perm_desc.${p.key}`)
              const shown = desc !== `perm_desc.${p.key}` ? desc : p.description
              return (
                <label
                  key={p.key}
                  title={p.key}
                  className={`flex items-start gap-2 py-1 px-2 rounded-lg ${isSystemAdmin ? 'opacity-60 cursor-not-allowed' : 'hover:bg-pastel-blue/10 dark:hover:bg-dream-surface/70 cursor-pointer'}`}
                >
                  <input
                    type="checkbox"
                    // [改修③] admin ロールは全権限保持のため全チェック固定。
                    checked={isSystemAdmin ? true : selected.has(p.key)}
                    onChange={() => toggle(p.key)}
                    disabled={isSystemAdmin}
                    className="mt-0.5"
                  />
                  <div className="flex-1 min-w-0">
                    <p className="text-xs font-bold text-gray-700 dark:text-gray-200 break-words">{shown || p.key}</p>
                  </div>
                </label>
              )
            })}
          </div>
        </div>
      ))}
    </div>
  )

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}>
      <motion.div initial={{ scale: 0.9 }} animate={{ scale: 1 }} exit={{ scale: 0.9 }}
        className="card-puffy w-full max-w-2xl p-8 relative max-h-[90vh] overflow-y-auto">
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100" aria-label={t('common.cancel')}>
          <X size={18} />
        </button>
        <h2 className="text-xl font-black text-gray-800 dark:text-white mb-1">
          {mode === 'create' ? t('roles.create_modal_title') : t('roles.edit_modal_title')}
        </h2>
        {isSystem && !isSystemAdmin && (
          <p className="text-[11px] text-yellow-600 mb-3 font-bold flex items-center gap-1">
            <Lock size={12} /> {t('roles.system_role_hint')}
          </p>
        )}
        {/* [改修③] admin ロールは全権限・全サーバー固定である旨のヒント (i18n) */}
        {isSystemAdmin && (
          <p className="text-[11px] text-yellow-600 mb-3 font-bold flex items-center gap-1">
            <Lock size={12} /> {t('roles.admin_role_locked_hint')}
          </p>
        )}

        <form onSubmit={submit} className="space-y-4">
          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">{t('roles.name')}</label>
            <input
              type="text" required minLength={1} maxLength={64}
              value={name} onChange={e => setName(e.target.value)}
              disabled={isSystem}
              className={inputCls}
            />
          </div>
          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">{t('roles.description')}</label>
            <input
              type="text" maxLength={256}
              value={description} onChange={e => setDescription(e.target.value)}
              className={inputCls}
            />
          </div>

          <div>
            <label className="block text-xs font-bold text-gray-500 mb-2">{t('roles.permissions')}</label>
            {loadingPerms ? (
              <p className="text-sm text-gray-400">{t('common.loading')}</p>
            ) : grouped.server.length === 0 && grouped.other.length === 0 ? (
              <p className="text-sm text-gray-400">{t('roles.no_permission_master')}</p>
            ) : (
              <div className="space-y-3 max-h-[360px] overflow-y-auto pr-1">
                {/* [セクション分割] サーバー関連権限 (「アクセス可能なサーバー」の
                    範囲内でのみ有効) と、それ以外の権限 (サーバー非依存) を
                    枠を分けて表示する。 */}
                {renderSection(grouped.server, 'roles.permissions_server_section', 'roles.permissions_server_section_hint', 'server')}
                {renderSection(grouped.other, 'roles.permissions_general_section', 'roles.permissions_general_section_hint', 'general')}
              </div>
            )}
            {/* [改修③] admin ロール時は操作不可のヒントに切り替える */}
            <p className="text-[11px] text-gray-400 mt-1">
              {isSystemAdmin ? t('roles.admin_role_locked_hint') : t('roles.permissions_hint')}
            </p>
          </div>

          {/* 「アクセス可能なサーバー」(旧称: サーバースコープ)。
              [作成時スコープ] 新規作成モードでも設定可能 (作成 API に同梱)。
              [改修③] admin ロールは全サーバーアクセス固定のため操作不可。
              [改修④] 内部保存ボタンは非表示 (showSaveButton=false) にし、
              保存はモーダル下部の保存ボタンから ref 経由で実行する。 */}
          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">{t('server_scope.role_title')}</label>
            <ServerScopeEditor
              ref={scopeRef}
              kind="role"
              targetId={mode === 'edit' && role ? role.id : ''}
              disabled={isSystemAdmin}
              showSaveButton={false}
            />
            {!isSystemAdmin && (
              <p className="text-[11px] text-gray-400 mt-1">{t('server_scope.role_hint')}</p>
            )}
          </div>

          {/* [改修④] 保存ボタンはこの 1 つに集約 (ロール情報 + 権限 + アクセス可能なサーバー)
              [改修③] 保存ボタンに加えてキャンセルボタンを追加
              (キャンセルは変更を保存せずモーダルを閉じる)。 */}
          <div className="flex gap-2">
            <button type="button" onClick={onClose} disabled={submitting}
              className="flex-1 py-3 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border text-gray-600 dark:text-gray-300 font-black hover:bg-pastel-blue/10 dark:hover:bg-dream-surface disabled:opacity-60">
              {t('common.cancel')}
            </button>
            <button type="submit" disabled={submitting}
              className="flex-1 btn-puffy py-3 text-gray-700 font-black disabled:opacity-70">
              {submitting ? t('common.saving') : t('roles.save_btn')}
            </button>
          </div>
        </form>
      </motion.div>
    </motion.div>
  )
}
