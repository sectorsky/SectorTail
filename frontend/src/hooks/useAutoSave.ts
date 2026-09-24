import { useEffect, useRef } from 'react'

export function useAutoSave(
  isActive: boolean,
  content: string,
  isDirty: boolean,
  onSave: () => Promise<void>,
  delayMs: number = 3000
) {
  const timerRef = useRef<NodeJS.Timeout | null>(null)

  useEffect(() => {
    if (!isActive || !isDirty) {
      if (timerRef.current) clearTimeout(timerRef.current)
      return
    }

    if (timerRef.current) clearTimeout(timerRef.current)

    timerRef.current = setTimeout(() => {
      onSave()
    }, delayMs)

    return () => {
      if (timerRef.current) clearTimeout(timerRef.current)
    }
  },[isActive, content, isDirty, onSave, delayMs])
}