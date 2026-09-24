/**
 * サーバー設定画面に表示する「タグ管理」セクション。
 *
 * 機能:
 *  - 既存のユーザー定義タグを一覧表示 (削除 / 編集ボタン付き)
 *  - 新規タグの追加 (Enter / 追加ボタン)
 *  - インライン編集 (Enter で確定、Esc でキャンセル)
 *  - 自動生成タグ (server_type / status) は読み取り専用で「自動」バッジ付き
 *
 * レスポンシブ:
 *  - チップを flex-wrap + max-w-full + break-words で組み、モバイルでも横はみ出ししない。
 *  - 編集中の input は min-w-0 + w-full で枠内に収める。
 *
 * ロジックは useServerTags フックに切り出し、本ファイルは UI に専念する。
 */
'use client'
import { Check, Pencil, Plus, Tag as TagIcon, Trash2, X } from 'lucide-react'
import { useState } from 'react'

import { useI18n } from '@/contexts/I18nContext'
import { useServerTags } from './useServerTags'

interface Props {
  serverId: string
  /** 自動生成タグ (server_type / status) — 表示専用 (削除不可)。 */
  autoTags?: string[]
}

const CHIP_BASE =
  'inline-flex items-center gap-1 rounded-2xl border px-2.5 py-1 text-xs font-bold max-w-full break-words'
const CHIP_AUTO =
  'border-pastel-blue/40 bg-pastel-blue/15 text-gray-600 dark:border-dream-border dark:bg-dream-bg/60 dark:text-gray-300'
const CHIP_USER =
  'border-pastel-pink/50 bg-pastel-pink/20 text-gray-800 dark:bg-pastel-pink/30 dark:text-white'
const ICON_BTN =
  'rounded-xl p-1 text-gray-400 transition hover:bg-white/80 hover:text-gray-700 dark:hover:bg-dream-bg dark:hover:text-white'
const INPUT_CLS =
  'min-w-0 w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

export default function ServerTagManager({ serverId, autoTags = [] }: Props) {
  const { t } = useI18n()
  const { tags, loading, create, update, remove } = useServerTags(serverId)
  const [draft, setDraft] = useState('')
  const [editingId, setEditingId] = useState<string | null>(null)
  const [editingValue, setEditingValue] = useState('')

  const handleAdd = async () => {
    const v = draft.trim()
    if (!v) return
    const ok = await create(v)
    if (ok) setDraft('')
  }

  const handleStartEdit = (id: string, value: string) => {
    setEditingId(id)
    setEditingValue(value)
  }

  const handleConfirmEdit = async () => {
    if (!editingId) return
    const v = editingValue.trim()
    if (!v) {
      setEditingId(null)
      return
    }
    const ok = await update(editingId, v)
    if (ok) setEditingId(null)
  }

  const handleCancelEdit = () => {
    setEditingId(null)
    setEditingValue('')
  }

  return (
    <div className="card-puffy p-6">
      <h2 className="font-black text-gray-800 dark:text-white text-xl mb-2 flex items-center gap-2">
        <TagIcon size={20} className="text-pastel-pink" />
        {t('server_tags.title')}
      </h2>
      <p className="mb-4 text-xs text-gray-500 dark:text-gray-400 break-words">
        {t('server_tags.description')}
      </p>

      {/* 自動生成タグ */}
      {autoTags.length > 0 && (
        <div className="mb-4">
          <div className="mb-1 text-xs font-bold text-gray-500 dark:text-gray-400">
            {t('server_tags.auto_group')}
          </div>
          <div className="flex max-w-full flex-wrap gap-1.5">
            {autoTags.map((tg) => (
              <span key={`auto-${tg}`} className={`${CHIP_BASE} ${CHIP_AUTO}`}>
                <span className="break-all">{tg}</span>
                <span className="ml-1 rounded-full bg-white/70 px-1.5 py-0.5 text-[10px] font-bold text-gray-400 dark:bg-dream-bg/80 dark:text-gray-300">
                  {t('server_tags.badge_auto')}
                </span>
              </span>
            ))}
          </div>
        </div>
      )}

      {/* ユーザー定義タグ */}
      <div className="mb-3">
        <div className="mb-1 text-xs font-bold text-gray-500 dark:text-gray-400">
          {t('server_tags.user_group')}
        </div>
        {loading ? (
          <p className="text-xs text-gray-400">{t('common.loading')}</p>
        ) : tags.length === 0 ? (
          <p className="text-xs text-gray-400">{t('server_tags.empty')}</p>
        ) : (
          <div className="flex max-w-full flex-wrap gap-1.5">
            {tags.map((tg) =>
              editingId === tg.id ? (
                <div
                  key={tg.id}
                  className="flex w-full items-center gap-1 sm:w-auto"
                >
                  <input
                    autoFocus
                    value={editingValue}
                    onChange={(e) => setEditingValue(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') void handleConfirmEdit()
                      if (e.key === 'Escape') handleCancelEdit()
                    }}
                    className={`${INPUT_CLS} sm:w-48`}
                  />
                  <button
                    type="button"
                    aria-label={t('server_tags.confirm_edit')}
                    onClick={handleConfirmEdit}
                    className={ICON_BTN}
                  >
                    <Check size={14} />
                  </button>
                  <button
                    type="button"
                    aria-label={t('server_tags.cancel_edit')}
                    onClick={handleCancelEdit}
                    className={ICON_BTN}
                  >
                    <X size={14} />
                  </button>
                </div>
              ) : (
                <span key={tg.id} className={`${CHIP_BASE} ${CHIP_USER}`}>
                  <span className="break-all">{tg.name}</span>
                  <button
                    type="button"
                    aria-label={t('server_tags.edit_btn')}
                    onClick={() => handleStartEdit(tg.id, tg.name)}
                    className={ICON_BTN}
                  >
                    <Pencil size={12} />
                  </button>
                  <button
                    type="button"
                    aria-label={t('server_tags.delete_btn')}
                    onClick={() => void remove(tg.id)}
                    className={`${ICON_BTN} hover:text-red-500`}
                  >
                    <Trash2 size={12} />
                  </button>
                </span>
              ),
            )}
          </div>
        )}
      </div>

      {/* 新規追加フォーム */}
      <div className="flex flex-col gap-2 sm:flex-row">
        <input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault()
              void handleAdd()
            }
          }}
          placeholder={t('server_tags.add_placeholder')}
          className={`${INPUT_CLS} sm:flex-1`}
          maxLength={64}
        />
        <button
          type="button"
          onClick={handleAdd}
          disabled={!draft.trim()}
          className="btn-puffy flex items-center justify-center gap-1 px-4 py-2 text-sm font-bold text-gray-700 disabled:opacity-50"
        >
          <Plus size={14} /> {t('server_tags.add_btn')}
        </button>
      </div>
      <p className="mt-2 text-[11px] text-gray-400 break-words">
        {t('server_tags.hint_scheduler_link')}
      </p>
    </div>
  )
}
