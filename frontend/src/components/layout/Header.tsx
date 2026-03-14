'use client'
import { Moon, Sun, Bell } from 'lucide-react'
import { useState, useEffect } from 'react'

interface HeaderProps {
  title?: string
}

export default function Header({ title }: HeaderProps) {
  const [dark, setDark] = useState(false)

  useEffect(() => {
    const saved = localStorage.getItem('theme')
    if (saved === 'dark') {
      document.documentElement.classList.add('dark')
      setDark(true)
    }
  }, [])

  const toggleTheme = () => {
    const next = !dark
    setDark(next)
    if (next) {
      document.documentElement.classList.add('dark')
      localStorage.setItem('theme', 'dark')
    } else {
      document.documentElement.classList.remove('dark')
      localStorage.setItem('theme', 'light')
    }
  }

  return (
    <header className="sticky top-0 z-30 flex items-center justify-between px-6 py-4 bg-white/80 dark:bg-dream-surface/80 backdrop-blur-md border-b border-pastel-blue/20 dark:border-dream-border">
      <h1 className="text-xl font-black text-gray-800 dark:text-white">{title || 'Sector-Tail'}</h1>
      <div className="flex items-center gap-2">
        <button
          onClick={toggleTheme}
          className="p-2.5 rounded-xl hover:bg-pastel-blue/20 dark:hover:bg-dream-surface transition-colors"
        >
          {dark ? <Sun size={18} className="text-dream-neon-yellow" /> : <Moon size={18} className="text-gray-500" />}
        </button>
      </div>
    </header>
  )
}
