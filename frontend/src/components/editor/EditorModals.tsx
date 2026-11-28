'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Confirmation dialog group for the file editor (backup prompt, encoding conversion, and unsaved exit).
 * JA: ファイルエディタ用の確認モーダル群（バックアップ確認・文字コード変換・未保存離脱）。
 */
import { AnimatePresence } from 'framer-motion'
import { type EditorTab } from '@/hooks/useEditorState'
import BackupConfirmModal from './BackupConfirmModal'
import UnsavedConfirmModal from './UnsavedConfirmModal'
import EncodingConfirmModal from './EncodingConfirmModal'

/**
 * EN: Props for EditorModals component.
 * JA: EditorModals コンポーネントのプロパティ定義。
 */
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
  confirmTarget: string | 'exit' | null
  onConfirmSaveAndClose: () => void
  onConfirmCloseWithoutSaving: () => void
  onCancelUnsaved: () => void
}

/**
 * EN: Renders editor confirmation modals under AnimatePresence.
 * JA: エディタ各種確認ダイアログを AnimatePresence 配下で描画する。
 */
export default function EditorModals({
  tabs,
  activeTab,
  showBackupModal,
  pendingSavePath,
  onConfirmBackupAndSave,
  onSkipBackupAndSave,
  onCloseBackupModal,
  encodingTarget,
  onConfirmEncodingConvert,
  onCloseEncodingModal,
  confirmTarget,
  onConfirmSaveAndClose,
  onConfirmCloseWithoutSaving,
  onCancelUnsaved,
}: EditorModalsProps) {
  return (
    <AnimatePresence>
      {showBackupModal && pendingSavePath && (
        <BackupConfirmModal
          path={pendingSavePath}
          onConfirm={onConfirmBackupAndSave}
          onSkip={onSkipBackupAndSave}
          onClose={onCloseBackupModal}
        />
      )}

      {encodingTarget && activeTab && (
        <EncodingConfirmModal
          path={activeTab.path}
          currentEncoding={(activeTab.encoding || 'utf-8').toUpperCase()}
          currentEol={activeTab.content.includes('\r\n') ? 'CRLF' : 'LF'}
          targetEncoding={encodingTarget}
          targetEol={activeTab.content.includes('\r\n') ? 'CRLF' : 'LF'}
          onConfirm={onConfirmEncodingConvert}
          onClose={onCloseEncodingModal}
        />
      )}

      {confirmTarget && (
        <UnsavedConfirmModal
          fileName={confirmTarget === 'exit' ? null : tabs.find(tab => tab.path === confirmTarget)?.name}
          onSaveAndClose={confirmTarget === 'exit' ? undefined : onConfirmSaveAndClose}
          onCloseWithoutSaving={onConfirmCloseWithoutSaving}
          onCancel={onCancelUnsaved}
        />
      )}
    </AnimatePresence>
  )
}
