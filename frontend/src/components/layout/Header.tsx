'use client'
import { Moon, Sun } from 'lucide-react'
import { useState, useEffect } from 'react'

interface HeaderProps {
  title?: string
}

export default function Header({ title }: HeaderProps) {
  const [dark,    setDark]    = useState(false)
  // [Fix①] SSR/CSR のハイドレーション不整合防止。
  // SSR 時は localStorage にアクセスできないため dark の初期値は false になる。
  // mounted=true になる前にアイコンをレンダリングすると、
  // SSR(false=Moon) → CSR(true=Sun) の切り替えでちらつきが発生する。
  // → mounted 後にのみアイコンをレンダリングすることで不整合を排除する。
  const [mounted, setMounted] = useState(false)

  useEffect(() => {
    // ① SSR ↔ CSR の差分なし：アイコン描画は useEffect 後にのみ行う
    setMounted(true)
    // ② localStorage からテーマを読んで state と DOM を同期
    const saved = localStorage.getItem('theme')
    if (saved === 'dark') {
      document.documentElement.classList.add('dark')
      setDark(true)
    } else if (saved === 'light') {
      document.documentElement.classList.remove('dark')
      setDark(false)
    } else {
      // 未設定時はシステム設定に従う
      const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches
      if (prefersDark) {
        document.documentElement.classList.add('dark')
        setDark(true)
      }
    }
  }, [])

  const toggleTheme = () => {
    const next = !dark
    setDark(next)
    document.documentElement.classList.toggle('dark', next)
    localStorage.setItem('theme', next ? 'dark' : 'light')
    // Sidebar の dark state と同期するためカスタムイベントを発火
    window.dispatchEvent(new CustomEvent('theme-change', { detail: { dark: next } }))
  }

  return (
    <header className="sticky top-0 z-30 flex items-center justify-between px-4 lg:px-6 py-3 lg:py-4 bg-white/80 dark:bg-dream-surface/80 backdrop-blur-md border-b border-pastel-blue/20 dark:border-dream-border min-h-[56px]">
      {/*
        モバイル時はハンバーガーボタン(fixed top-4 left-4, 約 56px) 分だけ
        タイトルに左マージンを付与して重なりを防ぐ。
        デスクトップ (lg以上) はサイドバーが固定表示されるのでマージン不要。
      */}
      <h1 className="text-lg lg:text-xl font-black text-gray-800 dark:text-white ml-12 lg:ml-0 truncate">
        {title !== undefined && title !== '' ? title : title === undefined ? 'Sector-Tail' : ''}
      </h1>

      <div className="flex items-center gap-2 flex-shrink-0">
        {/* [Fix①] mounted 前はプレースホルダーを表示してレイアウトシフトを防ぐ */}
        {!mounted ? (
          // マウント前: ボタンと同サイズの透明プレースホルダー
          <div className="p-2.5 w-[38px] h-[38px]" aria-hidden />
        ) : (
          <button
            onClick={toggleTheme}
            className="p-2.5 rounded-xl hover:bg-pastel-blue/20 dark:hover:bg-dream-surface transition-colors"
            aria-label={dark ? 'ライトモードに切り替え' : 'ダークモードに切り替え'}
          >
            {dark
              ? <Sun  size={18} className="text-yellow-400" />
              : <Moon size={18} className="text-gray-500"   />
            }
          </button>
        )}
      </div>
    </header>
  )
}
