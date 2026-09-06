'use client'
/**
 * MotdPreview — Java版 MOTD の見た目表示コンポーネント
 * =====================================================
 *
 * [今回追加] (MOTD 改修: Java版リッチ MOTD 表示)
 *
 * § 記法 (色 16 色 / 装飾 bold・italic・underline・strikethrough・
 * obfuscated / reset) と改行 (最大 2 行) を反映し、
 * Minecraft のサーバーリストに近い見た目で MOTD を描画する。
 *
 * - サーバー設定画面の「MOTD 表示エリア」と、
 *   専用エディタ (MotdEditorModal) のライブプレビューの双方から使われる。
 * - 表示のみで編集機能は持たない (編集は MotdEditorModal が担当)。
 * - OS 依存の実装はなく、純粋な DOM 描画のみ
 *   (Windows / Ubuntu / Termux で同一の挙動)。
 *
 * [今回改修①] (サーバー詳細画面上部の MOTD 表示追加)
 *   - サーバー詳細画面のヘッダー内 (サーバー名直下) にも本コンポーネントを
 *     配置するため、外枠の見た目を切り替えられる ``variant`` プロパティを追加した。
 *       - ``variant='card'`` (既定): 従来通り、黒背景 + 実線枠のカード風表示。
 *                                    設定画面の MOTD 表示エリア用。
 *       - ``variant='inline'``     : 背景を薄い半透明にし、影・強い枠を削って
 *                                    ページ上部に馴染むフラット表示にする。
 *                                    詳細画面ヘッダー内で使用。
 *   - Bedrock 版のように「§ 記法を含まない単一行文字列」を渡された場合でも、
 *     parseMotdToLines 側で通常テキストとして展開されるため
 *     Java / Bedrock 双方でそのまま利用できる (呼び出し側で分岐不要)。
 */
import React, { useMemo } from 'react'
import { parseMotdToLines, MotdSegment, MOTD_MAX_LINES } from '@/lib/motd'

interface MotdPreviewProps {
  /** UI 内部表現の MOTD (§ 記法 + 実改行) */
  text: string
  /** 追加のクラス名 (外枠の調整用) */
  className?: string
  /** 空のときに表示するプレースホルダ文字列 (i18n 済み) */
  placeholder?: string
  /**
   * 表示バリアント。
   * - 'card'  : 従来のカード風 (黒背景 + 実線枠 + 内側影)。設定画面用。
   * - 'inline': ページヘッダーに馴染むフラット表示。詳細画面上部用。
   */
  variant?: 'card' | 'inline'
}

/** 1 セグメント分のスタイルを組み立てる */
function segmentStyle(seg: MotdSegment): React.CSSProperties {
  const decorations: string[] = []
  if (seg.underline) decorations.push('underline')
  if (seg.strikethrough) decorations.push('line-through')
  return {
    color: seg.color,
    fontWeight: seg.bold ? 700 : 400,
    fontStyle: seg.italic ? 'italic' : 'normal',
    textDecoration: decorations.length ? decorations.join(' ') : 'none',
  }
}

/** obfuscated (§k) 部分は Minecraft 同様にグリフを置き換えて濁す */
function obfuscateChar(ch: string): string {
  if (ch === ' ') return ' '
  return '▒'
}

export default function MotdPreview({
  text, className, placeholder, variant = 'card',
}: MotdPreviewProps) {
  const lines = useMemo(() => parseMotdToLines(text || ''), [text])
  const isEmpty = !text || text.replace(/§[0-9a-fk-or]/gi, '').trim() === ''

  // [今回改修] MOTD 背景色を UI 全体に馴染む「やや明るいスレート系」に統一。
  //   - 旧実装は light / dark ともにほぼ黒で、特にダークモードでは周囲の面より暗く浮いて見えた。
  //   - Minecraft らしい可読性 (色付き文字 / 白文字) は維持したいので、完全な明色面ではなく
  //     「黒から少し持ち上げた炭色 + 透過」の方向で調整する。
  //   - inline はヘッダー用にさらに薄く・コンパクトにし、モバイル時の縦占有を抑える。
  const wrapperCls =
    variant === 'inline'
      ? 'rounded-xl px-3 py-1.5 font-mono text-[13px] leading-5 ' +
        'bg-slate-800/85 text-white border border-slate-700/70 ' +
        'dark:bg-slate-700/45 dark:border-slate-500/35 ' +
        'whitespace-pre-wrap break-words select-text'
      : 'rounded-2xl px-4 py-3 font-mono text-sm leading-6 ' +
        'bg-slate-800/90 text-white border border-slate-700/80 ' +
        'dark:bg-slate-700/50 dark:border-slate-500/40 ' +
        'shadow-[inset_0_1px_0_rgba(255,255,255,0.06)] ' +
        'whitespace-pre-wrap break-words select-text'

  const lineCls = variant === 'inline' ? 'min-h-[1.25rem]' : 'min-h-[1.5rem]'

  return (
    <div
      className={wrapperCls + (className ? ' ' + className : '')}
      // Minecraft の MOTD 表示に倣い文字影を付けて可読性を確保
      style={{ textShadow: '1px 1px 0 rgba(0,0,0,0.75)' }}
    >
      {isEmpty ? (
        <span className="text-slate-300/75 dark:text-slate-300/65" style={{ textShadow: 'none' }}>
          {placeholder || ''}
        </span>
      ) : (
        lines.slice(0, MOTD_MAX_LINES).map((segs, li) => (
          <div key={li} className={lineCls}>
            {segs.length === 0
              ? ' '
              : segs.map((seg, si) => (
                  <span key={si} style={segmentStyle(seg)}>
                    {seg.obfuscated ? obfuscateChar(seg.char) : seg.char}
                  </span>
                ))}
          </div>
        ))
      )}
    </div>
  )
}
