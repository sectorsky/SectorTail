'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modal dialog for managing personal account settings, language preferences, and password updates.
 * JA: ユーザー自身の個人設定、表示言語設定、およびパスワード更新を行うモーダルダイアログ。
 */

import { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { AnimatePresence, motion } from 'framer-motion'
import { X, Eye, EyeOff, Check, ShieldCheck } from 'lucide-react'
import toast from 'react-hot-toast'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import LanguageSelector from '@/components/LanguageSelector'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import { useAuth } from '@/contexts/AuthContext'
import { userApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

/**
 * EN: Render personal settings modal with unified spring animation, dirty-close protection, and language/password controls.
 * JA: 共通スプリングアニメーション・未保存破棄保護・表示言語変更およびパスワード更新を提供する個人設定モーダル。
 */
export default function UserSettingsModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t, lang, applyLang } = useI18n()
  const { user, refreshUser } = useAuth()

  const [selected, setSelected] = useState(user?.language_preference || lang)
  const [langBusy, setLangBusy] = useState(false)
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [showCurrent, setShowCurrent] = useState(false)
  const [showNext, setShowNext] = useState(false)
  const [showConfirm, setShowConfirm] = useState(false)
  const [pwBusy, setPwBusy] = useState(false)
  const [discardConfirmOpen, setDiscardConfirmOpen] = useState(false)

  useEffect(() => {
    if (!open || !user) return
    const pref = user.language_preference || lang
    const timer = window.setTimeout(() => {
      setSelected(pref)
      setCurrent('')
      setNext('')
      setConfirm('')
      setShowCurrent(false)
      setShowNext(false)
      setShowConfirm(false)
      setLangBusy(false)
      setPwBusy(false)
      setDiscardConfirmOpen(false)
    }, 0)
    return () => window.clearTimeout(timer)
  }, [open, user, lang])

  const appliedLang = (user?.language_preference || lang)
  const langDirty = Boolean(user) && selected !== appliedLang
  const pwDirty = current !== '' || next !== '' || confirm !== ''
  const isDirty = langDirty || pwDirty
  const busy = langBusy || pwBusy

  const requestClose = useCallback(() => {
    if (busy) return
    if (isDirty) {
      setDiscardConfirmOpen(true)
      return
    }
    onClose()
  }, [busy, isDirty, onClose])

  useEffect(() => {
    if (!open || discardConfirmOpen) return
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') requestClose()
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [open, discardConfirmOpen, requestClose])

  const applyLanguage = async () => {
    if (!langDirty || langBusy || !user) return
    setLangBusy(true)
    try {
      await userApi.updateMyLanguage(selected)
      await refreshUser().catch(() => {})
      applyLang(selected)
      toast.success(t('settings.language_applied'))
    } catch (e) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
      setSelected(user.language_preference || lang)
    } finally {
      setLangBusy(false)
    }
  }

  const pwReady = current !== '' && next !== '' && confirm !== ''
  const pwMismatch = pwReady && next !== confirm

  const savePassword = async () => {
    if (!pwReady || pwMismatch || pwBusy) return
    setPwBusy(true)
    try {
      await userApi.changeMyPassword({ current_password: current, new_password: next })
      await refreshUser().catch(() => {})
      toast.success(t('users.password_change_success'))
      setCurrent('')
      setNext('')
      setConfirm('')
    } catch (e) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
    } finally {
      setPwBusy(false)
    }
  }

  const inputCls =
    'w-full rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border ' +
    'bg-white dark:bg-dream-surface text-gray-700 dark:text-white ' +
    'px-3 py-2.5 pr-11 font-semibold focus:outline-none focus:border-pastel-blue dark:focus:border-dream-neon-blue transition-colors'

  const renderPw = (
    value: string,
    setter: (v: string) => void,
    show: boolean,
    toggle: () => void,
    placeholder: string,
    autoComplete: string,
    key: string,
  ) => (
    <div className="relative mb-3" key={key}>
      <input
        type={show ? 'text' : 'password'}
        placeholder={placeholder}
        value={value}
        onChange={e => setter(e.target.value)}
        autoComplete={autoComplete}
        className={inputCls}
      />
      <button
        type="button"
        onClick={toggle}
        aria-label={show ? t('users.password_hide') : t('users.password_show')}
        title={show ? t('users.password_hide') : t('users.password_show')}
        className="absolute inset-y-0 right-0 flex items-center px-3 text-gray-400 hover:text-pastel-blue dark:hover:text-dream-neon-blue transition-colors"
      >
        {show ? <EyeOff size={18} /> : <Eye size={18} />}
      </button>
    </div>
  )

  return (
    <>
      <AnimatePresence>
        {open && user && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={(e) => { if (e.target === e.currentTarget) requestClose() }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
            role="dialog"
            aria-modal="true"
            aria-labelledby="user-settings-modal-title"
          >
            <motion.div
              initial={{ scale: 0.9, y: 20, opacity: 0 }}
              animate={{ scale: 1, y: 0, opacity: 1 }}
              exit={{ scale: 0.9, y: 20, opacity: 0 }}
              transition={{ type: 'spring', damping: 26, stiffness: 310 }}
              className="card-puffy w-full max-w-md md:max-w-2xl max-h-[90vh] overflow-y-auto p-6"
            >
              <div className="flex justify-between items-center mb-5">
                <h2 id="user-settings-modal-title" className="text-xl font-black text-gray-800 dark:text-white">
                  {t('user_settings')}
                </h2>
                <button
                  type="button"
                  disabled={busy}
                  onClick={requestClose}
                  aria-label={t('common.close')}
                  className="rounded-xl p-1.5 text-gray-400 hover:bg-pastel-blue/15 hover:text-gray-600 dark:hover:bg-dream-surface dark:hover:text-gray-200 disabled:opacity-40"
                >
                  <X size={18} />
                </button>
              </div>

              <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
                {/* EN: Left column houses display language preferences and quick security link.
                    JA: 左カラムに表示言語設定および個人セキュリティページへの導線を配置。 */}
                <div className="flex flex-col justify-between gap-5">
                  <div>
                    <label className="block text-sm font-bold text-gray-700 dark:text-gray-200 mb-1">
                      {t('language.language')}
                    </label>
                    <LanguageSelector value={selected} onChange={setSelected} fullWidth />

                    {langDirty && (
                      <div className="mt-3 flex items-center justify-between gap-2 p-3 bg-pastel-pink/10 dark:bg-dream-surface rounded-2xl">
                        <p className="text-xs text-gray-500 dark:text-gray-400 flex items-center gap-2 min-w-0">
                          <span className="text-xs px-2.5 py-1 rounded-full bg-pastel-pink/25 text-pink-600 dark:text-pink-300 font-bold flex-shrink-0">
                            {t('settings.language_pending')}
                          </span>
                          <span className="font-mono font-bold text-gray-700 dark:text-white truncate">{selected}</span>
                        </p>
                        <button
                          type="button"
                          onClick={() => void applyLanguage()}
                          disabled={langBusy}
                          className="flex items-center gap-1.5 px-4 py-2 rounded-2xl btn-puffy text-gray-700 dark:text-gray-900 font-bold text-xs disabled:opacity-50 flex-shrink-0"
                        >
                          {langBusy
                            ? <><LoadingSpinner size="sm" hideText /> {t('settings.applying_lang_btn')}</>
                            : <><Check size={11} /> {t('settings.apply_lang_btn')}</>
                          }
                        </button>
                      </div>
                    )}
                  </div>

                  <div className="border-t border-pastel-blue/20 pt-4 dark:border-dream-border md:border-t-0 md:pt-0">
                    <div className="rounded-2xl border border-pastel-blue/30 bg-pastel-blue/10 p-4 dark:border-dream-border dark:bg-dream-bg/60">
                      <Link
                        href="/security"
                        onClick={() => onClose()}
                        className="flex w-full items-center justify-center gap-2 rounded-2xl border-2 border-pastel-blue/40 bg-white/90 px-4 py-2.5 text-sm font-bold text-gray-700 shadow-xs transition hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200 dark:hover:bg-dream-border/40"
                      >
                        <ShieldCheck size={16} className="text-pastel-pink shrink-0" />
                        <span>{t('security.manage_mfa_and_sessions')}</span>
                      </Link>
                    </div>
                  </div>
                </div>

                {/* EN: Right column houses personal password update controls on desktop viewports.
                    JA: 右カラムにパスワード変更フォームを配置し、PC 表示時の縦長スクロールを防止。 */}
                <div className="border-t border-pastel-blue/20 pt-5 dark:border-dream-border md:border-t-0 md:border-l md:pl-6 md:pt-0">
                  <h3 className="font-black text-gray-800 dark:text-white mb-1.5">{t('users.password_change')}</h3>
                  <p className="text-xs font-semibold text-gray-500 dark:text-gray-400 mb-3">
                    {t('users.password_rules_hint')}
                  </p>
                  {renderPw(current, setCurrent, showCurrent, () => setShowCurrent(v => !v), t('users.current_password'), 'current-password', 'cur')}
                  {renderPw(next, setNext, showNext, () => setShowNext(v => !v), t('users.new_password'), 'new-password', 'new')}
                  {renderPw(confirm, setConfirm, showConfirm, () => setShowConfirm(v => !v), t('users.new_password_confirm'), 'new-password', 'conf')}

                  {pwMismatch && (
                    <p className="text-xs font-bold text-red-500 dark:text-red-400 mb-3">{t('users.password_mismatch')}</p>
                  )}

                  <button
                    type="button"
                    disabled={pwBusy || !pwReady || pwMismatch}
                    onClick={() => void savePassword()}
                    className="btn-puffy w-full py-3 font-black text-gray-700 dark:text-gray-900 disabled:opacity-50 disabled:cursor-not-allowed inline-flex items-center justify-center gap-2"
                  >
                    {pwBusy && <LoadingSpinner size="sm" hideText />}
                    <span>{pwBusy ? t('common.saving') : t('common.save')}</span>
                  </button>
                </div>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      <ConfirmActionModal
        open={discardConfirmOpen}
        tone="warning"
        zIndexClass="z-[60]"
        title={t('common.confirm')}
        description={t('common.discard_confirm')}
        confirmLabel={t('editor.discard_and_close')}
        onCancel={() => setDiscardConfirmOpen(false)}
        onConfirm={() => {
          setDiscardConfirmOpen(false)
          onClose()
        }}
      />
    </>
  )
}
