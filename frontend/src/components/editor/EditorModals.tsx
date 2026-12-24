'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Questions the editor asks before saving, converting, or closing.
 * JA: エディターが、保存、変換、終了の前に確認するダイアログ。
 */
import Dialog from '@/components/ui/Dialog'
import { useI18n } from '@/contexts/I18nContext'
import { type EditorTab } from '@/hooks/useEditorState'

interface EditorModalsProps {
  tabs: EditorTab[]
  activeTab: EditorTab | null | undefined
  showBackupModal: boolean
  pendingSavePath: string | null
  onConfirmBackupAndSave: () => void
  onSkipBackupAndSave: () => void
  onCloseBackupModal: () => void
  encodingTarget: string | null
  onConfirmEncodingConvert: () => void
  onCloseEncodingModal: () => void
  /** EN: A tab path, or 'exit' for leaving the editor. JA: 閉じるタブのパス。エディターを終える場合は 'exit'。 */
  confirmTarget: string | 'exit' | null
  onConfirmSaveAndClose: () => void
  onConfirmCloseWithoutSaving: () => void
  onCancelUnsaved: () => void
}

const PRIMARY = 'btn-puffy min-h-12 flex-1 px-5 text-base'
const SECONDARY = 'btn-plain min-h-12 flex-1 px-5 text-base'

export default function EditorModals({
  tabs, activeTab, showBackupModal, pendingSavePath, onConfirmBackupAndSave, onSkipBackupAndSave, onCloseBackupModal,
  encodingTarget, onConfirmEncodingConvert, onCloseEncodingModal,
  confirmTarget, onConfirmSaveAndClose, onConfirmCloseWithoutSaving, onCancelUnsaved,
}: EditorModalsProps) {
  const { t } = useI18n()
  const exiting = confirmTarget === 'exit'
  const closingName = tabs.find((tab) => tab.path === confirmTarget)?.name ?? ''
  const eol = activeTab?.content.includes('\r\n') ? 'CRLF' : 'LF'

  return (
    <>
      <Dialog
        open={showBackupModal && pendingSavePath !== null}
        onClose={onCloseBackupModal}
        size="sm"
        title={t('editor.backup_confirm_title')}
        description={t('editor.backup_confirm_desc')}
        footer={(
          <>
            <button type="button" onClick={onSkipBackupAndSave} className={SECONDARY}>{t('editor.backup_skip')}</button>
            <button type="button" onClick={onConfirmBackupAndSave} className={PRIMARY}>{t('editor.backup_create')}</button>
          </>
        )}
      >
        <p className="break-all font-mono text-sm text-gray-600 dark:text-gray-300">{pendingSavePath}</p>
      </Dialog>

      <Dialog
        open={encodingTarget !== null && Boolean(activeTab)}
        onClose={onCloseEncodingModal}
        size="sm"
        title={t('editor.encoding_confirm_title')}
        description={t('editor.encoding_confirm_desc')}
        footer={(
          <>
            <button type="button" onClick={onCloseEncodingModal} className={SECONDARY}>{t('common.cancel')}</button>
            <button type="button" onClick={onConfirmEncodingConvert} className={PRIMARY}>{t('editor.convert_save')}</button>
          </>
        )}
      >
        <dl className="space-y-1.5 text-sm">
          {[
            [t('editor.encoding'), `${(activeTab?.encoding || 'utf-8').toUpperCase()} → ${encodingTarget?.toUpperCase()}`],
            [t('editor.eol'), eol],
          ].map(([label, value]) => (
            <div key={label} className="flex gap-3">
              <dt className="w-24 shrink-0 font-bold text-gray-600 dark:text-gray-300">{label}</dt>
              <dd className="font-mono font-bold text-gray-800 dark:text-white">{value}</dd>
            </div>
          ))}
        </dl>
      </Dialog>

      <Dialog
        open={confirmTarget !== null}
        onClose={onCancelUnsaved}
        size="sm"
        title={t('editor.unsaved_confirm_title')}
        description={exiting ? t('editor.unsaved_all_confirm_desc') : t('editor.unsaved_confirm_desc', { name: closingName })}
        footer={(
          <div className="flex w-full flex-col gap-2.5">
            {!exiting && <button type="button" onClick={onConfirmSaveAndClose} className={PRIMARY}>{t('editor.save_and_close')}</button>}
            <button type="button" onClick={onCancelUnsaved} className={SECONDARY}>{t('editor.keep_editing')}</button>
            <button type="button" onClick={onConfirmCloseWithoutSaving} className="min-h-11 rounded-2xl px-4 text-sm font-bold text-red-600 hover:bg-red-50 dark:text-red-300 dark:hover:bg-red-500/10">{t(exiting ? 'editor.exit_editor' : 'editor.close_without_saving')}</button>
          </div>
        )}
      >
        {exiting && <p className="text-sm text-gray-600 dark:text-gray-300">{tabs.filter((tab) => tab.isDirty).map((tab) => tab.name).join(t('ui.list_separator'))}</p>}
      </Dialog>
    </>
  )
}
