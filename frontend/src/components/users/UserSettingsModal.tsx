'use client'

/**
 * EN: Modal dialog for managing personal account settings, language preferences, and password updates.
 * JA: ユーザー自身の個人設定、表示言語設定、およびパスワード更新を行うモーダルダイアログ。
 */

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { X, Eye, EyeOff, Check, RefreshCw, ShieldCheck } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
// 国旗付きリッチ言語セレクター (全体設定画面のデザインを共通化)
import LanguageSelector from '@/components/LanguageSelector'
import { useAuth } from '@/contexts/AuthContext'
import { userApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import toast from 'react-hot-toast'

export default function UserSettingsModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t, lang, applyLang } = useI18n()
  const { user, refreshUser } = useAuth()

  // 言語設定 state
  const [selected, setSelected] = useState(user?.language_preference || lang)
  const [langBusy, setLangBusy] = useState(false)
  // パスワード変更 state
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [showCurrent, setShowCurrent] = useState(false)
  const [showNext, setShowNext] = useState(false)
  const [showConfirm, setShowConfirm] = useState(false)
  const [pwBusy, setPwBusy] = useState(false)

  // open 時に選択状態を最新のユーザー設定へリセットする (既存の意図を維持)。
  useEffect(() => {
    if (open && user) {
      setSelected(user.language_preference || lang)
      setCurrent(''); setNext(''); setConfirm('')
      setShowCurrent(false); setShowNext(false); setShowConfirm(false)
      setLangBusy(false); setPwBusy(false)
    }
  }, [open]) // eslint-disable-line react-hooks/exhaustive-deps

  if (!open || !user) return null

  // ── [③] 言語設定: 適用済み言語との差分がある時だけ「設定を適用」を表示 ──
  const appliedLang = user.language_preference || lang
  const langDirty = selected !== appliedLang

  const applyLanguage = async () => {
    if (!langDirty || langBusy) return
    setLangBusy(true)
    try {
      await userApi.updateMyLanguage(selected)
      // [①] 保存成功後は DB の確定値を再取得して AuthContext を正にする。
      //   これで AuthContext / I18nContext / DB が常に同期する。
      await refreshUser().catch(() => {})
      applyLang(selected)
      toast.success(t('settings.language_applied'))
    } catch (e) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
      // 失敗時は選択表示を現在の適用済み言語へ戻し、画面と DB を一致させる。
      setSelected(user.language_preference || lang)
    } finally {
      setLangBusy(false)
    }
  }

  // ── [③] パスワード変更: 独立した保存ボタンで確定 ──────────────────
  const pwReady = current !== '' && next !== '' && confirm !== ''
  const pwMismatch = pwReady && next !== confirm

  const savePassword = async () => {
    // 新パスワード不一致は API を呼ばずにローカルでブロック (i18n メッセージ)
    if (!pwReady || pwMismatch || pwBusy) return
    setPwBusy(true)
    try {
      await userApi.changeMyPassword({ current_password: current, new_password: next })
      toast.success(t('users.password_change_success'))
      setCurrent(''); setNext(''); setConfirm('')
      // EN: Changing own password revokes other sessions while keeping the current active session.
      // JA: パスワード変更時は現在のセッションを維持したまま他の全端末セッションを失効する。
    } catch (e) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
    } finally {
      setPwBusy(false)
    }
  }

  // ダーク/ライト両モードで他入力欄と統一したデザイン。
  //   枠色・背景色を明示指定し、`currentColor` 由来の白枠/黒枠を解消する。
  const inputCls =
    'w-full rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border ' +
    'bg-white dark:bg-dream-surface text-gray-700 dark:text-white ' +
    'px-3 py-2.5 pr-11 font-semibold focus:outline-none focus:border-pastel-blue transition-colors'

  // パスワード入力欄 + 平文表示トグル (共通レンダラ)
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
        className="absolute inset-y-0 right-0 flex items-center px-3 text-gray-400 hover:text-pastel-blue transition-colors"
      >
        {show ? <EyeOff size={18} /> : <Eye size={18} />}
      </button>
    </div>
  )

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
      <div className="card-puffy w-full max-w-md p-6">
        <div className="flex justify-between mb-5">
          <h2 className="text-xl font-black">{t('user_settings')}</h2>
          <button onClick={onClose} aria-label={t('common.cancel')}><X /></button>
        </div>

        {/* EN: Language settings section with dedicated apply button. JA: 言語設定セクション (専用「設定を適用」ボタン)。 */}
        <label className="block text-sm font-bold mb-1">{t('language.language')}</label>
        <LanguageSelector value={selected} onChange={setSelected} fullWidth />

        {/* 全体設定 (admin/settings) と同じ表示方法:
            未適用の選択がある時だけ「適用待ち」バッジ + 「設定を適用」ボタンを出す */}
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
              onClick={applyLanguage}
              disabled={langBusy}
              className="flex items-center gap-1.5 px-4 py-2 rounded-2xl btn-puffy text-gray-700 font-bold text-xs disabled:opacity-50 flex-shrink-0"
            >
              {langBusy
                ? <><RefreshCw size={11} className="animate-spin" /> {t('settings.applying_lang_btn')}</>
                : <><Check size={11} /> {t('settings.apply_lang_btn')}</>
              }
            </button>
          </div>
        )}

        {/* EN: Password change section with dedicated save button. JA: パスワード変更セクション (専用「保存」ボタン)。 */}
        <h3 className="font-black mt-6 mb-2">{t('users.password_change')}</h3>
        {renderPw(current, setCurrent, showCurrent, () => setShowCurrent(v => !v), t('users.current_password'), 'current-password', 'cur')}
        {renderPw(next, setNext, showNext, () => setShowNext(v => !v), t('users.new_password'), 'new-password', 'new')}
        {renderPw(confirm, setConfirm, showConfirm, () => setShowConfirm(v => !v), t('users.new_password_confirm'), 'new-password', 'conf')}

        {pwMismatch && (
          <p className="text-xs font-bold text-red-500 mb-3">{t('users.password_mismatch')}</p>
        )}

        <button
          type="button"
          disabled={pwBusy || !pwReady || pwMismatch}
          onClick={savePassword}
          className="btn-puffy w-full py-3 font-black disabled:opacity-50"
        >
          {pwBusy ? t('common.saving') : t('common.save')}
        </button>

        <div className="mt-5 pt-4 border-t border-pastel-blue/20 dark:border-dream-border">
          <Link
            href="/security"
            onClick={onClose}
            className="flex w-full items-center justify-center gap-2 rounded-2xl border-2 border-pastel-blue/40 px-4 py-2.5 text-sm font-bold text-gray-700 hover:bg-pastel-blue/15 dark:border-dream-border dark:text-gray-200 dark:hover:bg-dream-surface"
          >
            <ShieldCheck size={16} className="text-pastel-pink" />
            {t('security.manage_mfa_and_sessions')}
          </Link>
        </div>
      </div>
    </div>
  )
}
