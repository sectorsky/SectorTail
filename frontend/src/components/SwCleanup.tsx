'use client'
/**
 * [F-152] 過去ビルドの Service Worker / Cache Storage の確実なパージ。
 *
 * 背景 (不具合⑤): 現行ソースでは SW 登録コードは削除済みだが、Service
 * Worker はオリジン単位でブラウザに永続する。過去に SW が登録されていた
 * 端末 (特に LAN IP オリジン http://192.168.x.x:3000 は localhost と別
 * オリジンのため片方だけ汚染される) では、旧 SW + 旧
 * controllerchange→location.reload() コードにより永続的な再読み込み
 * ループ (=「ずっと読み込み中」) が発生し得た。
 *
 * 本コンポーネントは初回マウント時に 1 回だけ全 SW 登録を解除し、
 * Cache Storage を全削除する (実行済みフラグは localStorage に保持)。
 * HTTPS 必須の SW を「使う」のではなく「捨てる」ことで、HTTP の LAN IP
 * アクセスでも安定動作させる方針 (不具合⑤の別アプローチ多層防御の一環)。
 */
import { useEffect } from 'react'

const PURGE_FLAG = 'sector-tail-sw-purged'
const PURGE_VERSION = 'v1'

export default function SwCleanup() {
  useEffect(() => {
    if (typeof navigator === 'undefined' || !('serviceWorker' in navigator)) return
    try {
      if (localStorage.getItem(PURGE_FLAG) === PURGE_VERSION) return
    } catch { /* noop */ }
    ;(async () => {
      try {
        const regs = await navigator.serviceWorker.getRegistrations()
        await Promise.all(regs.map((r) => r.unregister()))
        if (typeof caches !== 'undefined') {
          const keys = await caches.keys()
          await Promise.all(keys.map((k) => caches.delete(k)))
        }
        localStorage.setItem(PURGE_FLAG, PURGE_VERSION)
      } catch { /* noop */ }
    })()
  }, [])
  return null
}
