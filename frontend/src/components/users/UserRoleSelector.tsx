import { Lock } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { Role } from '@/types'

interface Props {
  allRoles: Role[]
  selectedRoleIds: Set<string>
  onToggleRole: (roleId: string) => void
  loaded: boolean
  /** [今回追加] true のとき全チェックボックスを操作不可にする (admin ユーザー用)。 */
  disabled?: boolean
}

/**
 * ユーザーへ割り当てる「ロール」を選択するチェックボックス群。
 *
 * ▼ 用語整理 (過去の改修):
 *   - 旧 UI では管理者/一般ユーザーを選ぶドロップダウンが「ロール」で、
 *     ここで扱う複数選択が「割り当てられたロール」だった。
 *   - 改修後は前者を「アカウント種別 (account_type)」、
 *     ここで扱う複数選択のみを「ロール」と呼ぶ。
 *
 * ▼ 今回の改修 (改修①):
 *   - disabled プロパティを追加。admin アカウントは常に全権限を保持するため、
 *     ロール割り当てを変更する意味がなく、参照専用 (操作不可) で表示する。
 */
export default function UserRoleSelector({ allRoles, selectedRoleIds, onToggleRole, loaded, disabled = false }: Props) {
  const { t } = useI18n()

  if (!loaded) return <p className="text-xs text-gray-400">{t('common.loading')}</p>
  if (allRoles.length === 0) {
    // 「割り当てるロールがない」旨を新語彙で表示 (旧 roles.no_roles と併用)
    return <p className="text-xs text-gray-400">{t('roles.no_roles')}</p>
  }

  return (
    <div className={`border border-pastel-blue/20 dark:border-dream-border rounded-xl p-2 max-h-[180px] overflow-y-auto space-y-0.5 ${disabled ? 'opacity-60' : ''}`}>
      {allRoles.map(r => (
        <label key={r.id} className={`flex items-center gap-2 py-1 px-2 rounded-lg ${disabled ? 'cursor-not-allowed' : 'hover:bg-pastel-blue/10 dark:hover:bg-dream-surface/70 cursor-pointer'}`}>
          <input
            type="checkbox"
            checked={selectedRoleIds.has(r.id)}
            onChange={() => onToggleRole(r.id)}
            disabled={disabled}
          />
          <span className="text-sm font-bold text-gray-700 dark:text-gray-200 flex-1">{r.name}</span>
          {r.is_system_role && (
            <span title={t('roles.system_role')} className="inline-flex items-center gap-1 text-[10px] font-black px-1.5 py-0.5 rounded bg-yellow-100 text-yellow-700">
              <Lock size={10} /> {t('roles.system_role_short')}
            </span>
          )}
        </label>
      ))}
    </div>
  )
}
