'use client'
import Link from 'next/link'
import { motion } from 'framer-motion'
import { Archive, Calendar, FolderOpen, Settings, Terminal, Users } from 'lucide-react'

import { cn } from '@/lib/utils'

interface Props {
  serverId: string
  t: (key: string, params?: Record<string, string | number>) => string
}

const LINKS = [
  { key: 'console', icon: Terminal, color: 'from-blue-400 to-cyan-400' },
  { key: 'files', icon: FolderOpen, color: 'from-yellow-400 to-orange-400' },
  { key: 'backup', icon: Archive, color: 'from-purple-400 to-pink-400' },
  { key: 'scheduler', icon: Calendar, color: 'from-yellow-400 to-amber-400' },
  { key: 'players', icon: Users, color: 'from-green-400 to-teal-400' },
  { key: 'settings', icon: Settings, color: 'from-gray-400 to-slate-400' },
]

export default function ServerQuickLinks({ serverId, t }: Props) {
  const href = (key: string) => `/servers/${serverId}/${key === 'scheduler' ? 'scheduler' : key}`
  const label = (key: string) => (key === 'scheduler' ? t('nav.scheduler') : t(`server_detail.link_${key}`))

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
      {LINKS.map(({ key, icon: Icon, color }) => (
        <Link key={key} href={href(key)}>
          <motion.div whileHover={{ y: -3, scale: 1.03 }} whileTap={{ scale: 0.97 }} className="card-puffy flex cursor-pointer flex-col items-center gap-2 p-4 text-center">
            <div className={cn('flex h-10 w-10 items-center justify-center rounded-2xl bg-gradient-to-br shadow-btn', color)}>
              <Icon size={18} className="text-white" />
            </div>
            <span className="text-xs font-black text-gray-600 dark:text-gray-300">{label(key)}</span>
          </motion.div>
        </Link>
      ))}
    </div>
  )
}
