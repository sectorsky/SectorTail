'use client'
/**
 * 保存先種別ごとのフォームコンポーネント群。
 *
 * それぞれの保存先で要求される入力が大きく異なるため、
 * 1 つの巨大フォームに詰め込まず、保存先種別ごとに分割している。
 *
 * 外部公開コンポーネント:
 *   LocalForm, S3Form, GoogleDriveForm, OneDriveForm, DropboxForm,
 *   FtpForm, FtpsForm, SftpForm, SmbForm
 *
 * 全フォームは同じ Props を受け取る:
 *   credentials  : 現在の認証情報 (UI state)
 *   onCredentialsChange: パッチ適用コールバック
 *   remotePath   : 現在の保存先ルート (表示用途、書き換えはフォルダピッカー経由が基本)
 *   onRootBrowseRequest?: フォームからフォルダピッカーを開くためのフック
 *   authState?  : 認証状態 (未設定 / 設定済み / 認証済み / 期限切れ / エラー)
 *   authHint?   : 認証状態に対するヒントテキスト
 *   onStartOAuth?   : OAuth ログインを開始する
 *   onRefreshOAuth? : refresh_token で再取得する
 *   onTestConnection?: 接続確認を実行する
 *
 * 修正: 各フォームの下部に `<DestinationAuthFooter>` を差し込み、
 *       保存先ごとの認証状態をラベル + 色 + 次アクションヒントで可視化する。
 */
import {
  Folder,
  KeyRound,
  Lock,
  RefreshCw,
  Server,
  Shield,
  Wifi,
} from 'lucide-react'
import AuthStateBadge from '@/components/backup/destination/AuthStateBadge'
import { BackupDestinationAuthState, BackupStorageType } from '@/types'
import { isOAuthType, nextActionHint } from '@/lib/authState'

export const INPUT =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-pink/60 dark:border-dream-border dark:bg-dream-bg dark:text-white'

export interface FormProps {
  credentials: Record<string, any>
  onCredentialsChange: (patch: Record<string, any>) => void
  remotePath: string
  onRemotePathChange?: (path: string) => void
  onRootBrowseRequest?: () => void

  /** 修正: 認証状態とヒント、操作フックを共通 Props として追加 */
  authState?: BackupDestinationAuthState
  authHint?: string
  onStartOAuth?: () => void
  onRefreshOAuth?: () => void
  onTestConnection?: () => void
  /** 非同期中に各種ボタンを抑止するためのフラグ */
  busy?: boolean
}

function Label({ children, hint }: { children: React.ReactNode; hint?: string }) {
  return (
    <div className="mb-1 flex items-center justify-between">
      <span className="text-xs font-bold text-gray-500">{children}</span>
      {hint ? <span className="text-[10px] text-gray-400">{hint}</span> : null}
    </div>
  )
}

function Field({
  label,
  hint,
  children,
}: {
  label: string
  hint?: string
  children: React.ReactNode
}) {
  return (
    <label className="block">
      <Label hint={hint}>{label}</Label>
      {children}
    </label>
  )
}

// ---------------------------------------------------------------------------
// 修正: 全保存先タイプ共通の「認証状態フッター」。
// フォーム下部に差し込み、現在の auth_state と、次に取るべきアクションを描画する。
// ---------------------------------------------------------------------------
function DestinationAuthFooter({
  type,
  state,
  hint,
  onStartOAuth,
  onRefreshOAuth,
  onTestConnection,
  hasRefreshToken,
  busy,
}: {
  type: BackupStorageType
  state: BackupDestinationAuthState | undefined
  hint?: string
  onStartOAuth?: () => void
  onRefreshOAuth?: () => void
  onTestConnection?: () => void
  hasRefreshToken: boolean
  busy?: boolean
}) {
  const s = state || 'not_configured'
  const tipText = hint || nextActionHint(type, s)
  const oauth = isOAuthType(type)
  return (
    <div className="space-y-2 rounded-2xl border border-dashed border-pastel-blue/40 bg-white/60 px-3 py-3 dark:border-dream-border dark:bg-dream-bg/40">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <AuthStateBadge state={s} variant="inline" hint={tipText} />
      </div>
      {(onStartOAuth || onRefreshOAuth || onTestConnection) && (
        <div className="flex flex-wrap items-center gap-2">
          {oauth && onStartOAuth && (
            <button
              type="button"
              onClick={onStartOAuth}
              disabled={busy}
              className="inline-flex items-center gap-1 rounded-2xl bg-gradient-to-r from-pastel-blue to-pastel-pink px-3 py-1.5 text-xs font-black text-gray-700 shadow-btn disabled:opacity-40"
            >
              <KeyRound size={13} />
              {s === 'authenticated' ? '再ログイン' : 'OAuth ログイン'}
            </button>
          )}
          {oauth && onRefreshOAuth && hasRefreshToken && (
            <button
              type="button"
              onClick={onRefreshOAuth}
              disabled={busy}
              className="inline-flex items-center gap-1 rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-1.5 text-xs font-black text-gray-700 disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-gray-100"
            >
              <RefreshCw size={13} />
              トークン更新
            </button>
          )}
          {!oauth && onTestConnection && (
            <button
              type="button"
              onClick={onTestConnection}
              disabled={busy}
              className="inline-flex items-center gap-1 rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-1.5 text-xs font-black text-gray-700 disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-gray-100"
            >
              <Wifi size={13} />
              接続確認
            </button>
          )}
        </div>
      )}
    </div>
  )
}

function RootPathField({
  credentials: _cred,
  remotePath,
  onRemotePathChange,
  onRootBrowseRequest,
  placeholder,
  browseDisabled,
  browseDisabledReason,
}: FormProps & {
  placeholder?: string
  browseDisabled?: boolean
  browseDisabledReason?: string
}) {
  return (
    <Field label="保存先ルート (フォルダパス / ID)" hint="フォルダ選択から指定するのを推奨">
      <div className="flex items-stretch gap-2">
        <input
          value={remotePath}
          onChange={(ev) => onRemotePathChange?.(ev.target.value)}
          className={`${INPUT} flex-1`}
          placeholder={placeholder || '/backups'}
        />
        <button
          type="button"
          onClick={onRootBrowseRequest}
          disabled={!onRootBrowseRequest || browseDisabled}
          title={browseDisabled ? browseDisabledReason || 'まだ利用できません' : 'フォルダを選択'}
          className="rounded-2xl border-2 border-pastel-blue/40 bg-pastel-blue/30 px-4 py-2.5 text-sm font-black text-gray-700 transition hover:bg-pastel-blue/50 disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-gray-100"
        >
          <Folder size={14} className="mr-1 inline" />
          フォルダ選択
        </button>
      </div>
      {browseDisabled && browseDisabledReason && (
        <p className="mt-1 text-[11px] font-semibold text-amber-600">
          {browseDisabledReason}
        </p>
      )}
    </Field>
  )
}

// ---------------------------------------------------------------------------
// Local Disk
// ---------------------------------------------------------------------------
export function LocalForm(props: FormProps) {
  const { credentials, onCredentialsChange, remotePath, onRemotePathChange, authState, authHint } = props
  return (
    <div className="space-y-3">
      <Field label="保存先パス (絶対パス)" hint="例: /srv/backups/server1">
        <input
          value={remotePath}
          onChange={(ev) => onRemotePathChange?.(ev.target.value)}
          className={INPUT}
          placeholder="/srv/backups/server1"
        />
      </Field>
      <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300">
        <input
          type="checkbox"
          checked={credentials.auto_create !== false}
          onChange={(ev) => onCredentialsChange({ auto_create: ev.target.checked })}
          className="h-4 w-4 accent-pink-500"
        />
        存在しない場合は自動的にディレクトリを作成する
      </label>
      <p className="rounded-2xl bg-pastel-yellow/40 px-4 py-3 text-xs font-semibold text-gray-600 dark:bg-dream-bg dark:text-gray-300">
        <Shield size={12} className="mr-1 inline" />
        パスに「..」を含めることはできません (トラバーサル防止)。
      </p>
      <DestinationAuthFooter
        type="local"
        state={authState}
        hint={authHint}
        onTestConnection={props.onTestConnection}
        hasRefreshToken={false}
        busy={props.busy}
      />
    </div>
  )
}

// ---------------------------------------------------------------------------
// S3 (S3 compatible)
// ---------------------------------------------------------------------------
export function S3Form(props: FormProps) {
  const { credentials, onCredentialsChange, authState, authHint } = props
  const browseDisabled = !(credentials.access_key_id && credentials.secret_access_key && credentials.bucket)
  return (
    <div className="grid gap-3 md:grid-cols-2">
      <Field label="Access Key ID">
        <input
          value={credentials.access_key_id || ''}
          onChange={(ev) => onCredentialsChange({ access_key_id: ev.target.value })}
          className={INPUT}
          placeholder="AKIA..."
        />
      </Field>
      <Field label="Secret Access Key">
        <input
          type="password"
          value={credentials.secret_access_key || ''}
          onChange={(ev) => onCredentialsChange({ secret_access_key: ev.target.value })}
          className={INPUT}
          placeholder="••••••••"
        />
      </Field>
      <Field label="Region">
        <input
          value={credentials.region || ''}
          onChange={(ev) => onCredentialsChange({ region: ev.target.value })}
          className={INPUT}
          placeholder="ap-northeast-1"
        />
      </Field>
      <Field label="Endpoint (任意 / S3互換時)">
        <input
          value={credentials.endpoint_url || ''}
          onChange={(ev) => onCredentialsChange({ endpoint_url: ev.target.value })}
          className={INPUT}
          placeholder="https://s3.example.com"
        />
      </Field>
      <Field label="Bucket">
        <input
          value={credentials.bucket || ''}
          onChange={(ev) => onCredentialsChange({ bucket: ev.target.value })}
          className={INPUT}
          placeholder="my-backup-bucket"
        />
      </Field>
      <div className="md:col-span-2">
        <RootPathField
          {...props}
          placeholder="backups/prod/"
          browseDisabled={browseDisabled}
          browseDisabledReason={browseDisabled ? 'Access Key / Secret / Bucket を先に入力してください' : undefined}
        />
      </div>
      <div className="md:col-span-2">
        <DestinationAuthFooter
          type="s3"
          state={authState}
          hint={authHint}
          onTestConnection={props.onTestConnection}
          hasRefreshToken={false}
          busy={props.busy}
        />
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// OAuth 系共通: Client ID / Secret / Access Token / Refresh Token 入力
// ---------------------------------------------------------------------------
function OAuthCommonFields({ credentials, onCredentialsChange }: FormProps) {
  return (
    <div className="grid gap-3 md:grid-cols-2">
      <Field label="Client ID">
        <input
          value={credentials.client_id || ''}
          onChange={(ev) => onCredentialsChange({ client_id: ev.target.value })}
          className={INPUT}
          placeholder="OAuth Client ID"
        />
      </Field>
      <Field label="Client Secret">
        <input
          type="password"
          value={credentials.client_secret || ''}
          onChange={(ev) => onCredentialsChange({ client_secret: ev.target.value })}
          className={INPUT}
          placeholder="••••••••"
        />
      </Field>
      <Field label="Access Token">
        <input
          type="password"
          value={credentials.access_token || ''}
          onChange={(ev) => onCredentialsChange({ access_token: ev.target.value })}
          className={INPUT}
          placeholder="OAuth で自動取得"
        />
      </Field>
      <Field label="Refresh Token">
        <input
          type="password"
          value={credentials.refresh_token || ''}
          onChange={(ev) => onCredentialsChange({ refresh_token: ev.target.value })}
          className={INPUT}
          placeholder="OAuth で自動取得"
        />
      </Field>
    </div>
  )
}

export function GoogleDriveForm(props: FormProps) {
  const { credentials, authState, authHint } = props
  const browseDisabled = !credentials.access_token
  return (
    <div className="space-y-3">
      <OAuthCommonFields {...props} />
      <Field label="Drive フォルダ ID (任意 / 手入力)">
        <input
          value={props.credentials.folder_id || ''}
          onChange={(ev) => props.onCredentialsChange({ folder_id: ev.target.value })}
          className={INPUT}
          placeholder="1AbCDefGhIjKlMnOp..."
        />
      </Field>
      <RootPathField
        {...props}
        placeholder="フォルダ選択ボタンから選んでください"
        browseDisabled={browseDisabled}
        browseDisabledReason={
          browseDisabled
            ? 'OAuth ログインが必要です。Client ID / Secret 入力後、[OAuth ログイン] を実行してください。'
            : undefined
        }
      />
      <DestinationAuthFooter
        type="google_drive"
        state={authState}
        hint={authHint}
        onStartOAuth={props.onStartOAuth}
        onRefreshOAuth={props.onRefreshOAuth}
        hasRefreshToken={!!credentials.refresh_token}
        busy={props.busy}
      />
    </div>
  )
}

export function OneDriveForm(props: FormProps) {
  const { credentials, authState, authHint } = props
  const browseDisabled = !credentials.access_token
  return (
    <div className="space-y-3">
      <OAuthCommonFields {...props} />
      <Field label="Drive アイテム ID (任意 / 手入力)">
        <input
          value={props.credentials.folder_id || ''}
          onChange={(ev) => props.onCredentialsChange({ folder_id: ev.target.value })}
          className={INPUT}
          placeholder="01ABCDEFG..."
        />
      </Field>
      <RootPathField
        {...props}
        placeholder="フォルダ選択ボタンから選んでください"
        browseDisabled={browseDisabled}
        browseDisabledReason={
          browseDisabled
            ? 'OAuth ログインが必要です。Client ID 入力後、[OAuth ログイン] を実行してください。'
            : undefined
        }
      />
      <DestinationAuthFooter
        type="onedrive"
        state={authState}
        hint={authHint}
        onStartOAuth={props.onStartOAuth}
        onRefreshOAuth={props.onRefreshOAuth}
        hasRefreshToken={!!credentials.refresh_token}
        busy={props.busy}
      />
    </div>
  )
}

export function DropboxForm(props: FormProps) {
  const { credentials, authState, authHint } = props
  const browseDisabled = !credentials.access_token
  return (
    <div className="space-y-3">
      <OAuthCommonFields {...props} />
      <RootPathField
        {...props}
        placeholder="/Backups/SectorTail"
        browseDisabled={browseDisabled}
        browseDisabledReason={
          browseDisabled
            ? 'OAuth ログインが必要です。Client ID 入力後、[OAuth ログイン] を実行してください。'
            : undefined
        }
      />
      <DestinationAuthFooter
        type="dropbox"
        state={authState}
        hint={authHint}
        onStartOAuth={props.onStartOAuth}
        onRefreshOAuth={props.onRefreshOAuth}
        hasRefreshToken={!!credentials.refresh_token}
        busy={props.busy}
      />
    </div>
  )
}

// ---------------------------------------------------------------------------
// FTP 系
// ---------------------------------------------------------------------------
function FtpCommonFields(props: FormProps & { tls?: boolean }) {
  const { credentials, onCredentialsChange, tls } = props
  return (
    <div className="grid gap-3 md:grid-cols-2">
      <Field label="ホスト">
        <input
          value={credentials.host || ''}
          onChange={(ev) => onCredentialsChange({ host: ev.target.value })}
          className={INPUT}
          placeholder="ftp.example.com"
        />
      </Field>
      <Field label="ポート" hint={tls ? 'Explicit 21 / Implicit 990' : '既定 21'}>
        <input
          type="number"
          value={credentials.port ?? (tls ? 21 : 21)}
          onChange={(ev) => onCredentialsChange({ port: Number(ev.target.value) })}
          className={INPUT}
        />
      </Field>
      <Field label="ユーザー名">
        <input
          value={credentials.username || ''}
          onChange={(ev) => onCredentialsChange({ username: ev.target.value })}
          className={INPUT}
          placeholder="user"
        />
      </Field>
      <Field label="パスワード">
        <input
          type="password"
          value={credentials.password || ''}
          onChange={(ev) => onCredentialsChange({ password: ev.target.value })}
          className={INPUT}
          placeholder="••••••••"
        />
      </Field>
      <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300 md:col-span-2">
        <input
          type="checkbox"
          checked={credentials.active_mode === true}
          onChange={(ev) => onCredentialsChange({ active_mode: ev.target.checked })}
          className="h-4 w-4 accent-pink-500"
        />
        アクティブモードで接続する (既定はパッシブ)
      </label>
    </div>
  )
}

export function FtpForm(props: FormProps) {
  const { credentials, authState, authHint } = props
  const browseDisabled = !credentials.host
  return (
    <div className="space-y-3">
      <p className="rounded-2xl bg-amber-100 px-4 py-3 text-xs font-bold text-amber-700 dark:bg-amber-500/10 dark:text-amber-200">
        <Lock size={12} className="mr-1 inline" />
        FTP は通信が暗号化されません。FTPS / SFTP の利用を推奨します。
      </p>
      <FtpCommonFields {...props} />
      <RootPathField
        {...props}
        placeholder="/backups"
        browseDisabled={browseDisabled}
        browseDisabledReason={browseDisabled ? 'ホスト/ユーザー名を先に入力してください' : undefined}
      />
      <DestinationAuthFooter
        type="ftp"
        state={authState}
        hint={authHint}
        onTestConnection={props.onTestConnection}
        hasRefreshToken={false}
        busy={props.busy}
      />
    </div>
  )
}

export function FtpsForm(props: FormProps) {
  const { credentials, onCredentialsChange, authState, authHint } = props
  const browseDisabled = !credentials.host
  return (
    <div className="space-y-3">
      <FtpCommonFields {...props} tls />
      <div className="grid gap-3 md:grid-cols-2">
        <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300">
          <input
            type="checkbox"
            checked={credentials.implicit_tls === true}
            onChange={(ev) => onCredentialsChange({ implicit_tls: ev.target.checked })}
            className="h-4 w-4 accent-pink-500"
          />
          Implicit FTPS を使う (既定: Explicit)
        </label>
        <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300">
          <input
            type="checkbox"
            checked={credentials.tls_verify !== false}
            onChange={(ev) => onCredentialsChange({ tls_verify: ev.target.checked })}
            className="h-4 w-4 accent-pink-500"
          />
          TLS 証明書を検証する
        </label>
      </div>
      <RootPathField
        {...props}
        placeholder="/backups"
        browseDisabled={browseDisabled}
        browseDisabledReason={browseDisabled ? 'ホスト/ユーザー名を先に入力してください' : undefined}
      />
      <DestinationAuthFooter
        type="ftps"
        state={authState}
        hint={authHint}
        onTestConnection={props.onTestConnection}
        hasRefreshToken={false}
        busy={props.busy}
      />
    </div>
  )
}

export function SftpForm(props: FormProps) {
  const { credentials, onCredentialsChange, authState, authHint } = props
  const authMethod = credentials.auth_method || (credentials.private_key ? 'key' : 'password')
  const browseDisabled = !credentials.host || !credentials.username
  return (
    <div className="space-y-3">
      <div className="grid gap-3 md:grid-cols-2">
        <Field label="ホスト">
          <input
            value={credentials.host || ''}
            onChange={(ev) => onCredentialsChange({ host: ev.target.value })}
            className={INPUT}
            placeholder="sftp.example.com"
          />
        </Field>
        <Field label="ポート" hint="既定 22">
          <input
            type="number"
            value={credentials.port ?? 22}
            onChange={(ev) => onCredentialsChange({ port: Number(ev.target.value) })}
            className={INPUT}
          />
        </Field>
        <Field label="ユーザー名">
          <input
            value={credentials.username || ''}
            onChange={(ev) => onCredentialsChange({ username: ev.target.value })}
            className={INPUT}
            placeholder="user"
          />
        </Field>
        <Field label="認証方式">
          <select
            value={authMethod}
            onChange={(ev) => onCredentialsChange({ auth_method: ev.target.value })}
            className={INPUT}
          >
            <option value="password">パスワード認証</option>
            <option value="key">秘密鍵認証</option>
          </select>
        </Field>
      </div>
      {authMethod === 'password' ? (
        <Field label="パスワード">
          <input
            type="password"
            value={credentials.password || ''}
            onChange={(ev) => onCredentialsChange({ password: ev.target.value })}
            className={INPUT}
            placeholder="••••••••"
          />
        </Field>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          <Field label="秘密鍵 (OpenSSH 形式)" hint="貼り付けまたはファイル選択">
            <textarea
              value={credentials.private_key || ''}
              onChange={(ev) => onCredentialsChange({ private_key: ev.target.value })}
              className={`${INPUT} h-28 font-mono`}
              placeholder={'-----BEGIN OPENSSH PRIVATE KEY-----\n...\n-----END OPENSSH PRIVATE KEY-----'}
            />
          </Field>
          <div className="space-y-3">
            <Field label="Passphrase (任意)">
              <input
                type="password"
                value={credentials.passphrase || ''}
                onChange={(ev) => onCredentialsChange({ passphrase: ev.target.value })}
                className={INPUT}
                placeholder="秘密鍵のパスフレーズ"
              />
            </Field>
            <input
              type="file"
              accept=".pem,.key,.ppk,.txt"
              onChange={(ev) => {
                const file = ev.target.files?.[0]
                if (!file) return
                file.text().then((txt) => onCredentialsChange({ private_key: txt }))
              }}
              className="text-xs"
            />
          </div>
        </div>
      )}
      <div className="grid gap-3 md:grid-cols-2">
        <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300">
          <input
            type="checkbox"
            checked={credentials.strict_host_key === true}
            onChange={(ev) => onCredentialsChange({ strict_host_key: ev.target.checked })}
            className="h-4 w-4 accent-pink-500"
          />
          known_hosts を厳格に検証する
        </label>
        <Field label="Host Key (任意)" hint="`ssh-keyscan` 出力など">
          <input
            value={credentials.host_key || ''}
            onChange={(ev) => onCredentialsChange({ host_key: ev.target.value })}
            className={INPUT}
            placeholder="sftp.example.com ssh-rsa AAAA..."
          />
        </Field>
      </div>
      <RootPathField
        {...props}
        placeholder="/home/user/backups"
        browseDisabled={browseDisabled}
        browseDisabledReason={browseDisabled ? 'ホスト/ユーザー名を先に入力してください' : undefined}
      />
      <DestinationAuthFooter
        type="sftp"
        state={authState}
        hint={authHint}
        onTestConnection={props.onTestConnection}
        hasRefreshToken={false}
        busy={props.busy}
      />
    </div>
  )
}

export function SmbForm(props: FormProps) {
  const { credentials, onCredentialsChange, authState, authHint } = props
  const browseDisabled = !(credentials.server && credentials.share)
  return (
    <div className="space-y-3">
      <div className="grid gap-3 md:grid-cols-2">
        <Field label="サーバー (ホスト)">
          <input
            value={credentials.server || ''}
            onChange={(ev) => onCredentialsChange({ server: ev.target.value })}
            className={INPUT}
            placeholder="nas.example.local"
          />
        </Field>
        <Field label="共有名 (Share)">
          <input
            value={credentials.share || ''}
            onChange={(ev) => onCredentialsChange({ share: ev.target.value })}
            className={INPUT}
            placeholder="backup"
          />
        </Field>
        <Field label="ユーザー名">
          <input
            value={credentials.username || ''}
            onChange={(ev) => onCredentialsChange({ username: ev.target.value })}
            className={INPUT}
            placeholder="WORKGROUP\\user"
          />
        </Field>
        <Field label="パスワード">
          <input
            type="password"
            value={credentials.password || ''}
            onChange={(ev) => onCredentialsChange({ password: ev.target.value })}
            className={INPUT}
            placeholder="••••••••"
          />
        </Field>
        <Field label="ポート" hint="既定 445">
          <input
            type="number"
            value={credentials.port ?? 445}
            onChange={(ev) => onCredentialsChange({ port: Number(ev.target.value) })}
            className={INPUT}
          />
        </Field>
      </div>
      <RootPathField
        {...props}
        placeholder="subfolder/server1"
        browseDisabled={browseDisabled}
        browseDisabledReason={browseDisabled ? 'サーバー/共有名を先に入力してください' : undefined}
      />
      <DestinationAuthFooter
        type="smb"
        state={authState}
        hint={authHint}
        onTestConnection={props.onTestConnection}
        hasRefreshToken={false}
        busy={props.busy}
      />
    </div>
  )
}

// ---------------------------------------------------------------------------
// Dispatcher
// ---------------------------------------------------------------------------
export function DestinationForm({ type, ...rest }: FormProps & { type: BackupStorageType }) {
  switch (type) {
    case 'local':
      return <LocalForm {...rest} />
    case 's3':
      return <S3Form {...rest} />
    case 'google_drive':
      return <GoogleDriveForm {...rest} />
    case 'onedrive':
      return <OneDriveForm {...rest} />
    case 'dropbox':
      return <DropboxForm {...rest} />
    case 'ftp':
      return <FtpForm {...rest} />
    case 'ftps':
      return <FtpsForm {...rest} />
    case 'sftp':
      return <SftpForm {...rest} />
    case 'smb':
    case 'cifs':
      return <SmbForm {...rest} />
    default:
      return (
        <div className="rounded-2xl bg-red-50 px-4 py-3 text-sm font-bold text-red-600 dark:bg-red-500/10">
          <Server size={14} className="mr-1 inline" />
          未知の保存先種別: {type}
        </div>
      )
  }
}

/** 保存先種別の表示ラベル */
export const STORAGE_TYPE_LABELS: Record<string, string> = {
  local: 'Local Disk',
  google_drive: 'Google Drive',
  s3: 'Amazon S3 / S3 互換',
  onedrive: 'OneDrive',
  dropbox: 'Dropbox',
  ftp: 'FTP',
  ftps: 'FTPS',
  sftp: 'SFTP',
  smb: 'SMB / CIFS',
  cifs: 'SMB / CIFS',
}

export const ALL_STORAGE_TYPES: BackupStorageType[] = [
  'local',
  'google_drive',
  's3',
  'onedrive',
  'dropbox',
  'ftp',
  'ftps',
  'sftp',
  'smb',
]
