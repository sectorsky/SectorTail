'use client'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Lock, Plus, Trash2, Info } from 'lucide-react'
import toast from 'react-hot-toast'
import { roleApi, serverApi, userApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { useAuth } from '@/contexts/AuthContext'
import { extractErrorMessage } from '@/lib/utils'
import { isServerScopedPermission } from '@/lib/permissions'
import Tooltip from '@/components/Tooltip'
import type {
  EffectivePermission, Permission, User, UserPermissionGrant,
} from '@/types'

interface Props {
  /**
   * 編集モード: 既存ユーザー (個別権限の取得 / 付与 / 削除 API と連携)。
   * 省略時は作成モード (ユーザー追加モーダルからの利用)。
   */
  user?: User
  /** admin アカウントは常に全権限を保持するため、参照専用 (編集不可) にする。 */
  isAdminUser: boolean
  /**
   * 作成モード専用: 作成フォームで選択中のロールが持つ権限キーの和集合。
   * 個別権限はユーザー作成後にしか付与できないため、作成モードでは
   * 「ロール由来で付与される権限のプレビュー」のみを表示する。
   */
  createSelectedKeys?: ReadonlySet<string>
  /**
   * [改修⑥] 未保存の変更 (追加 / 削除の保留) があるかどうかを親へ通知する。
   * 親 (UserEditModal) はキャンセル時の破棄確認などに利用する。
   */
  onDirtyChange?: (dirty: boolean) => void
  /**
   * [改修⑥] 「付与」押下時点では画面表示のみを更新し、実際の保存は
   * 親モーダルの保存ボタン押下時にまとめて行うため、親へ保存関数を登録する。
   * 登録される関数は Promise<boolean> を返し、false の場合は保存失敗
   * (親はモーダルを閉じずに留まる)。null で登録解除。
   */
  onRegisterSave?: (fn: (() => Promise<boolean>) | null) => void
}

interface ServerOption {
  id: string
  name: string
  display_name?: string
}

/**
 * [改修⑥] 保存前に「付与」ボタンで積み上げる保留中の個別権限。
 * tempId は画面表示上の識別子で、保存時に API へ送信されて初めて
 * 正式な grant id が払い出される。
 */
interface PendingGrant {
  tempId: string
  permission_key: string
  effect: 'allow' | 'deny'
  server_id: string | null
  expires_at: string | null
  reason: string
}

/**
 * ユーザー編集 / 追加モーダル内の「個別権限」タブ。
 *
 * ロールでは表現できない例外対応として、ユーザーへ権限 (permission key) を
 * 直接 allow / deny できるようにする。
 *
 * 機能 (編集モード):
 *   - 個別権限の付与 (権限 / 許可・拒否 / 対象サーバー / 有効期限 / 理由)
 *   - 付与中の個別権限一覧と削除
 *   - 実効権限一覧 (ロール由来 + 個別由来の合成結果と由来ラベル)
 * 機能 (作成モード):
 *   - 個別権限の付与はユーザー作成後に行う旨の案内
 *   - 選択中ロールから付与される権限のプレビュー
 *
 * 優先順位ルール (バックエンド permission_service.py と同一):
 *   disabled 全拒否 > admin 全許可 > 個別 deny > 個別 allow > ロール由来 > 未設定 (拒否)
 *
 * ▼ 今回の改修 (改修⑥):
 *   - 「付与」ボタン (旧称: 個別権限を付与) を押した段階では API を呼ばず、
 *     画面上の一覧 (付与中一覧 / 実効権限プレビュー) のみを更新する。
 *     実際の保存 (POST / DELETE) は親モーダル下部の「保存」ボタン押下時に
 *     onRegisterSave で登録した関数経由でまとめて実行される。
 *   - 削除も同様に「削除予定」として保留し、保存ボタンで初めて反映される。
 *   - 保留中の追加行には「未保存」バッジ (common.unsaved) を表示し、
 *     保存タイミングの案内 (users.grants_pending_hint) を表示する。
 *   文言はすべて i18n キー (ja_JP / en_US) 経由でハードコーディングなし。
 */
export default function UserPermissionPanel({
  user, isAdminUser, createSelectedKeys, onDirtyChange, onRegisterSave,
}: Props) {
  const { t } = useI18n()
  const { hasPermission } = useAuth()
  // [改修③] 作成モード判定: user 未指定 = ユーザー追加モーダルからの利用。
  const isCreateMode = !user
  const canManage = !isCreateMode && hasPermission('user.update') && !isAdminUser

  const [grants, setGrants] = useState<UserPermissionGrant[]>([])
  const [effective, setEffective] = useState<EffectivePermission[]>([])
  const [permMaster, setPermMaster] = useState<Permission[]>([])
  const [servers, setServers] = useState<ServerOption[]>([])
  const [loaded, setLoaded] = useState(false)

  // 付与フォームの state (編集モードのみ使用)
  const [permKey, setPermKey] = useState('')
  const [effect, setEffect] = useState<'allow' | 'deny'>('allow')
  const [scopeAll, setScopeAll] = useState(true)
  const [scopeServerId, setScopeServerId] = useState('')
  const [expiresAt, setExpiresAt] = useState('')
  const [reason, setReason] = useState('')
  const [submitting, setSubmitting] = useState(false)

  // [改修⑥] 保存待ちの変更。付与は pendingAdds、削除は pendingDeletes に積み、
  // 親モーダルの保存ボタン押下時にまとめて API へ送信する。
  const [pendingAdds, setPendingAdds] = useState<PendingGrant[]>([])
  const [pendingDeletes, setPendingDeletes] = useState<Set<string>>(new Set())
  const tempIdSeq = useRef(0)

  const serverNameMap = useMemo(() => {
    const m: Record<string, string> = {}
    for (const s of servers) m[s.id] = s.display_name || s.name || s.id
    return m
  }, [servers])

  const load = async () => {
    try {
      if (isCreateMode) {
        // [改修③] 作成モード: 個別権限 / 実効権限 API はユーザー ID が必要な
        // ため呼ばず、権限マスタとサーバー一覧のみ取得する (プレビュー用)。
        const [p, s] = await Promise.all([roleApi.permissions(), serverApi.list()])
        setPermMaster(p.data as Permission[])
        setServers(s.data as ServerOption[])
      } else {
        const [g, e, p, s] = await Promise.all([
          userApi.listPermissionGrants(user!.id),
          userApi.effectivePermissions(user!.id),
          roleApi.permissions(),
          serverApi.list(),
        ])
        setGrants(g.data as UserPermissionGrant[])
        setEffective((e.data as { permissions: EffectivePermission[] }).permissions || [])
        setPermMaster(p.data as Permission[])
        setServers(s.data as ServerOption[])
      }
    } catch {
      toast.error(t('users.grants_load_error'))
    } finally {
      setLoaded(true)
    }
  }

  useEffect(() => { load() /* eslint-disable-line react-hooks/exhaustive-deps */ }, [user?.id])

  // サーバー依存キーのみスコープ (対象サーバー) を選択可能にする。
  const isScopedKey = isServerScopedPermission(permKey)

  /**
   * [改修②④] 権限の表示名は各言語の説明文を使う。
   * perm_desc.* i18n キーを優先し、未登録なら DB の description、
   * それも無ければキー自体にフォールバックする (キーの直接表示は最終手段)。
   */
  const permLabel = (p: Permission) => {
    const localized = t(`perm_desc.${p.key}`)
    return localized !== `perm_desc.${p.key}` ? localized : (p.description || p.key)
  }
  /** キー文字列から説明文を引く (権限マスタ未取得キーにも対応)。 */
  const permLabelByKey = (key: string) => {
    const master = permMaster.find(p => p.key === key)
    if (master) return permLabel(master)
    const localized = t(`perm_desc.${key}`)
    return localized !== `perm_desc.${key}` ? localized : key
  }

  // ── [改修⑥] 付与 / 削除は保留 (ステージング) のみ行う ─────────────

  /** 「付与」ボタン: API は呼ばず、保留リストへの追加と画面更新のみ行う。 */
  const stageAdd = () => {
    if (!permKey || !user || !canManage) return
    tempIdSeq.current += 1
    setPendingAdds(prev => [...prev, {
      tempId: `pending-${tempIdSeq.current}`,
      permission_key: permKey,
      effect,
      server_id: isScopedKey && !scopeAll && scopeServerId ? scopeServerId : null,
      expires_at: expiresAt ? new Date(expiresAt).toISOString() : null,
      reason,
    }])
    setPermKey(''); setEffect('allow'); setScopeAll(true)
    setScopeServerId(''); setExpiresAt(''); setReason('')
  }

  /** 既存 grant の削除を「削除予定」として保留する (保存ボタンで確定)。 */
  const stageRemove = (grantId: string) => {
    if (!user || !confirm(t('users.grant_delete_confirm'))) return
    setPendingDeletes(prev => new Set(prev).add(grantId))
  }

  /** 保留中の追加を取り消す (API 不要)。 */
  const unstageAdd = (tempId: string) => {
    setPendingAdds(prev => prev.filter(p => p.tempId !== tempId))
  }

  const dirty = pendingAdds.length > 0 || pendingDeletes.size > 0

  // [改修⑥] 未保存状態を親モーダルへ通知する (キャンセル時の破棄確認用)。
  useEffect(() => { onDirtyChange?.(dirty) }, [dirty, onDirtyChange])

  /**
   * [改修⑥] 親モーダルの保存ボタンから呼ばれる保存関数。
   * 保留中の削除 → 追加の順に API を実行し、全件成功時のみ true を返す。
   */
  const persistChanges = useCallback(async (): Promise<boolean> => {
    if (!user) return true
    if (pendingAdds.length === 0 && pendingDeletes.size === 0) return true
    setSubmitting(true)
    try {
      for (const grantId of Array.from(pendingDeletes)) {
        await userApi.deletePermissionGrant(user.id, grantId)
      }
      for (const p of pendingAdds) {
        await userApi.upsertPermissionGrant(user.id, {
          permission_key: p.permission_key,
          effect: p.effect,
          server_id: p.server_id,
          expires_at: p.expires_at,
          reason: p.reason,
        })
      }
      setPendingAdds([])
      setPendingDeletes(new Set())
      toast.success(t('users.grant_save_success'))
      await load()
      return true
    } catch (err: any) {
      toast.error(extractErrorMessage(err, t('users.grant_save_error'), t))
      return false
    } finally {
      setSubmitting(false)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, pendingAdds, pendingDeletes, t])

  // [改修⑥] 保存関数を親へ登録 / アンマウント時に解除する。
  useEffect(() => {
    onRegisterSave?.(persistChanges)
    return () => onRegisterSave?.(null)
  }, [onRegisterSave, persistChanges])

  /** 表示用の付与中一覧: 既存 (削除予定を除く) + 保留中の追加。 */
  const visibleGrants = useMemo(
    () => grants.filter(g => !pendingDeletes.has(g.id)),
    [grants, pendingDeletes],
  )

  /**
   * [改修⑥] 実効権限プレビュー: サーバー取得値に保留中の変更を合成する。
   * 変更のあるキーのみ再計算し、それ以外はサーバー取得値をそのまま表示する
   * (あくまでプレビューであり、最終的な強制はバックエンドが行う)。
   */
  const mergedEffective = useMemo(() => {
    if (!dirty) return effective
    const remaining = grants.filter(g => !pendingDeletes.has(g.id))
    return effective.map(ep => {
      const adds = pendingAdds.filter(p => p.permission_key === ep.key)
      const originalCount = grants.filter(g => g.permission_key === ep.key).length
      const rel = remaining.filter(g => g.permission_key === ep.key)
      if (adds.length === 0 && rel.length === originalCount) return ep
      const combined = [
        ...rel.map(g => ({ effect: g.effect, server_id: g.server_id ?? null })),
        ...adds.map(a => ({ effect: a.effect, server_id: a.server_id })),
      ]
      const globalDeny = combined.some(g => g.effect === 'deny' && !g.server_id)
      const globalAllow = combined.some(g => g.effect === 'allow' && !g.server_id)
      const allowSids = Array.from(new Set(
        combined.filter(g => g.effect === 'allow' && g.server_id).map(g => g.server_id as string),
      )).sort()
      const denySids = Array.from(new Set(
        combined.filter(g => g.effect === 'deny' && g.server_id).map(g => g.server_id as string),
      )).sort()
      let allowed = ep.allowed
      let source = ep.source
      if (!isAdminUser) {
        if (globalDeny) { allowed = false; source = 'grant_deny' }
        else if (globalAllow) { allowed = true; source = 'grant_allow' }
        else if (ep.role_allowed) { allowed = true; source = 'role' }
        else if (allowSids.length > 0) { allowed = true; source = 'grant_allow' }
        else { allowed = false; source = 'none' }
      }
      return {
        ...ep,
        allowed,
        source,
        grant: combined.length > 0 ? {
          global_effect: globalDeny ? 'deny' as const : (globalAllow ? 'allow' as const : null),
          allow_server_ids: allowSids,
          deny_server_ids: denySids,
        } : null,
      }
    })
  }, [effective, grants, pendingAdds, pendingDeletes, dirty, isAdminUser])

  const fmtDate = (iso?: string | null) => {
    if (!iso) return t('users.grant_no_expiry')
    const d = new Date(iso)
    if (Number.isNaN(d.getTime())) return iso
    return d.toLocaleString()
  }

  const inputCls =
    'w-full px-3 py-2 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border ' +
    'dark:bg-dream-surface dark:text-white text-sm font-semibold focus:outline-none disabled:opacity-50'

  const scopeLabel = (g: UserPermissionGrant) =>
    g.server_id
      ? (g.server_name || serverNameMap[g.server_id] || g.server_id)
      : t('users.grant_scope_all')

  const sourceBadge = (src: EffectivePermission['source']) => {
    const map: Record<string, { key: string; cls: string }> = {
      admin:       { key: 'users.effective_source_admin',       cls: 'bg-purple-100 text-purple-700' },
      disabled:    { key: 'users.effective_source_disabled',    cls: 'bg-gray-200 text-gray-600' },
      role:        { key: 'users.effective_source_role',        cls: 'bg-blue-100 text-blue-700' },
      grant_allow: { key: 'users.effective_source_grant_allow', cls: 'bg-green-100 text-green-700' },
      grant_deny:  { key: 'users.effective_source_grant_deny',  cls: 'bg-red-100 text-red-700' },
      // [今回追加] グループ由来の由来ラベル
      group_role:  { key: 'users.effective_source_group_role',        cls: 'bg-cyan-100 text-cyan-700' },
      group_grant_allow: { key: 'users.effective_source_group_grant_allow', cls: 'bg-teal-100 text-teal-700' },
      group_grant_deny:  { key: 'users.effective_source_group_grant_deny',  cls: 'bg-orange-100 text-orange-700' },
      none:        { key: 'users.effective_source_none',        cls: 'bg-gray-100 text-gray-500' },
    }
    const m = map[src] || map.none
    return (
      <span className={`text-[10px] font-black px-1.5 py-0.5 rounded whitespace-nowrap ${m.cls}`}>
        {t(m.key)}
      </span>
    )
  }

  /** [改修⑥] 保留中 (未保存) の変更につけるバッジ。 */
  const pendingBadge = (
    <span className="text-[10px] font-black px-1.5 py-0.5 rounded whitespace-nowrap bg-amber-100 text-amber-700">
      {t('common.unsaved')}
    </span>
  )

  /**
   * [改修①] 入力項目のフィールドラベル。
   * わかりにくい項目には「?」アイコンのツールチップ (title 属性) で補足を表示する。
   */
  // [改修③] フィールドラベルのツールチップを、従来の「?」(title属性のみで
  //   クリックしても何も表示されない) から、スケジューラと同デザインの
  //   共有 Tooltip (i マーク、hover / focus / タップ対応) に統一する。
  const FieldLabel = ({ label, tip }: { label: string; tip?: string }) => (
    <label className="mb-1 flex flex-wrap items-center gap-1 text-xs font-bold text-gray-500">
      <span className="break-words">{label}</span>
      <Tooltip text={tip || ''} />
    </label>
  )

  if (!loaded) return <p className="text-xs text-gray-400">{t('common.loading')}</p>

  // ── [改修③] 作成モード: 個別権限の付与は作成後のみ可能なため、
  //    案内 + 選択中ロールの権限プレビューを表示する。 ──────────────
  if (isCreateMode) {
    const keys = Array.from(createSelectedKeys || [])
    return (
      <div className="space-y-4">
        <p className="text-[11px] text-gray-500 dark:text-gray-400 inline-flex items-start gap-1.5">
          <Info size={12} className="mt-0.5 flex-shrink-0" />
          {t('users.grants_create_mode_hint')}
        </p>
        <div>
          <label className="block text-xs font-bold text-gray-500 mb-1">
            {t('users.effective_section_label')}
          </label>
          {keys.length === 0 ? (
            <p className="text-xs text-gray-400">{t('users.grants_create_mode_empty')}</p>
          ) : (
            <div className="border border-pastel-blue/20 dark:border-dream-border rounded-xl p-2 max-h-[260px] overflow-y-auto space-y-1">
              {keys.map(k => (
                <div key={k} className="flex items-center gap-2 px-2 py-1 rounded-lg text-xs">
                  <span className="w-2 h-2 rounded-full flex-shrink-0 bg-green-400" />
                  {/* [改修②④] キーは表示せず説明文のみ (キーは title で確認可) */}
                  <span className="font-bold text-gray-700 dark:text-gray-200 flex-1 break-words" title={k}>
                    {permLabelByKey(k)}
                  </span>
                  {sourceBadge('role')}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      {isAdminUser && (
        <p className="text-[11px] text-yellow-600 dark:text-yellow-400 font-bold inline-flex items-center gap-1">
          <Lock size={11} /> {t('users.admin_grants_locked_hint')}
        </p>
      )}

      {/* ── 個別権限の付与フォーム ─────────────────────────── */}
      {/* [改修⑥] 付与は API を呼ばず保留リストに積むだけに変更したため、
          親モーダルの保存フォームと入れ子にならないよう form ではなく
          div + type="button" で構成する。 */}
      <div className="space-y-2 border border-pastel-blue/20 dark:border-dream-border rounded-xl p-3">
        <label className="block text-xs font-bold text-gray-500">{t('users.grant_add_section')}</label>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
          {/* [改修①] 権限 + ツールチップ / [改修②④] 選択肢は説明文のみ */}
          <div>
            <FieldLabel label={t('users.grant_field_permission')} tip={t('users.grant_field_permission_tip')} />
            <select value={permKey} onChange={e => { setPermKey(e.target.value); setScopeAll(true); setScopeServerId('') }}
              disabled={!canManage} className={inputCls}>
              <option value="">{t('users.grant_permission_placeholder')}</option>
              {permMaster.map(p => (
                <option key={p.id} value={p.key} title={p.key}>{permLabel(p)}</option>
              ))}
            </select>
          </div>
          {/* [改修①] 許可 / 拒否 + ツールチップ */}
          <div>
            <FieldLabel label={t('users.grant_field_effect')} tip={t('users.grant_field_effect_tip')} />
            <select value={effect} onChange={e => setEffect(e.target.value as 'allow' | 'deny')}
              disabled={!canManage} className={inputCls}>
              <option value="allow">{t('users.grant_effect_allow')}</option>
              <option value="deny">{t('users.grant_effect_deny')}</option>
            </select>
          </div>
        </div>
        {/* スコープ: サーバー依存キーのみスコープ (対象サーバー) を選択可能にする。 */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
          {/* [改修①] 対象サーバー + ツールチップ */}
          <div>
            <FieldLabel label={t('users.grant_field_scope')} tip={t('users.grant_field_scope_tip')} />
            <select value={scopeAll ? '*' : scopeServerId}
              onChange={e => {
                if (e.target.value === '*') { setScopeAll(true); setScopeServerId('') }
                else { setScopeAll(false); setScopeServerId(e.target.value) }
              }}
              disabled={!canManage || !isScopedKey} className={inputCls}>
              <option value="*">{t('users.grant_scope_all')}</option>
              {servers.map(s => (
                <option key={s.id} value={s.id}>{s.display_name || s.name}</option>
              ))}
            </select>
          </div>
          {/* [改修①] 有効期限 + ツールチップ */}
          <div>
            <FieldLabel label={t('users.grant_field_expires')} tip={t('users.grant_field_expires_tip')} />
            <input type="datetime-local" value={expiresAt}
              onChange={e => setExpiresAt(e.target.value)}
              disabled={!canManage} className={inputCls}
              title={t('users.grant_expires_at')} />
          </div>
        </div>
        {!isScopedKey && permKey && (
          <p className="text-[11px] text-gray-400">{t('users.grant_scope_global_only_hint')}</p>
        )}
        {/* [改修①] 理由 (監査用メモ) + ツールチップ */}
        <div>
          <FieldLabel label={t('users.grant_field_reason')} tip={t('users.grant_field_reason_tip')} />
          <input type="text" value={reason} onChange={e => setReason(e.target.value)}
            placeholder={t('users.grant_reason_placeholder')}
            disabled={!canManage} className={inputCls} />
        </div>
        {canManage && (
          <div className="flex flex-wrap items-center gap-2">
            {/* [改修⑥] ボタン名を「付与」に改称。押下時点では表示のみ更新し、
                保存は親モーダル下部の保存ボタンで行う旨の案内を併記する。 */}
            <button type="button" onClick={stageAdd} disabled={submitting || !permKey}
              className="btn-puffy px-4 py-2 text-gray-700 font-bold text-sm flex items-center gap-2 disabled:opacity-60">
              <Plus size={14} /> {t('users.grant_add_btn')}
            </button>
            <p className="text-[11px] text-gray-400">{t('users.grants_pending_hint')}</p>
          </div>
        )}
      </div>

      {/* ── 付与中の個別権限 (既存 + 保留中の追加) ─────────────── */}
      <div>
        <label className="block text-xs font-bold text-gray-500 mb-1">{t('users.grants_section_label')}</label>
        {visibleGrants.length === 0 && pendingAdds.length === 0 ? (
          <p className="text-xs text-gray-400">{t('users.grants_empty')}</p>
        ) : (
          <div className="border border-pastel-blue/20 dark:border-dream-border rounded-xl p-2 max-h-[180px] overflow-y-auto space-y-1">
            {visibleGrants.map(g => (
              <div key={g.id}
                className={`flex items-center gap-2 px-2 py-1.5 rounded-lg text-xs ${g.is_active ? '' : 'opacity-50'}`}>
                <span className={`text-[10px] font-black px-1.5 py-0.5 rounded ${g.effect === 'deny' ? 'bg-red-100 text-red-700' : 'bg-green-100 text-green-700'}`}>
                  {g.effect === 'deny' ? t('users.grant_effect_deny') : t('users.grant_effect_allow')}
                </span>
                {/* [改修②④] キーは表示せず説明文のみ (キーは title で確認可) */}
                <span className="font-bold text-gray-700 dark:text-gray-200 flex-1 break-words" title={g.permission_key}>
                  {permLabelByKey(g.permission_key)}
                </span>
                <span className="text-gray-400 truncate max-w-[90px]" title={scopeLabel(g)}>{scopeLabel(g)}</span>
                <span className="text-gray-400 whitespace-nowrap">
                  {g.expires_at ? fmtDate(g.expires_at) : t('users.grant_no_expiry')}
                </span>
                {g.reason && <span className="text-gray-400 truncate max-w-[100px]" title={g.reason}>{g.reason}</span>}
                {!g.is_active && (
                  <span className="text-[10px] font-black text-gray-500">{t('users.grant_expired')}</span>
                )}
                {canManage && (
                  <button type="button" onClick={() => stageRemove(g.id)}
                    className="p-1 rounded hover:bg-red-50 text-red-400"
                    aria-label={t('common.delete')} title={t('common.delete')}>
                    <Trash2 size={13} />
                  </button>
                )}
              </div>
            ))}
            {/* [改修⑥] 保留中の追加行 (未保存バッジ付き。× で取り消し可) */}
            {pendingAdds.map(p => (
              <div key={p.tempId} className="flex items-center gap-2 px-2 py-1.5 rounded-lg text-xs bg-amber-50/60 dark:bg-amber-900/10">
                <span className={`text-[10px] font-black px-1.5 py-0.5 rounded ${p.effect === 'deny' ? 'bg-red-100 text-red-700' : 'bg-green-100 text-green-700'}`}>
                  {p.effect === 'deny' ? t('users.grant_effect_deny') : t('users.grant_effect_allow')}
                </span>
                <span className="font-bold text-gray-700 dark:text-gray-200 flex-1 break-words" title={p.permission_key}>
                  {permLabelByKey(p.permission_key)}
                </span>
                <span className="text-gray-400 truncate max-w-[90px]"
                  title={p.server_id ? (serverNameMap[p.server_id] || p.server_id) : t('users.grant_scope_all')}>
                  {p.server_id ? (serverNameMap[p.server_id] || p.server_id) : t('users.grant_scope_all')}
                </span>
                <span className="text-gray-400 whitespace-nowrap">
                  {p.expires_at ? fmtDate(p.expires_at) : t('users.grant_no_expiry')}
                </span>
                {p.reason && <span className="text-gray-400 truncate max-w-[100px]" title={p.reason}>{p.reason}</span>}
                {pendingBadge}
                {canManage && (
                  <button type="button" onClick={() => unstageAdd(p.tempId)}
                    className="p-1 rounded hover:bg-red-50 text-red-400"
                    aria-label={t('common.delete')} title={t('common.delete')}>
                    <Trash2 size={13} />
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* ── 実効権限一覧 (ロール由来 + 個別由来の合成結果) ──── */}
      {/* [改修⑥] 保留中の変更を合成したプレビューを表示する
          (最終的な強制は保存後にバックエンドが行う)。 */}
      <div>
        <label className="block text-xs font-bold text-gray-500 mb-1">{t('users.effective_section_label')}</label>
        <p className="text-[11px] text-gray-400 mb-1">{t('users.effective_section_hint')}</p>
        <div className="border border-pastel-blue/20 dark:border-dream-border rounded-xl p-2 max-h-[220px] overflow-y-auto space-y-1">
          {mergedEffective.map(ep => (
            <div key={ep.key} className="flex items-center gap-2 px-2 py-1 rounded-lg text-xs">
              <span className={`w-2 h-2 rounded-full flex-shrink-0 ${ep.allowed ? 'bg-green-400' : 'bg-gray-300'}`} />
              {/* [改修②④] キーは表示せず説明文のみ (キーは title で確認可) */}
              <span className="font-bold text-gray-700 dark:text-gray-200 flex-1 break-words" title={ep.key}>
                {permLabelByKey(ep.key)}
              </span>
              {sourceBadge(ep.source)}
              {ep.grant && (ep.grant.allow_server_ids.length > 0 || ep.grant.deny_server_ids.length > 0) && (
                <span className="text-[10px] text-gray-400 truncate max-w-[120px]"
                  title={[
                    ...ep.grant.allow_server_ids.map(id => `${t('users.grant_effect_allow')}: ${serverNameMap[id] || id}`),
                    ...ep.grant.deny_server_ids.map(id => `${t('users.grant_effect_deny')}: ${serverNameMap[id] || id}`),
                  ].join(', ')}>
                  {t('users.effective_scoped_servers', {
                    count: ep.grant.allow_server_ids.length + ep.grant.deny_server_ids.length,
                  })}
                </span>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
