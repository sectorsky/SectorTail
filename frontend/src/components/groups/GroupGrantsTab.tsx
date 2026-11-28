'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tab panel displaying staged permission grants and synthesized effective preview inside GroupEditModal.
 * JA: グループ編集モーダル内で保留中の個別権限一覧および合成後プレビューを表示するタブ。
 */
import { Trash2, Info } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { getPermissionLabel } from '@/components/rbac/PermissionPicker'
import GroupGrantForm, { type PendingGroupGrant } from '@/components/groups/GroupGrantForm'
import type { GroupPermissionGrant, Permission } from '@/types'

export type { PendingGroupGrant }

interface ServerOption {
  id: string
  name: string
  display_name?: string
}

interface GroupGrantsTabProps {
  visible: boolean
  isCreateMode: boolean
  canEditGrants: boolean
  submitting: boolean
  permMaster: Permission[]
  servers: ServerOption[]
  serverNameMap: Record<string, string>
  visibleGrants: GroupPermissionGrant[]
  pendingAdds: PendingGroupGrant[]
  effectivePreview: Array<{ key: string; source: 'role' | 'grant_allow' | 'grant_deny' }>
  onStageAdd: (grant: Omit<PendingGroupGrant, 'tempId'>) => void
  onRequestStageRemove: (grantId: string) => void
  onUnstageAdd: (tempId: string) => void
}

/**
 * EN: Renders grant input form, saved/pending grants rows, and synthesized effective permissions.
 * JA: 権限付与フォーム、保存済み/保留中の権限行、およびロール合算プレビューを描画。
 */
export default function GroupGrantsTab({
  visible,
  isCreateMode,
  canEditGrants,
  submitting,
  permMaster,
  servers,
  serverNameMap,
  visibleGrants,
  pendingAdds,
  effectivePreview,
  onStageAdd,
  onRequestStageRemove,
  onUnstageAdd,
}: GroupGrantsTabProps) {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const permDescMap = new Map(permMaster.map(p => [p.key, p.description]))

  const fmtDate = (iso?: string | null) => (!iso ? t('groups.grant_no_expiry') : formatDateTZ(iso))

  return (
    <div className={`overflow-y-auto flex-1 pr-1 pb-1 ${visible ? '' : 'hidden'}`}>
      <div className="space-y-4">
        <p className="text-[11px] text-gray-400">{t('groups.grants_hint')}</p>

        {canEditGrants && (
          <GroupGrantForm permMaster={permMaster} servers={servers} submitting={submitting} onStageAdd={onStageAdd} />
        )}

        {isCreateMode && (
          <p className="text-[11px] text-gray-500 dark:text-gray-400 inline-flex items-start gap-1.5">
            <Info size={12} className="mt-0.5 flex-shrink-0" />
            {t('groups.grants_create_mode_hint')}
          </p>
        )}

        <div>
          <label className="block text-xs font-bold text-gray-500 dark:text-gray-300 mb-1">
            {t('groups.grants_section_label')}
          </label>
          {visibleGrants.length === 0 && pendingAdds.length === 0 ? (
            <p className="text-xs text-gray-400">{t('groups.grants_empty')}</p>
          ) : (
            <div className="border border-pastel-blue/20 dark:border-dream-border rounded-xl p-2 max-h-[220px] overflow-y-auto space-y-1">
              {visibleGrants.map(g => (
                <div key={g.id} className={`flex items-center gap-2 px-2 py-1.5 rounded-lg text-xs ${g.is_active ? '' : 'opacity-50'}`}>
                  <span className={`text-[10px] font-black px-1.5 py-0.5 rounded ${g.effect === 'deny' ? 'bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-300' : 'bg-emerald-100 dark:bg-emerald-900/30 text-emerald-700 dark:text-emerald-300'}`}>
                    {g.effect === 'deny' ? t('groups.grant_effect_deny') : t('groups.grant_effect_allow')}
                  </span>
                  <span className="font-bold text-gray-700 dark:text-gray-200 flex-1 break-words" title={g.permission_key}>
                    {getPermissionLabel(g.permission_key, permDescMap.get(g.permission_key), t)}
                  </span>
                  <span className="text-gray-400 truncate max-w-[90px]">{g.server_name || t('groups.grant_scope_all')}</span>
                  <span className="text-gray-400 whitespace-nowrap">{fmtDate(g.expires_at)}</span>
                  {canEditGrants && (
                    <button type="button" onClick={() => onRequestStageRemove(g.id)} className="p-1 rounded hover:bg-red-50 dark:hover:bg-red-900/30 text-red-400" aria-label={t('common.delete')}>
                      <Trash2 size={13} />
                    </button>
                  )}
                </div>
              ))}
              {pendingAdds.map(p => (
                <div key={p.tempId} className="flex items-center gap-2 px-2 py-1.5 rounded-lg text-xs bg-amber-50/60 dark:bg-amber-900/20">
                  <span className={`text-[10px] font-black px-1.5 py-0.5 rounded ${p.effect === 'deny' ? 'bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-300' : 'bg-emerald-100 dark:bg-emerald-900/30 text-emerald-700 dark:text-emerald-300'}`}>
                    {p.effect === 'deny' ? t('groups.grant_effect_deny') : t('groups.grant_effect_allow')}
                  </span>
                  <span className="font-bold text-gray-700 dark:text-gray-200 flex-1 break-words" title={p.permission_key}>
                    {getPermissionLabel(p.permission_key, permDescMap.get(p.permission_key), t)}
                  </span>
                  <span className="text-gray-400 truncate max-w-[90px]">{p.server_id ? (serverNameMap[p.server_id] || p.server_id) : t('groups.grant_scope_all')}</span>
                  <span className="text-gray-400 whitespace-nowrap">{fmtDate(p.expires_at)}</span>
                  <span className="text-[10px] font-black px-1.5 py-0.5 rounded whitespace-nowrap bg-amber-100 dark:bg-amber-900/40 text-amber-700 dark:text-dream-neon-yellow">{t('common.unsaved')}</span>
                  {canEditGrants && (
                    <button type="button" onClick={() => onUnstageAdd(p.tempId)} className="p-1 rounded hover:bg-red-50 dark:hover:bg-red-900/30 text-red-400" aria-label={t('common.delete')}>
                      <Trash2 size={13} />
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        <div>
          <label className="block text-xs font-bold text-gray-500 dark:text-gray-300 mb-1">{t('groups.effective_section_label')}</label>
          <p className="text-[11px] text-gray-400 mb-1">{t('groups.effective_hint')}</p>
          {effectivePreview.length === 0 ? (
            <p className="text-xs text-gray-400">{t('groups.grants_empty')}</p>
          ) : (
            <div className="border border-pastel-blue/20 dark:border-dream-border rounded-xl p-2 max-h-[200px] overflow-y-auto space-y-1">
              {effectivePreview.map(ep => (
                <div key={ep.key} className="flex items-center gap-2 px-2 py-1 rounded-lg text-xs">
                  <span className={`w-2 h-2 rounded-full flex-shrink-0 ${ep.source === 'grant_deny' ? 'bg-red-400' : 'bg-emerald-400'}`} />
                  <span className="font-bold text-gray-700 dark:text-gray-200 flex-1 break-words" title={ep.key}>
                    {getPermissionLabel(ep.key, permDescMap.get(ep.key), t)}
                  </span>
                  <span className={`text-[10px] font-black px-1.5 py-0.5 rounded whitespace-nowrap ${
                    ep.source === 'role'
                      ? 'bg-pastel-blue/30 text-blue-700 dark:text-dream-neon-blue'
                      : ep.source === 'grant_allow'
                        ? 'bg-emerald-100 dark:bg-emerald-900/30 text-emerald-700 dark:text-emerald-300'
                        : 'bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-300'
                  }`}>
                    {ep.source === 'role' ? t('groups.source_role') : ep.source === 'grant_allow' ? t('groups.source_grant_allow') : t('groups.source_grant_deny')}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
