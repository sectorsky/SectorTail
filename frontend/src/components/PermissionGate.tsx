'use client'
/**
 * PermissionGate — [今回追加] 機能単位権限による画面表示制御コンポーネント。
 *
 * 指定された permission key を現在ユーザーが保持しない場合、
 * children の代わりに「権限なし」メッセージ (i18n: common.no_permission) を
 * 表示する。AppLayout の requiredPermission 経由で各ページに適用される。
 *
 * 注意: これは UI 上の表示制御であり、最終的な強制は
 * バックエンド API (require_permission / require_server_permission) が行う。
 */
import { ReactNode } from 'react'
import { ShieldX } from 'lucide-react'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  /** 表示に必要な permission key。未指定なら常に表示する。 */
  permission?: string
  /** true の場合、role === 'admin' の管理者のみ表示を許可する。 */
  adminOnly?: boolean
  children: ReactNode
}

export default function PermissionGate({ permission, adminOnly = false, children }: Props) {
  const { user, hasPermission } = useAuth()
  const { t } = useI18n()

  const deniedByAdmin = adminOnly && (!user || !user.is_active || user.role !== 'admin')
  const deniedByPermission = Boolean(permission && !hasPermission(permission))

  if (deniedByAdmin || deniedByPermission) {
    return (
      <div className="card-puffy flex flex-col items-center justify-center gap-3 py-16 text-center">
        <ShieldX size={40} className="text-gray-300 dark:text-gray-600" />
        <p className="text-sm font-bold text-gray-500 dark:text-gray-400">
          {t('common.no_permission')}
        </p>
      </div>
    )
  }
  return <>{children}</>
}
