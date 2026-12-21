'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Administrator WebAuthn / Passkeys Relying Party policy card for /admin/security.
 * JA: 管理者向け WebAuthn / Passkeys Relying Party 設定カード (/admin/security)。
 */

import { useCallback, useEffect, useState } from 'react'
import { Fingerprint, Save } from 'lucide-react'
import toast from 'react-hot-toast'
import LoadingSpinner from '@/components/LoadingSpinner'
import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import { passkeysApi } from '@/lib/api/passkeys'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage } from '@/lib/utils'

const INPUT_CLS =
  'w-full rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border ' +
  'bg-white dark:bg-dream-bg px-3 py-2 text-xs font-semibold text-gray-800 dark:text-white ' +
  'focus:outline-none focus:border-pastel-blue dark:focus:border-dream-neon-blue disabled:opacity-50'

/**
 * EN: Renders admin controls for WebAuthn RP ID, RP display name, allowed origins, and UV policy.
 * JA: WebAuthn の RP ID・表示名・許可オリジン・ユーザー検証必須ポリシーの管理者設定 UI を描画する。
 */
export default function AdminWebAuthnSettingsCard() {
  const { t } = useI18n()
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [rpId, setRpId] = useState('')
  const [rpName, setRpName] = useState('')
  const [origins, setOrigins] = useState('')
  const [requireUv, setRequireUv] = useState(true)
  const [effectiveRpId, setEffectiveRpId] = useState('')
  const [effectiveOrigins, setEffectiveOrigins] = useState<string[]>([])

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await passkeysApi.getAdminSettings()
      setRpId(res.data.rp_id || '')
      setRpName(res.data.rp_name || '')
      setOrigins(res.data.origins || '')
      setRequireUv(Boolean(res.data.require_uv))
      setEffectiveRpId(res.data.effective_rp_id || '')
      setEffectiveOrigins(Array.isArray(res.data.effective_origins) ? res.data.effective_origins : [])
    } catch (err: unknown) {
      toast.error(extractErrorMessage(err, t('admin.webauthn.load_error'), t))
    } finally {
      setLoading(false)
    }
  }, [t])

  useEffect(() => {
    void load()
  }, [load])

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault()
    if (saving) return
    setSaving(true)
    try {
      const res = await passkeysApi.updateAdminSettings({
        rp_id: rpId,
        rp_name: rpName,
        origins,
        require_uv: requireUv,
      })
      setEffectiveRpId(res.data.effective_rp_id || '')
      setEffectiveOrigins(Array.isArray(res.data.effective_origins) ? res.data.effective_origins : [])
      toast.success(t('admin.webauthn.save_success'))
    } catch (err: unknown) {
      if (isReauthCancelled(err)) return
      toast.error(extractErrorMessage(err, t('admin.webauthn.save_error'), t))
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="card-puffy p-5 space-y-4">
      <div className="flex items-center gap-2">
        <Fingerprint size={18} className="text-blue-500 dark:text-dream-neon-blue" />
        <div>
          <h3 className="font-black text-gray-800 dark:text-white">{t('admin.webauthn.title')}</h3>
          <p className="text-xs text-gray-500 dark:text-gray-400">{t('admin.webauthn.desc')}</p>
        </div>
      </div>

      {loading ? (
        <LoadingSpinner size="sm" className="py-6" />
      ) : (
        <form onSubmit={handleSave} className="space-y-3">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div>
              <label className="mb-1 flex items-center gap-1.5 text-xs font-bold text-gray-600 dark:text-gray-300">
                <span>{t('admin.webauthn.rp_id_label')}</span>
                <Tooltip variant="warning" text={t('admin.webauthn.rp_id_tip')} />
              </label>
              <input
                type="text"
                value={rpId}
                onChange={(e) => setRpId(e.target.value)}
                placeholder={effectiveRpId || 'panel.example.com'}
                className={INPUT_CLS}
              />
            </div>
            <div>
              <label className="mb-1 flex items-center gap-1.5 text-xs font-bold text-gray-600 dark:text-gray-300">
                <span>{t('admin.webauthn.rp_name_label')}</span>
                <Tooltip text={t('admin.webauthn.rp_name_tip')} />
              </label>
              <input
                type="text"
                value={rpName}
                onChange={(e) => setRpName(e.target.value)}
                placeholder="SectorTail"
                className={INPUT_CLS}
              />
            </div>
          </div>

          <div>
            <label className="mb-1 flex items-center gap-1.5 text-xs font-bold text-gray-600 dark:text-gray-300">
              <span>{t('admin.webauthn.origins_label')}</span>
              <Tooltip text={t('admin.webauthn.origins_tip')} />
            </label>
            <input
              type="text"
              value={origins}
              onChange={(e) => setOrigins(e.target.value)}
              placeholder={effectiveOrigins.join(', ') || 'https://panel.example.com'}
              className={INPUT_CLS}
            />
          </div>

          <label className="flex items-center gap-2 text-xs font-bold text-gray-600 dark:text-gray-300 cursor-pointer">
            <input
              type="checkbox"
              checked={requireUv}
              onChange={(e) => setRequireUv(e.target.checked)}
              className="h-4 w-4 accent-pastel-blue"
            />
            <span>{t('admin.webauthn.require_uv_label')}</span>
            <Tooltip text={t('admin.webauthn.require_uv_tip')} />
          </label>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
            <span className="text-[11px] font-semibold text-gray-500 dark:text-gray-400">
              {t('admin.webauthn.effective_hint', {
                rpId: effectiveRpId || '-',
                origins: effectiveOrigins.join(', ') || '-',
              })}
            </span>
            <button
              type="submit"
              disabled={saving}
              className="btn-puffy px-4 py-2 text-xs font-black text-gray-700 dark:text-gray-900 inline-flex items-center gap-1.5 disabled:opacity-50"
            >
              <Save size={14} />
              <span>{saving ? t('common.saving') : t('common.save')}</span>
            </button>
          </div>
        </form>
      )}
    </div>
  )
}
