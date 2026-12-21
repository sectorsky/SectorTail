// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing caret-exact placeholder insertion across registered Discord message inputs.
 * JA: 登録済み Discord メッセージ入力欄に対してカーソル位置へ正確にプレースホルダーを挿入するカスタムフック。
 */

import { useCallback, useRef, useState } from 'react'

import { insertTextAtCaret } from '@/lib/discordHelpers'

export type DiscordInputElement = HTMLInputElement | HTMLTextAreaElement

export function useDiscordFieldInsertion(defaultFieldKey = 'content') {
  const [activeFieldKey, setActiveFieldKey] = useState<string>(defaultFieldKey)
  const inputsRef = useRef<Map<string, DiscordInputElement>>(new Map())

  const registerInput = useCallback(
    (fieldKey: string) => (el: DiscordInputElement | null) => {
      if (el) {
        inputsRef.current.set(fieldKey, el)
      } else {
        inputsRef.current.delete(fieldKey)
      }
    },
    [],
  )

  const handleFocusField = useCallback((fieldKey: string, el?: DiscordInputElement | null) => {
    setActiveFieldKey(fieldKey)
    if (el) {
      inputsRef.current.set(fieldKey, el)
    }
  }, [])

  const insertToken = useCallback(
    (
      token: string,
      getCurrentValue: (fieldKey: string) => string,
      setFieldValue: (fieldKey: string, nextValue: string) => void,
      fallbackKey?: string,
    ) => {
      const targetKey = inputsRef.current.has(activeFieldKey)
        ? activeFieldKey
        : fallbackKey ?? defaultFieldKey
      const el = inputsRef.current.get(targetKey) ?? null
      const { nextValue, nextCursor } = insertTextAtCaret(el, getCurrentValue(targetKey), token)
      setFieldValue(targetKey, nextValue)
      setActiveFieldKey(targetKey)

      if (el && typeof window !== 'undefined' && typeof window.requestAnimationFrame === 'function') {
        window.requestAnimationFrame(() => {
          try {
            el.focus()
            if (typeof el.setSelectionRange === 'function') {
              el.setSelectionRange(nextCursor, nextCursor)
            }
          } catch {
            // EN: Ignore focus errors on non-selectable or unmounted inputs.
            // JA: 非選択型・アンマウント済み入力要素でのフォーカス例外は無視する。
          }
        })
      }
    },
    [activeFieldKey, defaultFieldKey],
  )

  return {
    activeFieldKey,
    setActiveFieldKey,
    registerInput,
    handleFocusField,
    insertToken,
  }
}
