'use client'

/**
 * EN: Privacy policy and consent management modal configuring player analytics data collection.
 * JA: プレイヤー分析データの収集方針およびプライバシー同意状態を管理するモーダルダイアログ。
 */

import { useState, useEffect } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { ShieldCheck, Lock, Clock, RefreshCw, X } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  open: boolean
  onClose: () => void
  currentEnabled: boolean
  retentionDays: number
  onSave: (enabled: boolean) => Promise<void>
}

export default function PrivacyConsentModal({
  open,
  onClose,
  currentEnabled,
  retentionDays,
  onSave,
}: Props) {
  const { t } = useI18n()
  const [agreed, setAgreed] = useState(currentEnabled)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (open) {
      setAgreed(currentEnabled)
    }
  }, [open, currentEnabled])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (saving) return
    setSaving(true)
    try {
      await onSave(agreed)
      onClose()
    } finally {
      setSaving(false)
    }
  }

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 z-[10000] flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm"
          onClick={(e) => e.target === e.currentTarget && onClose()}
        >
          <motion.div
            initial={{ scale: 0.95, opacity: 0, y: 15 }}
            animate={{ scale: 1, opacity: 1, y: 0 }}
            exit={{ scale: 0.95, opacity: 0, y: 15 }}
            transition={{ type: 'spring', damping: 26, stiffness: 320 }}
            className="card-puffy w-full max-w-lg p-6 max-h-[90vh] overflow-y-auto"
            role="dialog"
            aria-modal="true"
            aria-labelledby="privacy-consent-title"
          >
            <div className="mb-4 flex items-start justify-between">
              <div className="flex items-center gap-2.5">
                <div className="rounded-xl bg-pastel-blue/30 dark:bg-dream-surface p-2 text-pastel-purple dark:text-dream-neon-purple">
                  <ShieldCheck size={22} />
                </div>
                <h3 id="privacy-consent-title" className="font-black text-gray-800 dark:text-white text-base sm:text-lg">
                  {t('analytics.pu_consent_modal_title')}
                </h3>
              </div>
              <button
                type="button"
                onClick={onClose}
                className="rounded-xl p-1.5 text-gray-400 hover:bg-pastel-blue/20 dark:hover:bg-dream-bg transition-colors"
                aria-label={t('common.cancel')}
              >
                <X size={18} />
              </button>
            </div>

            <p className="mb-5 text-xs sm:text-sm text-gray-600 dark:text-gray-300 leading-relaxed font-semibold">
              {t('analytics.pu_unconsented_desc')}
            </p>

            {/* 3つの保証ポイント */}
            <div className="space-y-3 mb-6">
              <div className="rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-white/60 dark:bg-dream-surface/60 p-3.5 flex gap-3 items-start shadow-sm">
                <Lock size={18} className="text-pastel-purple dark:text-dream-neon-purple shrink-0 mt-0.5" />
                <div>
                  <h4 className="text-xs font-black text-gray-800 dark:text-white">
                    {t('analytics.pu_consent_point1_title')}
                  </h4>
                  <p className="text-[11px] text-gray-500 dark:text-gray-400 mt-0.5 font-medium leading-normal">
                    {t('analytics.pu_consent_point1_desc')}
                  </p>
                </div>
              </div>

              <div className="rounded-2xl border border-pastel-pink/30 dark:border-dream-border bg-white/60 dark:bg-dream-surface/60 p-3.5 flex gap-3 items-start shadow-sm">
                <Clock size={18} className="text-pastel-pink dark:text-dream-neon-pink shrink-0 mt-0.5" />
                <div>
                  <h4 className="text-xs font-black text-gray-800 dark:text-white">
                    {t('analytics.pu_consent_point2_title')}
                  </h4>
                  <p className="text-[11px] text-gray-500 dark:text-gray-400 mt-0.5 font-medium leading-normal">
                    {t('analytics.pu_consent_point2_desc', { days: retentionDays })}
                  </p>
                </div>
              </div>

              <div className="rounded-2xl border border-pastel-green/30 dark:border-dream-border bg-white/60 dark:bg-dream-surface/60 p-3.5 flex gap-3 items-start shadow-sm">
                <RefreshCw size={18} className="text-pastel-green dark:text-dream-neon-green shrink-0 mt-0.5" />
                <div>
                  <h4 className="text-xs font-black text-gray-800 dark:text-white">
                    {t('analytics.pu_consent_point3_title')}
                  </h4>
                  <p className="text-[11px] text-gray-500 dark:text-gray-400 mt-0.5 font-medium leading-normal">
                    {t('analytics.pu_consent_point3_desc')}
                  </p>
                </div>
              </div>
            </div>

            <form onSubmit={handleSubmit} className="space-y-5">
              {/* 同意トグルスイッチ */}
              <div
                onClick={() => setAgreed(!agreed)}
                className="flex items-center justify-between p-3.5 rounded-2xl bg-pastel-blue/20 dark:bg-dream-surface border border-pastel-blue/40 dark:border-dream-border cursor-pointer select-none transition-colors"
              >
                <span className="text-xs sm:text-sm font-bold text-gray-700 dark:text-white pr-3">
                  {t('analytics.pu_consent_toggle_label')}
                </span>
                <button
                  type="button"
                  role="switch"
                  aria-checked={agreed}
                  onClick={(e) => {
                    e.stopPropagation()
                    setAgreed(!agreed)
                  }}
                  className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none ${
                    agreed ? 'bg-pastel-purple dark:bg-dream-neon-purple' : 'bg-gray-300 dark:bg-dream-border'
                  }`}
                >
                  <span
                    aria-hidden="true"
                    className={`pointer-events-none inline-block h-5 w-5 transform rounded-full bg-white shadow-md ring-0 transition duration-200 ease-in-out ${
                      agreed ? 'translate-x-5' : 'translate-x-0'
                    }`}
                  />
                </button>
              </div>

              {/* ボタン列 */}
              <div className="flex gap-3 justify-end pt-2">
                <button
                  type="button"
                  onClick={onClose}
                  disabled={saving}
                  className="px-4 py-2 rounded-xl text-xs sm:text-sm font-bold bg-white dark:bg-dream-surface text-gray-600 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-dream-bg transition-colors disabled:opacity-50"
                >
                  {t('common.cancel')}
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="btn-puffy-purple px-5 py-2 rounded-xl text-xs sm:text-sm font-black disabled:opacity-50 cursor-pointer flex items-center gap-1.5"
                >
                  {saving ? (
                    <>
                      <span className="inline-block w-3.5 h-3.5 border-2 border-white border-t-transparent rounded-full animate-spin" />
                      <span>{t('common.saving')}</span>
                    </>
                  ) : (
                    <span>{t('common.save')}</span>
                  )}
                </button>
              </div>
            </form>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

