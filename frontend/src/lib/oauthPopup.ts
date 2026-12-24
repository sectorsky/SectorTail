// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Receives the authorization code from the sign-in window of a cloud storage service.
 * JA: クラウドの保存先のログイン画面から、認可コードを受け取る。
 */

/** EN: Same key as the oauth/callback page. JA: oauth/callback の画面と共有するキー。 */
const BRIDGE_KEY = 'sector-tail:oauth-result-bridge'
const RESULT_LIFETIME_MS = 5 * 60 * 1000

interface OAuthMessage {
  source?: string
  type?: string
  code?: string
  state?: string
  error?: string
  error_description?: string
  ts?: number
}

export function waitForOAuthCode(expectedState: string, popup: Window, timeoutMs = RESULT_LIFETIME_MS): Promise<{ code: string; state: string }> {
  return new Promise((resolve, reject) => {
    let settled = false
    const settle = (finish: () => void) => {
      if (settled) return
      settled = true
      window.removeEventListener('message', onMessage)
      window.removeEventListener('storage', onStorage)
      window.clearInterval(popupTimer)
      window.clearInterval(bridgeTimer)
      window.clearTimeout(timeoutTimer)
      finish()
    }
    const accept = (data: OAuthMessage) => {
      if (data.type === 'error') {
        settle(() => reject(new Error(data.error_description || data.error || 'OAuth failed')))
        return
      }
      if (typeof data.code !== 'string' || !data.code || (expectedState && data.state !== expectedState)) return
      const { code, state } = data
      settle(() => resolve({ code, state: state || expectedState }))
    }
    const onMessage = (event: MessageEvent) => {
      if (event.origin !== window.location.origin || event.data?.source !== 'sector-tail-oauth') return
      accept(event.data)
    }
    // EN: The callback page also leaves the result in localStorage, for browsers that cut the link between the windows.
    // JA: ウィンドウ間のつながりを切るブラウザもあるため、コールバック画面は結果を localStorage にも残す。
    const readBridge = () => {
      try {
        const data: OAuthMessage | null = JSON.parse(window.localStorage.getItem(BRIDGE_KEY) || 'null')
        if (data?.source !== 'sector-tail-oauth') return
        if (data.ts && Date.now() - data.ts > RESULT_LIFETIME_MS) {
          window.localStorage.removeItem(BRIDGE_KEY)
          return
        }
        if (expectedState && data.state !== expectedState) return
        window.localStorage.removeItem(BRIDGE_KEY)
        accept(data)
      } catch {
        /* EN: Unreadable storage only disables this fallback. JA: 読めない場合は、この予備の経路だけを使わない。 */
      }
    }
    const onStorage = (event: StorageEvent) => { if (event.key === BRIDGE_KEY) readBridge() }
    const popupTimer = window.setInterval(() => {
      if (!popup.closed) return
      readBridge()
      settle(() => reject(new Error('popup closed')))
    }, 700)
    const bridgeTimer = window.setInterval(readBridge, 1000)
    const timeoutTimer = window.setTimeout(() => settle(() => reject(new Error('timeout'))), timeoutMs)
    window.addEventListener('message', onMessage)
    window.addEventListener('storage', onStorage)
    readBridge()
  })
}
