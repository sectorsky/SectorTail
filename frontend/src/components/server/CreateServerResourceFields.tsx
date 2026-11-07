'use client'

/**
 * EN: Resource allocation and port configuration fields for server creation modal.
 * JA: サーバー新規作成モーダルにおけるリソース割り当ておよびポート設定フィールドコンポーネント。
 */

import { AlertTriangle } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import type { CreateServerFormState } from '@/lib/createServerPayload'
import type { MinecraftServer } from '@/types'

interface Props {
  form: CreateServerFormState
  setForm: React.Dispatch<React.SetStateAction<CreateServerFormState>>
  isBedrock: boolean
  isProxy: boolean
  inputClassName: string
  existingServers?: MinecraftServer[]
}

export default function CreateServerResourceFields({
  form,
  setForm,
  isBedrock,
  isProxy,
  inputClassName,
  existingServers = [],
}: Props) {
  const { t } = useI18n()

  // EN: Identify existing managed servers sharing the same port to display a non-blocking preparation/switchover warning.
  // JA: 事前準備・切り替え運用時の注意喚起として、同一ポート番号が設定された既存サーバーを検出する。
  const conflictingServerNames = (() => {
    if (form.server_type === 'mc_xbox_broadcast') return []
    const trimmed = (form.port || '').trim()
    if (!trimmed) return []
    const portNum = parseInt(trimmed, 10)
    if (!Number.isFinite(portNum) || portNum < 1 || portNum > 65535) return []
    return existingServers
      .filter((s) => (s.server_type || '').toLowerCase() !== 'mc_xbox_broadcast' && Number(s.port) === portNum)
      .map((s) => s.display_name || s.name)
  })()

  const portLabel = (() => {
    if (isBedrock) return `${t('servers.port_ipv4')} ${t('servers.port_default_bedrock')}`
    if (
      form.server_type === 'geyser_standalone' ||
      form.server_type === 'bedrock_connect' ||
      form.server_type === 'waterdogpe'
    ) {
      return `${t('servers.port')} ${t('servers.port_default_bedrock')}`
    }
    if (form.server_type === 'viaproxy') {
      return `${t('servers.port')} ${t('servers.port_default_viaproxy')}`
    }
    if (form.server_type === 'velocity' || form.server_type === 'bungeecord') {
      return `${t('servers.port')} ${t('servers.port_default_proxy')}`
    }
    return `${t('servers.port')} ${t('servers.port_default_java')}`
  })()

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        {!isBedrock && (
          <>
            <div>
              <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                {t('servers.max_memory')}
              </label>
              <input
                value={form.max_memory}
                onChange={(e) => setForm({ ...form, max_memory: e.target.value })}
                placeholder="2G"
                className={inputClassName}
              />
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                {t('servers.min_memory')}
              </label>
              <input
                value={form.min_memory}
                onChange={(e) => setForm({ ...form, min_memory: e.target.value })}
                placeholder="1G"
                className={inputClassName}
              />
            </div>
          </>
        )}
        <div>
          <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
            {portLabel}
          </label>
          <input
            type="number"
            value={form.port}
            onChange={(e) => setForm({ ...form, port: e.target.value })}
            placeholder={t('servers.port_auto')}
            className={inputClassName}
          />
          {form.server_type === 'mc_xbox_broadcast' && (
            <p className="text-[11px] text-gray-400 dark:text-gray-500 mt-1">
              {t('servers.port_mc_xbox_broadcast_hint')}
            </p>
          )}
        </div>
        {isBedrock && (
          <div>
            <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
              {t('servers.port_ipv6')} {t('servers.port_default_bedrock_v6')}
            </label>
            <input
              type="number"
              value={form.port_secondary}
              onChange={(e) => setForm({ ...form, port_secondary: e.target.value })}
              placeholder={t('servers.port_auto')}
              className={inputClassName}
            />
          </div>
        )}
      </div>

      {conflictingServerNames.length > 0 && (
        <div className="p-3 rounded-xl border border-amber-300/60 bg-amber-50 dark:border-amber-700/40 dark:bg-amber-900/20 text-xs text-amber-700 dark:text-amber-300 flex items-start gap-1.5 font-semibold">
          <AlertTriangle size={14} className="shrink-0 mt-0.5" />
          <span>
            {t('servers.port_duplicate_warning', {
              port: form.port.trim(),
              names: conflictingServerNames.join(', '),
            })}
          </span>
        </div>
      )}

      {!isBedrock && !isProxy && (
        <div>
          <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
            {t('servers.query_port')}
          </label>
          <input
            type="number"
            value={form.port_secondary}
            onChange={(e) => setForm({ ...form, port_secondary: e.target.value })}
            placeholder={t('servers.query_port_auto')}
            className={inputClassName}
          />
          <p className="text-xs text-gray-400 dark:text-gray-500 mt-1">
            {t('servers.query_port_hint')}
          </p>
        </div>
      )}

      {!isBedrock && (
        <div className="flex items-center gap-3">
          <input
            type="checkbox"
            id="auto_restart"
            checked={form.auto_restart}
            onChange={(e) => setForm({ ...form, auto_restart: e.target.checked })}
            className="w-4 h-4 rounded accent-pastel-blue"
          />
          <label
            htmlFor="auto_restart"
            className="text-sm font-semibold text-gray-600 dark:text-gray-300"
          >
            {t('servers.auto_restart')}
          </label>
        </div>
      )}
    </div>
  )
}
