'use client';

/**
 * EN: Custom hook tracking background task progression for modpack imports and bulk mod installations.
 * JA: Modpackインポートや一括Modインストールのバックグラウンドタスク進捗を監視するカスタムフック。
 */

import { useState, useEffect, useCallback } from 'react'
import Cookies from 'js-cookie'
import { getApiBase } from '@/lib/api'

export function useServerModTasks(serverId: string) {
  const [activeTasks, setActiveTasks] = useState<any[]>([])

  const fetchTasks = useCallback(async () => {
    if (!serverId) return
    try {
      const res = await fetch(`${getApiBase()}/api/tasks/`, {
        headers: { Authorization: `Bearer ${Cookies.get('token')}` },
      })
      if (!res.ok) return
      const data = await res.json()
      const relevant = (data.tasks || []).filter(
        (task: any) => task.server_id === serverId && task.type === 'install' && task.status === 'running'
      )
      setActiveTasks(relevant)
    } catch {}
  }, [serverId])

  useEffect(() => {
    fetchTasks()
    const interval = setInterval(fetchTasks, 2000)
    const handleTaskStarted = () => {
      fetchTasks()
      setTimeout(fetchTasks, 500)
    }
    window.addEventListener('task-started', handleTaskStarted)
    return () => {
      clearInterval(interval)
      window.removeEventListener('task-started', handleTaskStarted)
    }
  }, [fetchTasks])

  return activeTasks
}
