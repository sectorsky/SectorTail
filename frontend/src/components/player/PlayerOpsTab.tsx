'use client'

/**
 * EN: Operator management tab displaying configured Java/Bedrock OPs with grant and revoke controls.
 * JA: Java / Bedrock の OP 設定一覧を表示し、OP 付与および解除操作を提供する管理タブコンポーネント。
 */

import { useState } from 'react'
import { Crown } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

export interface OpEntry {
  name?: string
  uuid?: string
  xuid?: string
  level?: number
  permission?: string
}

interface PlayerOpsTabProps {
  /** EN: Operator list retrieved from /api/players/{serverId}/ops. / JA: API から取得した OP 一覧。 */
  ops: OpEntry[]
  /** EN: Whether the current user holds server.player.op permission. / JA: OP 操作権限を保持しているか。 */
  canOp: boolean
  /** EN: Handler to grant OP privilege to a named player. / JA: 指定プレイヤーへ OP 権限を付与するコールバック。 */
  onGrantOp: (playerName: string) => Promise<void>
  /** EN: Handler to revoke OP privilege from an operator entry. / JA: 指定プレイヤーから OP 権限を解除するコールバック。 */
  onRevokeOp: (playerName: string) => Promise<void>
}

/**
 * EN: Render the server operator list and offline/online OP grant and revoke actions.
 * JA: サーバーの OP 権限保持者一覧と、OP 付与・解除ボタンを描画する。
 */
export default function PlayerOpsTab({ ops, canOp, onGrantOp, onRevokeOp }: PlayerOpsTabProps) {
  const { t } = useI18n()
  const [opInput, setOpInput] = useState('')

  const handleSubmit = async () => {
    const target = opInput.trim()
    if (!target) return
    await onGrantOp(target)
    setOpInput('')
  }

  return (
    <div>
      {/* EN: Render the OP grant form only when the user has server.player.op permission. / JA: OP 権限保持時のみ追加フォームを表示する。 */}
      {canOp && (
        <div className="flex flex-col sm:flex-row gap-2 mb-4">
          <input
            value={opInput}
            onChange={(e) => setOpInput(e.target.value)}
            placeholder={t('players.player_placeholder')}
            className="flex-1 px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none min-w-0"
          />
          <button
            type="button"
            disabled={!opInput.trim()}
            onClick={handleSubmit}
            className={`btn-puffy px-4! py-2.5! rounded-xl! text-gray-700! dark:text-white! font-bold text-sm whitespace-nowrap shrink-0 transition ${
              !opInput.trim() ? 'opacity-50 cursor-not-allowed' : ''
            }`}
          >
            {t('players.grant_op')}
          </button>
        </div>
      )}

      {ops.length === 0 ? (
        <div className="text-center py-8 text-gray-400 dark:text-gray-500">
          <Crown size={36} className="mx-auto mb-2 opacity-30" />
          <p>{t('players.ops_empty')}</p>
        </div>
      ) : (
        <div className="space-y-2">
          {ops.map((entry, idx) => {
            const targetName = entry.name || entry.xuid || entry.uuid || ''
            return (
              <div
                key={`${entry.uuid || entry.xuid || entry.name || idx}`}
                className="flex items-center justify-between gap-2 px-4 py-3 bg-pastel-blue/10 dark:bg-dream-surface rounded-xl border border-pastel-blue/25 dark:border-dream-border/50 shadow-sm"
              >
                <div className="min-w-0 flex-1 space-y-0.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-bold text-gray-700 dark:text-white break-words min-w-0">
                      {targetName}
                    </span>
                    {typeof entry.level === 'number' && (
                      <span className="text-[10px] font-bold px-1.5 py-0.5 rounded-full bg-pastel-purple/30 dark:bg-dream-neon-purple/20 text-purple-700 dark:text-dream-neon-purple">
                        Lv.{entry.level}
                      </span>
                    )}
                  </div>
                  {(entry.uuid || entry.xuid) && (
                    <p className="text-[11px] font-mono text-gray-400 dark:text-gray-400 break-all">
                      {entry.xuid ? `XUID: ${entry.xuid}` : entry.uuid}
                    </p>
                  )}
                </div>
                {canOp && targetName && (
                  <button
                    type="button"
                    onClick={() => onRevokeOp(targetName)}
                    className="text-xs px-3 py-1.5 rounded-xl bg-red-100 dark:bg-red-900/40 text-red-700 dark:text-red-300 font-bold hover:bg-red-200 dark:hover:bg-red-900/60 whitespace-nowrap shrink-0 shadow-sm transition"
                  >
                    {t('players.deop')}
                  </button>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
