'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Restore dialog. It asks where to restore from only when there is more than one place, then how much to restore,
 *     and keeps a copy of the current files unless that is switched off.
 * JA: バックアップから元に戻すダイアログ。保存先が複数ある場合だけ取り出す場所を聞き、続けて戻す範囲を聞く。
 *     オフにしない限り、今のファイルを先に残しておく。
 */
import { useEffect, useState } from 'react'
import { Lock, RotateCcw } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import RestoreModeOptions, { type RestoreMode } from '@/components/backup/RestoreModeOptions'
import RestoreContents from '@/components/backup/restore/RestoreContents'
import RestoreDirectNotice from '@/components/backup/restore/RestoreDirectNotice'
import RestoreSourceList from '@/components/backup/restore/RestoreSourceList'
import RestoreStopDialog from '@/components/backup/restore/RestoreStopDialog'
import Dialog from '@/components/ui/Dialog'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { useRestoreArchive } from '@/hooks/useRestoreArchive'
import { backupApi } from '@/lib/api'
import { placeName, sourceBody, sourceState, type RestoreOptions, type RestoreRequest } from '@/lib/restoreSource'
import { targetPathsOf } from '@/lib/restoreTree'
import { extractErrorMessage, formatBytes } from '@/lib/utils'
import type { Backup } from '@/types'

interface Props {
  serverId: string
  backup: Backup
  onRestore: (params: RestoreRequest) => Promise<void>
  onClose: () => void
}

const PASSWORD_ERRORS = ['backup.notif.decryption_password_required', 'backup.notif.decryption_failed']
/** EN: Errors after which restoring cannot work either. JA: 中身を読めないだけでなく、復元もできないエラー。 */
const FATAL_ERRORS = [...PASSWORD_ERRORS, 'backup.preview_source_missing', 'backup.preview_source_unauthorized']

export default function RestoreModal({ serverId, backup, onRestore, onClose }: Props) {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const archive = useRestoreArchive(serverId, backup)
  const { source, tree, error, plan } = archive

  const [partial, setPartial] = useState(false)
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [passwordInput, setPasswordInput] = useState('')
  const [keepCopy, setKeepCopy] = useState(true)
  const [mode, setMode] = useState<RestoreMode>({ overwrite: true, autoStop: false, force: false })
  const [submitting, setSubmitting] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const [askingStop, setAskingStop] = useState(false)
  const [discardCopy, setDiscardCopy] = useState(false)

  const direct = plan?.mode === 'direct'
  // EN: OneDrive cannot take a file of unknown size, which is what a copy made without local space is.
  // JA: OneDrive は、ローカルの容量を使わずに作るコピーのような、サイズが未確定のファイルを受け取れない。
  const canKeepCopy = !direct || source?.storage_type !== 'onedrive'
  const keepsCopy = keepCopy && canKeepCopy

  useEffect(() => { setSelected(new Set()) }, [tree])
  useEffect(() => { setPasswordInput('') }, [source])

  const submit = async (override?: Partial<RestoreOptions>) => {
    if (!source) return
    setSubmitting(true)
    const password = (archive.password || passwordInput).trim()
    const options: RestoreOptions = {
      target_paths: partial ? targetPathsOf(tree, selected) : [],
      overwrite: mode.overwrite,
      create_safety_backup: keepsCopy,
      auto_stop: mode.autoStop,
      confirm_stop: false,
      force: mode.force,
      ...(direct ? { direct: true, discard_safety_copy: discardCopy } : {}),
      ...(password ? { decryption_password: password } : {}),
      ...override,
    }
    try {
      if (!override && !options.force) {
        // EN: The restore request checks this again, so a failed lookup here is not an error.
        // JA: 復元の要求側でも同じ確認をするため、ここで状態を取得できなくてもエラーにはしない。
        const status = await backupApi.serverStatus(serverId).catch(() => null)
        if (status?.data?.running) {
          if (!options.auto_stop) {
            setAskingStop(true)
            return
          }
          options.confirm_stop = true
        }
      }
      await onRestore({ ...sourceBody(backup, source), options } as RestoreRequest)
      setAskingStop(false)
    } catch (err: any) {
      const reason = err?.response?.data?.detail || err?.response?.data?.error || ''
      if (typeof reason === 'string' && reason.includes('restore_needs_stop_confirmation')) setAskingStop(true)
      else toast.error(extractErrorMessage(err, t('backup.restore_error'), t))
    } finally {
      setSubmitting(false)
    }
  }

  const needsPassword = error !== null && PASSWORD_ERRORS.includes(error.key)
  const blocked = (error !== null && FATAL_ERRORS.includes(error.key)) || plan?.mode === 'impossible'
  const unreachable = !source && !archive.checking && archive.sources.every((item) => sourceState(item, false).blocked)
  const nothingChosen = partial && selected.size === 0
  const unlock = () => { if (passwordInput.trim()) archive.unlock(passwordInput.trim()) }
  const details = [formatDateTZ(backup.created_at), formatBytes(source?.size_bytes || backup.size_bytes), backup.name].filter(Boolean).join(t('ui.list_separator'))

  return (
    <>
      <Dialog
        open
        onClose={onClose}
        size="lg"
        title={t(source ? 'backup.restore_title' : unreachable ? 'backup.source_unreachable_title' : 'backup.source_select_title')}
        description={<span className="break-all">{details}</span>}
        footer={source && (
          <>
            <button type="button" onClick={onClose} className="btn-plain min-h-12 flex-1 px-5 text-base">{t('common.cancel')}</button>
            <button type="button" onClick={() => setConfirming(true)} disabled={submitting || blocked || nothingChosen} className="btn-puffy btn-puffy-danger inline-flex min-h-12 flex-1 items-center justify-center gap-2 px-5 text-base disabled:opacity-50">
              <RotateCcw size={18} aria-hidden="true" /> {submitting ? t('common.loading') : t('backup.execute_restore')}
            </button>
          </>
        )}
      >
        {!source ? (
          <RestoreSourceList sources={archive.sources} checking={archive.checking} onRecheck={archive.recheck} onChoose={archive.chooseSource} />
        ) : (
          <div className="space-y-5">
            {archive.sources.length > 1 && (
              <p className="flex flex-wrap items-center gap-x-3 text-sm text-gray-600 dark:text-gray-300">
                {t('backup.restore_from', { source: placeName(source, t) })}
                <button type="button" onClick={() => archive.chooseSource(null)} className="min-h-9 font-bold text-blue-600 hover:underline dark:text-dream-neon-blue">{t('backup.restore_change_source')}</button>
              </p>
            )}
            {error && (
              <div className="space-y-3 rounded-3xl bg-red-50 p-4 dark:bg-red-500/10">
                <p role="alert" className="text-sm font-bold text-red-700 dark:text-red-200">{error.message}</p>
                {!blocked && <p className="text-sm text-red-700 dark:text-red-200">{t('backup.preview_unavailable_all_ok')}</p>}
                {needsPassword && (
                  <form onSubmit={(event) => { event.preventDefault(); unlock() }} className="space-y-2">
                    <label htmlFor="restore-password" className="flex items-center gap-2 text-sm font-bold text-gray-700 dark:text-gray-100"><Lock size={16} aria-hidden="true" /> {t('backup.decryption_password_label')}</label>
                    <div className="flex flex-col gap-2.5 sm:flex-row">
                      <input id="restore-password" type="password" autoComplete="off" value={passwordInput} onChange={(event) => setPasswordInput(event.target.value)} placeholder={t('backup.decryption_password_placeholder')} className="min-h-11 flex-1 rounded-2xl border-2 border-line bg-white px-4 text-base text-gray-800 outline-none focus:border-blue-400 dark:bg-dream-surface dark:text-white" />
                      <button type="submit" disabled={!passwordInput.trim()} className="btn-puffy min-h-11 px-5 text-sm disabled:opacity-50">{t('backup.decryption_unlock_btn')}</button>
                    </div>
                  </form>
                )}
              </div>
            )}
            {!blocked && <RestoreContents archive={archive} partial={partial} onPartialChange={setPartial} selected={selected} onSelectedChange={setSelected} />}
            {plan && plan.mode !== 'normal' && (
              <RestoreDirectNotice plan={plan} keepsCopy={keepsCopy} canKeepCopy={canKeepCopy} discardCopy={discardCopy} onDiscardCopyChange={setDiscardCopy} />
            )}
            <div className="rounded-3xl bg-emerald-50 p-4 dark:bg-emerald-500/10">
              <Switch checked={keepsCopy} onChange={setKeepCopy} disabled={!canKeepCopy} label={t('backup.opt_create_safety_backup')} description={t('backup.opt_create_safety_backup_desc')} />
            </div>
            <RestoreModeOptions value={mode} onChange={setMode} />
          </div>
        )}
      </Dialog>

      <ConfirmActionModal
        open={confirming}
        tone="danger"
        zIndexClass="z-[60]"
        loading={submitting}
        title={t('backup.restore_final_confirm_title')}
        description={t('backup.restore_final_confirm_desc', { name: formatDateTZ(backup.created_at) || backup.name })}
        details={[
          ...(direct && plan ? [t('backup.direct_restore_desc', { needed: formatBytes(plan.needed_bytes), free: formatBytes(plan.free_bytes) }), t('backup.direct_restore_warning')] : []),
          partial ? t('backup.restore_final_some', { count: selected.size }) : t('backup.restore_final_all'),
          t(mode.overwrite ? 'backup.restore_final_extra_keep' : 'backup.restore_final_extra_clean'),
          t(keepsCopy ? 'backup.restore_final_safety_on' : 'backup.restore_final_safety_off'),
          ...(mode.autoStop ? [t('backup.opt_auto_stop')] : []),
        ]}
        confirmLabel={t('backup.execute_restore')}
        onCancel={() => setConfirming(false)}
        onConfirm={() => { setConfirming(false); void submit() }}
      />
      <RestoreStopDialog
        open={askingStop}
        busy={submitting}
        onCancel={() => setAskingStop(false)}
        onStop={() => void submit({ confirm_stop: true, auto_stop: true })}
        onForce={() => void submit({ force: true })}
      />
    </>
  )
}
