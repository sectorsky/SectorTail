'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Search box and filters for the mod and plugin catalogues. The defaults already match the server, so the
 *     finer filters stay folded away.
 * JA: Mod・プラグインの検索欄と絞り込み。初期設定でサーバーに合うものだけを表示するため、細かい条件は折りたたんでおく。
 */
import { Search } from 'lucide-react'
import AdvancedSection from '@/components/ui/AdvancedSection'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SegmentedTabs from '@/components/ui/SegmentedTabs'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import type { ModProvider } from '@/types/mods'

const PROVIDERS: { key: ModProvider; label: string }[] = [
  { key: 'modrinth', label: 'Modrinth' },
  { key: 'curseforge', label: 'CurseForge' },
  { key: 'hangar', label: 'Hangar' },
  { key: 'spigotmc', label: 'SpigotMC' },
]

const MODRINTH_CATEGORIES = [
  'adventure', 'cursed', 'decoration', 'economy', 'equipment', 'food', 'game-mechanics', 'library', 'magic', 'management',
  'minigame', 'mobs', 'optimization', 'social', 'storage', 'technology', 'transportation', 'utility', 'worldgen',
]

const VERSION_CHOICES = 35

interface ModSearchFiltersProps {
  provider: ModProvider
  setProvider: (p: ModProvider) => void
  projectType: 'auto' | 'modpack'
  setProjectType: (pt: 'auto' | 'modpack') => void
  query: string
  setQuery: (q: string) => void
  onSearch: () => void
  effectiveServerVersion: string
  isServerVersionOnly: boolean
  toggleServerVersionOnly: () => void
  version: string
  handleVersionChange: (v: string) => void
  availableVersions: string[]
  sort: string
  setSort: (s: string) => void
  category: string
  setCategory: (c: string) => void
  envServer: string
  setEnvServer: (es: string) => void
  envClient: string
  setEnvClient: (ec: string) => void
  filterLoader: boolean
  setFilterLoader: (fl: boolean) => void
}

export default function ModSearchFilters({
  provider, setProvider, projectType, setProjectType, query, setQuery, onSearch, effectiveServerVersion, isServerVersionOnly,
  toggleServerVersionOnly, version, handleVersionChange, availableVersions, sort, setSort, category, setCategory,
  envServer, setEnvServer, envClient, setEnvClient, filterLoader, setFilterLoader,
}: ModSearchFiltersProps) {
  const { t } = useI18n()
  const isModrinth = provider === 'modrinth'
  const isCurseForge = provider === 'curseforge'

  return (
    <div className="space-y-3">
      <form
        role="search"
        className="flex gap-2"
        onSubmit={(event) => { event.preventDefault(); onSearch() }}
      >
        <input
          type="text"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          aria-label={t('mods.catalogue_search')}
          placeholder={t('mods.catalogue_search')}
          className={`${INPUT_CLASS} min-w-0 flex-1`}
        />
        <button type="submit" aria-label={t('common.search')} title={t('common.search')} className="btn-puffy inline-flex min-h-11 min-w-12 items-center justify-center px-3">
          <Search size={19} aria-hidden="true" />
        </button>
      </form>

      <SegmentedTabs size="small" label={t('mods.catalogue_label')} value={provider} onChange={setProvider} options={PROVIDERS} className="w-full sm:grid" />
      {(isModrinth || isCurseForge) && (
        <SegmentedTabs
          size="small"
          label={t('mods.kind_label')}
          value={projectType}
          onChange={setProjectType}
          options={[
            { key: 'auto', label: t('api.mods.toggle_mod') },
            { key: 'modpack', label: t('api.mods.toggle_modpack') },
          ]}
          className="w-full sm:grid"
        />
      )}
      {projectType === 'modpack' && <p className="text-sm text-gray-600 dark:text-gray-300">{t('mods.modpack_hint')}</p>}

      {effectiveServerVersion && (
        <Switch
          checked={isServerVersionOnly}
          onChange={toggleServerVersionOnly}
          label={<span className="text-sm">{t('api.mods.filter_server_version', { version: effectiveServerVersion })}</span>}
        />
      )}

      <AdvancedSection
        title={t('mods.more_filters')}
        contents={[t('mods.sort_label'), t('mods.version_label'), ...(isModrinth ? [t('mods.category_label'), t('mods.side_label')] : [])]}
      >
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={t('mods.sort_label')}>
            <select value={sort} onChange={(event) => setSort(event.target.value)} className={INPUT_CLASS}>
              <option value="relevance">{t('api.mods.sort_relevance')}</option>
              <option value="downloads">{t('api.mods.sort_downloads')}</option>
              <option value="updated">{t('api.mods.sort_updated')}</option>
              <option value="newest">{t('api.mods.sort_newest')}</option>
            </select>
          </Field>
          <Field label={t('mods.version_label')}>
            <select value={version} onChange={(event) => handleVersionChange(event.target.value)} className={INPUT_CLASS}>
              <option value="">{t('api.mods.all_versions')}</option>
              {effectiveServerVersion && (
                <option value={effectiveServerVersion}>{t('api.mods.current_server_badge', { version: effectiveServerVersion })}</option>
              )}
              {availableVersions.filter((item) => item !== effectiveServerVersion).slice(0, VERSION_CHOICES).map((item) => (
                <option key={item} value={item}>{item}</option>
              ))}
            </select>
          </Field>
          {isModrinth && (
            <>
              <Field label={t('mods.category_label')} className="sm:col-span-2">
                <select value={category} onChange={(event) => setCategory(event.target.value)} className={INPUT_CLASS}>
                  <option value="">{t('api.mods.all_categories')}</option>
                  {MODRINTH_CATEGORIES.map((item) => (
                    <option key={item} value={item}>{t(`api.mods.category_${item.replace(/-/g, '_')}`) || item}</option>
                  ))}
                </select>
              </Field>
              <Field label={t('mods.env_server_label')}>
                <select value={envServer} onChange={(event) => setEnvServer(event.target.value)} className={INPUT_CLASS}>
                  <option value="">{t('mods.env_any')}</option>
                  <option value="compatible">{t('api.mods.env_compatible')}</option>
                  <option value="required">{t('api.mods.env_required')}</option>
                  <option value="optional">{t('api.mods.env_optional')}</option>
                  <option value="unsupported">{t('api.mods.env_unsupported')}</option>
                </select>
              </Field>
              <Field label={t('mods.env_client_label')}>
                <select value={envClient} onChange={(event) => setEnvClient(event.target.value)} className={INPUT_CLASS}>
                  <option value="">{t('mods.env_any')}</option>
                  <option value="required">{t('api.mods.env_required')}</option>
                  <option value="optional">{t('api.mods.env_optional')}</option>
                  <option value="unsupported">{t('api.mods.env_unsupported')}</option>
                </select>
              </Field>
            </>
          )}
        </div>
        {isCurseForge && <Switch checked={filterLoader} onChange={setFilterLoader} label={<span className="text-sm">{t('api.mods.filter_loader_curseforge')}</span>} />}
      </AdvancedSection>
    </div>
  )
}
