'use client'
/**
 * JavaCupIcon.tsx
 *
 * [TSK-02] サイドメニュー「Java 管理」(/admin/java) 専用のオリジナル SVG アイコン。
 *
 * 従来は lucide-react の KeyRound (鍵) を流用していたが、直上の
 * 「セキュリティ設定」(/admin/security) と同一アイコンが連続し視認性が低く、
 * Java 管理であることが視覚的に伝わらなかった。
 * Oracle 公式の Java ロゴ (コーヒーカップ) は商標のため転用不可のため、
 * 「蒸気の立つカップ」をモチーフにしたオリジナルパスを自前実装した
 * (著作権・商標クリーン)。
 *
 * - lucide-react アイコンと同一シグネチャ { size?: number; className?: string }
 *   を受け取り、NavLink の <item.icon size={18} ... /> からそのまま利用可能。
 * - viewBox="0 0 24 24" / fill="none" / stroke="currentColor" / strokeWidth=2 /
 *   strokeLinecap="round" / strokeLinejoin="round" で lucide アイコン群と視覚整合。
 * - currentColor によりライト / ダーク両テーマへ自動追従する。
 * - 外部ライブラリ・画像アセットの追加は行わない (Termux 等でのビルド依存増を回避)。
 * - aria-hidden="true" を付与し装飾要素として扱う
 *   (ラベルは既存の t('nav.java') テキストが担う)。
 */
interface JavaCupIconProps {
  size?: number
  className?: string
}

export function JavaCupIcon({ size = 24, className }: JavaCupIconProps) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      {/* 蒸気 2 本（緩やかな S 字カーブ、オリジナルパス） */}
      <path d="M9 2.5c-1 1.2-1 2.3 0 3.5" />
      <path d="M13 2c-1 1.2-1 2.3 0 3.5" />
      {/* カップ本体（台形） */}
      <path d="M5 8h12v4a5 5 0 0 1-5 5h-2a5 5 0 0 1-5-5V8z" />
      {/* 取っ手 */}
      <path d="M17 9.5h1.5a2.5 2.5 0 0 1 0 5H17" />
      {/* ソーサー（受け皿） */}
      <path d="M4 20h14" />
    </svg>
  )
}

export default JavaCupIcon
