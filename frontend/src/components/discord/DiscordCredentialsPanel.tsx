'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Management panel listing, toggling, editing, and safely deleting Discord credential sets.
 * JA: Discord 資格情報セットの一覧表示、有効無効切替、編集、および安全な確認付き削除を担う管理パネル。
 */

import { useEffect } from 'react'
import { AnimatePresence } from 'framer-motion'
import { Copy, Edit, Plus, Send, ShieldCheck, ShieldOff, Trash2 } from 'lucide-react'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import Tooltip from '@/components/Tooltip'
import DiscordCredentialEditor from '@/components/discord/DiscordCredentialEditor'
import DiscordCredentialInheritModal from '@/components/discord/DiscordCredentialInheritModal'
import { useI18n } from '@/contexts/I18nContext'
import { useDiscordCredentials } from '@/hooks/useDiscordCredentials'

const ICON_BUTTON =
  'flex h-9 w-9 items-center justify-center rounded-2xl text-gray-500 transition hover:-translate-y-0.5 hover:bg-pastel-blue/20 dark:text-gray-300 dark:hover:bg-dream-bg'

interface Props {
  scope: 'global' | 'server'
  serverId?: string | null
  onLoadedCount?: (count: number) => void
  onMutated?: () => void
}

/**
 * EN: Render scoped Discord credential sets with tab filtering and modal confirmations.
 * JA: スコープ別の Discord 資格情報セット一覧、種別タブ切替、および安全確認モーダルを描画する。
 */
export default function DiscordCredentialsPanel({ scope, serverId, onLoadedCount, onMutated }: Props) {
  const { t } = useI18n()
  const state = useDiscordCredentials(scope, serverId, onMutated)

  useEffect(() => {
    if (!state.loading) {
      onLoadedCount?.(state.items.length)
    }
  }, [state.loading, state.items.length, onLoadedCount])

  return (
    <section className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <h3 className="text-base font-black text-gray-800 dark:text-white">
            {t('discord_cred.panel_title')}
          </h3>
          <Tooltip text={t('discord_cred.panel_tip')} />
          <span className="rounded-full bg-pastel-blue/20 px-2 py-0.5 text-[10.5px] font-bold text-gray-500 dark:bg-dream-bg dark:text-gray-300">
            {scope === 'global'
              ? t('automation.discord_cred.scope_global')
              : t('automation.discord_cred.scope_server')}
          </span>
        </div>
        {state.canWrite && (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => state.setShowInherit(true)}
              disabled={state.inheritSources.length === 0}
              className="flex items-center gap-1 rounded-2xl border border-pastel-blue/30 px-3 py-1.5 text-xs font-bold text-gray-600 transition hover:bg-pastel-blue/20 disabled:opacity-50 dark:border-dream-border dark:text-gray-200"
            >
              <Copy size={12} /> {t('discord_cred.inherit_btn')}
            </button>
            <button
              type="button"
              onClick={state.openCreate}
              className="btn-puffy flex items-center gap-1 px-3 py-1.5 text-xs font-bold text-gray-700"
            >
              <Plus size={12} /> {t('discord_cred.create_btn')}
            </button>
          </div>
        )}
      </div>

      <div className="flex gap-2">
        {(['webhook', 'bot'] as const).map((k) => (
          <button
            key={k}
            type="button"
            onClick={() => state.setKindTab(k)}
            className={`rounded-2xl px-3 py-1.5 text-xs font-black transition ${
              state.kindTab === k
                ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-gray-800 shadow-btn dark:text-white'
                : 'bg-white/70 text-gray-500 hover:bg-pastel-blue/20 dark:bg-dream-surface dark:text-gray-300'
            }`}
          >
            {k === 'webhook' ? t('discord_cred.kind_webhook') : t('discord_cred.kind_bot')}
          </button>
        ))}
      </div>

      {state.loading ? (
        <LoadingSpinner className="py-6" />
      ) : state.filtered.length === 0 ? (
        <div className="rounded-3xl border-2 border-dashed border-pastel-blue/30 px-4 py-6 text-center text-xs text-gray-400 dark:border-dream-border">
          {t('discord_cred.empty')}
        </div>
      ) : (
        <ul className="space-y-2">
          {state.filtered.map((cred) => (
            <li
              key={cred.id}
              className={`flex flex-wrap items-center gap-3 rounded-2xl border border-pastel-blue/20 bg-white/70 p-3 dark:border-dream-border dark:bg-dream-surface ${
                cred.is_enabled ? '' : 'opacity-60'
              }`}
            >
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-bold text-gray-800 dark:text-white">{cred.name}</p>
                <p className="mt-0.5 flex flex-wrap items-center gap-1 text-[11px] text-gray-500 dark:text-gray-300">
                  <span className="rounded-full bg-pastel-blue/20 px-2 py-0.5 dark:bg-dream-bg">
                    {cred.kind === 'webhook' ? t('discord_cred.kind_webhook') : t('discord_cred.kind_bot')}
                  </span>
                  <span
                    className={`rounded-full px-2 py-0.5 ${
                      cred.has_secret
                        ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-200'
                        : 'bg-red-100 text-red-700 dark:bg-red-500/20 dark:text-red-200'
                    }`}
                  >
                    {cred.has_secret ? t('discord_cred.secret_set') : t('discord_cred.secret_unset')}
                  </span>
                  {cred.kind === 'bot' && (
                    <span
                      className={`rounded-full px-2 py-0.5 ${
                        cred.has_default_channel_id
                          ? 'bg-pastel-yellow/40 text-amber-700 dark:bg-amber-500/20 dark:text-amber-100'
                          : 'bg-gray-100 text-gray-500 dark:bg-dream-bg dark:text-gray-300'
                      }`}
                    >
                      {cred.has_default_channel_id ? t('discord_cred.channel_set') : t('discord_cred.channel_unset')}
                    </span>
                  )}
                  {(cred.linked_server_count ?? 0) > 0 && (
                    <span
                      title={
                        cred.linked_server_names && cred.linked_server_names.length > 0
                          ? t('discord_cred.in_use_tooltip', {
                              servers: cred.linked_server_names.join(', '),
                            })
                          : t('discord_cred.in_use_badge', {
                              count: cred.linked_server_count ?? 0,
                            })
                      }
                      className="rounded-full bg-pastel-blue/25 px-2 py-0.5 font-bold text-gray-700 dark:bg-dream-neon-blue/20 dark:text-dream-neon-blue"
                    >
                      {t('discord_cred.in_use_badge', { count: cred.linked_server_count ?? 0 })}
                    </span>
                  )}
                  {cred.description && <span className="truncate text-gray-400">{cred.description}</span>}
                </p>
              </div>
              {state.canWrite && (
                <div className="flex gap-1">
                  <button
                    type="button"
                    onClick={() => void state.executeTest(cred)}
                    disabled={!cred.is_enabled || Boolean(state.testingId)}
                    className={`${ICON_BUTTON} text-pastel-blue disabled:cursor-not-allowed disabled:opacity-40 dark:text-dream-neon-blue`}
                    title={state.testingId === cred.id ? t('discord_cred.testing') : t('discord_cred.test_btn')}
                    aria-label={t('discord_cred.test_btn')}
                  >
                    <Send size={15} />
                  </button>
                  <button
                    type="button"
                    onClick={() => void state.toggleEnabled(cred)}
                    className={ICON_BUTTON}
                    title={cred.is_enabled ? t('discord_cred.disable') : t('discord_cred.enable')}
                  >
                    {cred.is_enabled ? (
                      <ShieldCheck size={16} className="text-emerald-500" />
                    ) : (
                      <ShieldOff size={16} className="text-gray-400" />
                    )}
                  </button>
                  <button
                    type="button"
                    onClick={() => state.openEdit(cred)}
                    className={ICON_BUTTON}
                    title={t('common.edit')}
                  >
                    <Edit size={16} />
                  </button>
                  <button
                    type="button"
                    onClick={() => state.setDeleteTarget(cred)}
                    className={`${ICON_BUTTON} text-red-400 hover:bg-red-50 dark:hover:bg-red-500/10`}
                    title={t('common.delete')}
                  >
                    <Trash2 size={16} />
                  </button>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}

      <AnimatePresence>
        {state.showEditor && (
          <DiscordCredentialEditor
            initial={state.editing}
            scope={scope}
            serverId={serverId}
            defaultKind={state.kindTab}
            onCancel={() => state.setShowEditor(false)}
            onSubmit={state.handleSubmit}
          />
        )}
        {state.showInherit && (
          <DiscordCredentialInheritModal
            sources={state.inheritSources}
            targetScope={scope}
            serverId={serverId}
            onCancel={() => state.setShowInherit(false)}
            onSubmit={state.handleInheritSubmit}
          />
        )}
      </AnimatePresence>

      <ConfirmActionModal
        open={Boolean(state.deleteTarget)}
        tone="danger"
        loading={state.deleting}
        title={t('common.delete')}
        description={state.deleteTarget ? t('discord_cred.delete_confirm', { name: state.deleteTarget.name }) : ''}
        confirmLabel={t('common.delete')}
        onCancel={() => state.setDeleteTarget(null)}
        onConfirm={state.confirmDelete}
      />

      <ConfirmActionModal
        open={Boolean(state.testTarget)}
        tone="info"
        loading={Boolean(state.testTarget && state.testingId === state.testTarget.id)}
        title={t('discord_cred.test_channel_prompt_title')}
        description={
          state.testTarget
            ? t('discord_cred.test_channel_prompt_desc', { name: state.testTarget.name })
            : ''
        }
        confirmLabel={t('discord_cred.test_btn')}
        inputConfig={{
          label: t('discord_cred.test_channel_label'),
          placeholder: t('discord_cred.field_default_channel_id_ph'),
          required: true,
          maxLength: 32,
        }}
        onCancel={() => state.setTestTarget(null)}
        onConfirm={(val) => {
          if (state.testTarget) void state.executeTest(state.testTarget, val)
        }}
      />
    </section>
  )
}
