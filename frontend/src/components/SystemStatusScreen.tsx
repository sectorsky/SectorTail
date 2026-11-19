'use client'

/**
 * EN: Unified Yumekawa pastel status screen for startup health checks and server-offline / 502 recovery.
 * JA: 起動時ヘルスチェック待機中およびサーバー停止 (502 等) 時に共通利用するパステル調ステータス画面。
 */

import { motion } from 'framer-motion'
import { RefreshCw, ShieldCheck } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { appInfo } from '@/lib/appInfo'
import { YumekawaBadge, YumekawaIcon } from '@/components/icons/YumekawaIcon'
import { PuffySpinnerVisual } from '@/components/LoadingSpinner'
import ThemeToggle from '@/components/ThemeToggle'
import LanguageSelector from '@/components/LanguageSelector'

export type SystemStatusMode = 'starting' | 'offline'

/**
 * EN: Props accepted by the SystemStatusScreen component.
 * JA: SystemStatusScreen コンポーネントが受け取るプロパティ定義。
 */
export interface SystemStatusScreenProps {
  /** EN: Display variant distinguishing startup checks from offline/gateway errors. JA: 起動中待機かオフライン復旧かの表示種別。 */
  mode: SystemStatusMode
  /** EN: Backend or supervisor lifecycle phase key. JA: バックエンドまたはスーパーバイザーの現在フェーズキー。 */
  phase?: string
  /** EN: Optional diagnostic status text (e.g. HTTP 502 or error code). JA: 補助的なステータス/エラー表示文字列。 */
  diagnostic?: string
  /** EN: Number of health probes attempted during the current wait session. JA: 待機中の自動ヘルスチェック試行回数。 */
  retryCount?: number
  /** EN: Total elapsed seconds while waiting on recovery. JA: 現在の待機・復旧経過秒数。 */
  elapsedSec?: number
  /** EN: True while a manual or scheduled health probe is actively running. JA: 現在ヘルスチェック通信を実行中かどうか。 */
  checking?: boolean
  /** EN: Callback invoked when the user clicks manual reconnect / recheck. JA: 手動再接続・再確認ボタン押下時に呼ばれるコールバック。 */
  onRetryNow: () => void
}

const KNOWN_PHASES = new Set([
  'starting',
  'db_init',
  'seeding',
  'services_init',
  'shutting_down',
  'building_frontend',
  'rebuilding_frontend',
  'restarting',
  'rolling_back',
])

/**
 * EN: Render the pastel startup waiting or offline recovery overlay with auto-poll and manual action controls.
 * JA: 自動復帰ポーリング状況と手動再試行ボタンを備えた起動中/オフライン専用画面を描画します。
 */
export default function SystemStatusScreen({
  mode,
  phase = 'starting',
  diagnostic,
  retryCount = 0,
  elapsedSec = 0,
  checking = false,
  onRetryNow,
}: SystemStatusScreenProps) {
  const { t } = useI18n()
  const isStarting = mode === 'starting'

  const phaseKey = KNOWN_PHASES.has(phase)
    ? `system_status.phase_${phase}`
    : 'system_status.phase_starting'

  const badgeText = isStarting
    ? t('system_status.starting_badge')
    : t('system_status.offline_badge')
  const titleText = isStarting
    ? t('system_status.starting_title')
    : t('system_status.offline_title')
  const descText = isStarting
    ? t('system_status.starting_desc')
    : t('system_status.offline_desc')
  const buttonText = isStarting
    ? t('system_status.check_now_btn')
    : t('system_status.retry_now_btn')

  return (
    <div
      role="status"
      aria-live="polite"
      className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark relative overflow-hidden p-4 select-none"
    >
      {/* EN: Theme and language controls positioned cleanly in the top corner.
          JA: 右上に配置するテーマ切り替え・言語切り替えコントロール。 */}
      <div className="absolute right-4 top-4 z-20 flex items-center gap-2">
        <ThemeToggle />
        <LanguageSelector />
      </div>

      {/* EN: Soft ambient pastel blurs matching login and splash aesthetic.
          JA: ログイン画面やスプラッシュと調和するパステルグロー背景装飾。 */}
      <div className="absolute top-16 left-12 w-64 h-64 bg-pastel-pink/35 dark:bg-dream-neon-pink/15 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute bottom-16 right-12 w-72 h-72 bg-pastel-blue/35 dark:bg-dream-neon-blue/15 rounded-full blur-3xl pointer-events-none" />

      <motion.div
        initial={{ opacity: 0, scale: 0.95, y: 18 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        transition={{ type: 'spring', damping: 26, stiffness: 300 }}
        className="relative z-10 w-full max-w-lg"
      >
        <div className="card-puffy p-8 sm:p-10 text-center">
          <div className="flex items-center justify-center gap-4 mb-5">
            <YumekawaBadge tone={isStarting ? 'blue' : 'pink'} className="p-3.5 rounded-2xl">
              <YumekawaIcon
                name={isStarting ? 'rocket' : 'antenna'}
                tone={isStarting ? 'blue' : 'pink'}
                size={32}
              />
            </YumekawaBadge>
            {(isStarting || checking) && <PuffySpinnerVisual sizeClass="w-11 h-11" />}
          </div>

          <span
            className={[
              'inline-flex items-center gap-1.5 px-3.5 py-1 rounded-full text-xs font-black border mb-3',
              isStarting
                ? 'bg-pastel-blue/25 border-pastel-blue/50 text-blue-700 dark:bg-dream-neon-blue/15 dark:border-dream-neon-blue/40 dark:text-dream-neon-blue'
                : 'bg-pastel-pink/25 border-pastel-pink/50 text-pink-700 dark:bg-dream-neon-pink/15 dark:border-dream-neon-pink/40 dark:text-dream-neon-pink',
            ].join(' ')}
          >
            <YumekawaIcon name={isStarting ? 'sparkle' : 'warning'} tone={isStarting ? 'blue' : 'pink'} size={14} />
            {badgeText} ({appInfo.name} v{appInfo.version})
          </span>

          <h1 className="text-2xl sm:text-3xl font-black text-gray-800 dark:text-white mb-2.5">
            {titleText}
          </h1>
          <p className="text-sm font-semibold text-gray-600 dark:text-gray-300 leading-relaxed mb-6">
            {descText}
          </p>

          {/* EN: Live health status details card showing phase, elapsed seconds, and retry count.
              JA: 現在の起動フェーズ、経過時間、再確認回数を表示する診断ステータスカード。 */}
          <div className="rounded-2xl border border-pastel-blue/40 bg-white/75 dark:border-dream-border dark:bg-dream-surface/75 p-4 text-left space-y-2 mb-5">
            <div className="flex items-center justify-between gap-2 text-xs font-bold text-gray-700 dark:text-gray-200">
              <span className="flex items-center gap-1.5">
                <span>
                  {checking
                    ? t('system_status.checking_now')
                    : isStarting
                      ? t(phaseKey)
                      : t('system_status.auto_polling')}
                </span>
                <span className="inline-flex text-pastel-pink font-black" aria-hidden="true">
                  <span className="loading-dot loading-dot--1">.</span>
                  <span className="loading-dot loading-dot--2">.</span>
                  <span className="loading-dot loading-dot--3">.</span>
                </span>
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] font-semibold text-gray-500 dark:text-gray-400">
              {diagnostic && (
                <span>
                  {t('system_status.diagnostic_label')}: <code className="font-mono">{diagnostic}</code>
                </span>
              )}
              {elapsedSec > 0 && (
                <span>{t('system_status.elapsed_label', { seconds: elapsedSec })}</span>
              )}
              {retryCount > 0 && (
                <span>{t('system_status.retry_counter', { count: retryCount })}</span>
              )}
            </div>
          </div>

          <div className="flex items-center justify-center gap-1.5 text-xs font-semibold text-gray-500 dark:text-gray-400 mb-6">
            <ShieldCheck size={14} className="text-emerald-500 dark:text-dream-neon-green flex-shrink-0" />
            <span>{t('system_status.session_preserved_hint')}</span>
          </div>

          <motion.button
            type="button"
            disabled={checking}
            whileHover={{ scale: checking ? 1 : 1.02 }}
            whileTap={{ scale: checking ? 1 : 0.98 }}
            onClick={onRetryNow}
            className={[
              'w-full inline-flex items-center justify-center gap-2 py-3.5 text-base font-black text-gray-800 rounded-2xl disabled:opacity-60',
              isStarting ? 'btn-puffy' : 'btn-puffy btn-puffy-pink',
            ].join(' ')}
          >
            <RefreshCw size={17} className={checking ? 'animate-spin' : ''} />
            <span>{buttonText}</span>
          </motion.button>
        </div>
      </motion.div>
    </div>
  )
}
