'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modal dialog for creating new Minecraft servers with purpose presets, memory tiers, EULA consent, and collapsible advanced options.
 * JA: 用途別プリセット、メモリ選択、EULA 同意、および折りたたみ詳細設定を備えたサーバー新規作成モーダルダイアログ。
 */

import { motion } from 'framer-motion'
import { ChevronDown, ChevronRight, SlidersHorizontal, X } from 'lucide-react'

import { YumekawaIcon } from '@/components/icons/YumekawaIcon'
import CreateServerBasicFields, { CreateServerPresetBar } from '@/components/server/CreateServerBasicFields'
import CreateServerAdvancedAccordions from '@/components/server/CreateServerAdvancedAccordions'
import CreateServerResourceFields from '@/components/server/CreateServerResourceFields'
import CreateServerVersionFields from '@/components/server/CreateServerVersionFields'
import ServerCategoryAppSelector from '@/components/server/ServerCategoryAppSelector'
import { useCreateServerForm } from '@/components/server/useCreateServerForm'
import { useI18n } from '@/contexts/I18nContext'

const INPUT_CLS =
  'w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border bg-white dark:bg-dream-surface text-gray-800 dark:text-white font-semibold focus:outline-none focus:border-pastel-blue text-sm shadow-sm'

interface CreateServerModalProps {
  onClose: () => void
  onCreated: () => void
}

/**
 * EN: Guided 2-tier server creation modal supporting one-click presets and full power-user customization.
 * JA: ワンクリックプリセットと上級者向け詳細設定の 2 階層構成を提供するサーバー新規作成モーダル。
 */
export default function CreateServerModal({ onClose, onCreated }: CreateServerModalProps) {
  const { t } = useI18n()
  const s = useCreateServerForm(onClose, onCreated)

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.9, y: 20 }}
        transition={{ type: 'spring', damping: 26, stiffness: 310 }}
        className="card-puffy w-full max-w-xl p-7 relative max-h-[90vh] overflow-y-auto custom-scrollbar"
      >
        <button
          type="button"
          onClick={onClose}
          aria-label={t('common.cancel')}
          className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface text-gray-500 dark:text-gray-400"
        >
          <X size={18} />
        </button>
        <h2 className="flex items-center gap-2 text-2xl font-black text-gray-800 dark:text-white mb-5">
          <YumekawaIcon name="plus" tone="blue" size={22} />
          {t('servers.create_modal_title')}
        </h2>

        <form onSubmit={s.submit} className="space-y-4">
          <CreateServerPresetBar
            activePresetId={s.activePresetId}
            isTermux={s.isTermux}
            onSelectPreset={s.handleSelectPreset}
          />

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                {t('servers.server_name')} *
              </label>
              <input
                required
                value={s.form.name}
                onChange={(e) => s.setForm({ ...s.form, name: e.target.value })}
                placeholder={t('servers.server_name_placeholder')}
                className={INPUT_CLS}
              />
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                {t('servers.display_name')}
              </label>
              <input
                value={s.form.display_name}
                onChange={(e) => s.setForm({ ...s.form, display_name: e.target.value })}
                placeholder={t('servers.display_name_placeholder')}
                className={INPUT_CLS}
              />
            </div>
          </div>

          {s.isTermux && (
            <div className="flex items-start gap-2 rounded-2xl border border-amber-300/60 bg-amber-50 px-3 py-3 text-xs font-semibold text-amber-700 dark:border-amber-700/40 dark:bg-amber-900/20 dark:text-amber-300">
              <span>!</span>
              <span>{t('servers.bedrock_not_on_termux_hint')}</span>
            </div>
          )}

          <ServerCategoryAppSelector
            value={s.form.server_type}
            onChange={s.handleServerTypeChange}
            isTermux={s.isTermux}
          />

          <CreateServerVersionFields
            serverType={s.form.server_type}
            mcVersion={s.form.mc_version}
            onChangeMcVersion={s.setMcVersion}
            verState={s.verState}
            inputClassName={INPUT_CLS}
          />

          <CreateServerBasicFields
            form={s.form}
            hostMemoryTotalMb={s.hostMemoryTotalMb}
            isBedrock={s.isBedrock}
            inputClassName={INPUT_CLS}
            onChangeMemory={(patch) => {
              s.setActivePresetId(null)
              s.setForm((curr) => ({ ...curr, ...patch }))
            }}
            onToggleEula={(accepted) => s.setForm((curr) => ({ ...curr, eula_accepted: accepted }))}
          />

          <div className="rounded-2xl border border-pastel-blue/35 dark:border-dream-border bg-white/60 dark:bg-dream-surface/40 overflow-hidden">
            <button
              type="button"
              onClick={() => s.setShowAdvanced((v) => !v)}
              className="w-full px-4 py-3 flex items-center justify-between text-xs font-black text-gray-700 dark:text-gray-200 hover:bg-pastel-blue/10 dark:hover:bg-dream-bg/40 transition-colors"
            >
              <span className="flex items-center gap-2">
                <SlidersHorizontal size={14} className="text-pastel-blue dark:text-dream-neon-blue" />
                <span>{t('servers.advanced_settings_toggle')}</span>
              </span>
              {s.showAdvanced ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
            </button>
            {s.showAdvanced && (
              <div className="p-4 pt-2 border-t border-pastel-blue/20 dark:border-dream-border/50 space-y-4">
                <CreateServerResourceFields
                  form={s.form}
                  setForm={s.setForm}
                  isBedrock={s.isBedrock}
                  isProxy={s.isProxy}
                  hideMemory
                  showMotd
                  inputClassName={INPUT_CLS}
                  existingServers={s.existingServers}
                  recommendedJava={s.recommendedJava}
                  javaManuallySelected={s.javaManuallySelected}
                  onChangeJavaVersion={s.handleJavaVersionChange}
                  onResetJavaAuto={s.handleResetJavaAuto}
                />
                <CreateServerAdvancedAccordions
                  form={s.form}
                  setForm={s.setForm}
                  isBedrock={s.isBedrock}
                  isProxy={s.isProxy}
                  inputClassName={INPUT_CLS}
                />
              </div>
            )}
          </div>

          <motion.button
            type="submit"
            disabled={
              s.loading ||
              s.verState.isAnyVersionLoading ||
              s.memoryRangeInvalid ||
              (s.needsEula && !s.form.eula_accepted)
            }
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            className="w-full btn-puffy py-3 font-black text-gray-700 disabled:opacity-50 inline-flex items-center justify-center gap-2"
          >
            {s.loading ? (
              t('common.creating')
            ) : (
              <>
                <YumekawaIcon name="rocket" tone="pink" size={16} />
                {t('servers.create_btn')}
              </>
            )}
          </motion.button>
        </form>
      </motion.div>
    </motion.div>
  )
}
