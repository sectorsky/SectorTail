'use client'
/**
 * UserSettingsModal — ユーザー設定モーダル (言語・パスワード変更)
 *
 * 今回の改修 (①③ 関連):
 *   [① 言語変更エラー] 根本原因はバックエンド routers/users_me.py にあった。
 *     get_current_user が返す User は依存関数内部で開かれ `return` 時に閉じられた
 *     「別セッション」に属する detached オブジェクトであり、
 *     PATCH /users/me/language がハンドラ側の db セッションで
 *     commit()/refresh() しても DB に永続化されず、refresh が
 *     InvalidRequestError → HTTP 500 となっていた。フロントはその 500 を受けて
 *     「エラーが発生しました」(common.error) を表示し、言語も変わらない、
 *     という症状だった。バックエンド側で「必ずハンドラの db セッションで
 *     自分自身を再取得してから更新する」方式に修正済み (パスワード変更も同様)。
 *     フロント側は PATCH 成功後に refreshUser() で AuthContext を DB 確定値に
 *     同期し、applyLang() で表示言語へ即時反映する (この同期方式は維持)。
 *   [③ 保存ボタンの分離] 言語設定とパスワード変更で保存ボタンを分離した。
 *     ・言語: 全体設定 (admin/settings) と同じ表示方法の「設定を適用」ボタン
 *       (settings.apply_lang_btn / settings.applying_lang_btn) に変更。
 *       選択値が適用済み言語と異なる場合だけ「適用待ち」バッジ
 *       (settings.language_pending) + 適用バーを表示する UI に統一した。
 *     ・パスワード: 専用の「保存」ボタン (common.save / common.saving) を設け、
 *       3 欄すべて入力済みかつ新パスワードが一致する場合のみ有効化する。
 *     ・分離に伴い、旧実装の「言語→パスワード複合保存 + 片方失敗時の
 *       言語ロールバック」ロジックは不要になったため削除した
 *       (各操作が独立して完結し、DB・画面・表示言語が乖離しない)。
 *
 * i18n:
 *   すべての表示文言は data/lang/*.json のキー参照 (t()) で、
 *   ハードコードした日本語/英語は含めない。
 *   使用キー (ja_JP / en_US とも既存登録済み):
 *     user_settings / language.language /
 *     settings.language_pending / settings.apply_lang_btn /
 *     settings.applying_lang_btn / settings.language_applied /
 *     users.password_change / users.current_password / users.new_password /
 *     users.new_password_confirm / users.password_mismatch /
 *     users.password_show / users.password_hide / users.password_change_success /
 *     common.save / common.saving / common.cancel / common.error
 *
 * 互換性:
 *   OS 依存処理なし (Windows / Ubuntu / Termux 共通)。ブラウザ標準 API と
 *   lucide-react アイコンのみ使用。
 */
import { useEffect, useState } from 'react'
import { X, Eye, EyeOff, Check, RefreshCw } from 'lucide-react'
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
      // バックエンドの仕様上、パスワード変更後は全セッションが失効するため、
      // 以後は認証基盤 (AuthContext) 側の再ログイン導線に委ねる (既存挙動を維持)。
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

        {/* ── 🌐 言語設定セクション ([③] 専用「設定を適用」ボタン) ── */}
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

        {/* ── 🔑 パスワード変更セクション ([③] 専用「保存」ボタン) ── */}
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
      </div>
    </div>
  )
}
