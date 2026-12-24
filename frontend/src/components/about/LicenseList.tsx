'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Searchable list of third-party software. Rows are added while scrolling, since there are several hundred of them.
 * JA: 第三者のソフトウェアを検索できる一覧。数百件あるため、スクロールに合わせて表示する行を増やす。
 */
import { useCallback, useRef, useState, type ReactNode } from 'react'
import { ChevronDown, Search } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import type { Ecosystem, LicenseRecord, useLicenses } from '@/hooks/useLicenses'
import { cn } from '@/lib/utils'

const FIRST_ROWS = 50
const MORE_ROWS = 100
const TEXT = 'max-h-64 overflow-y-auto whitespace-pre-wrap [overflow-wrap:anywhere] rounded-xl bg-pastel-blue/15 p-3 font-mono text-xs text-gray-700 dark:bg-dream-bg dark:text-gray-200'
const text = (value: unknown): string => (typeof value === 'string' ? value : '')

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="space-y-0.5">
      <p className="text-sm text-gray-600 dark:text-gray-300">{label}</p>
      <div className="text-sm font-bold text-gray-800 [overflow-wrap:anywhere] dark:text-white">{children}</div>
    </div>
  )
}

function LicenseDetail({ data }: { data: LicenseRecord }) {
  const { t } = useI18n()
  // EN: Node and Python reports name the same facts differently. JA: Node と Python の一覧では、同じ情報の項目名が異なる。
  const repository = typeof data.repository === 'object' && data.repository ? text((data.repository as LicenseRecord).url) : text(data.repository) || text(data.URL)
  const publisher = [text(data.publisher), text(data.email)].filter(Boolean).join(' / ')
  const holder = text(data.copyrightHolder) || text(data.CopyrightHolder)
  const license = text(data.licenseText) || text(data.LicenseText)
  const notice = text(data.noticeText) || text(data.NoticeText)
  const bundled = Array.isArray(data.bundledLicenses) ? (data.bundledLicenses as LicenseRecord[]) : []

  return (
    <div className="space-y-3">
      {publisher && <Row label={t('about.detail_label_publisher')}>{publisher}</Row>}
      {holder && <Row label={t('about.detail_label_copyright_holder')}>{holder}</Row>}
      {repository && (
        <Row label={t('about.detail_label_repository')}>
          {/^https?:\/\//i.test(repository)
            ? <a href={repository} target="_blank" rel="noopener noreferrer" className="text-blue-600 underline-offset-4 hover:underline dark:text-dream-neon-blue">{repository}</a>
            : repository}
        </Row>
      )}
      <Row label={t('about.license_text_heading')}>{license ? <pre className={TEXT}>{license}</pre> : t('licenses.missing_text')}</Row>
      {notice && <Row label={t('about.detail_label_notice')}><pre className={TEXT}>{notice}</pre></Row>}
      {bundled.length > 0 && (
        <Row label={t('about.detail_label_bundled')}>
          <ul className="space-y-2">
            {bundled.map((item, index) => (
              <li key={index} className="space-y-1">
                <p>{text(item.name) || text(item.package)}{text(item.licenses) && ` (${text(item.licenses)})`}</p>
                {text(item.licenseText) && <pre className={TEXT}>{text(item.licenseText)}</pre>}
              </li>
            ))}
          </ul>
        </Row>
      )}
    </div>
  )
}

export default function LicenseList({ ecosystem, licenses }: { ecosystem: Ecosystem; licenses: ReturnType<typeof useLicenses> }) {
  const { t } = useI18n()
  const [query, setQuery] = useState('')
  const [limit, setLimit] = useState(FIRST_ROWS)
  const [openId, setOpenId] = useState<string | null>(null)
  const observer = useRef<IntersectionObserver | null>(null)
  const sentinel = useCallback((node: HTMLDivElement | null) => {
    observer.current?.disconnect()
    if (!node) return
    observer.current = new IntersectionObserver(([entry]) => { if (entry.isIntersecting) setLimit((count) => count + MORE_ROWS) }, { rootMargin: '100px' })
    observer.current.observe(node)
  }, [])

  if (licenses.error) {
    return (
      <div className="space-y-4 py-10 text-center">
        <p role="alert" className="text-sm font-bold text-red-700 dark:text-red-300">{licenses.error}</p>
        <button type="button" onClick={licenses.reload} className="btn-plain min-h-11 px-5 text-sm">{t('common.retry')}</button>
      </div>
    )
  }
  if (!licenses.summary) return <LoadingSpinner className="py-16" />

  const words = query.trim().toLowerCase()
  const items = licenses.summary[ecosystem].filter((item) => !words || [item.id, item.Name, item.licenses, item.License].some((value) => text(value).toLowerCase().includes(words)))

  return (
    <div className="space-y-3">
      <div className="relative">
        <Search size={17} aria-hidden="true" className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-500 dark:text-gray-300" />
        <input type="search" value={query} onChange={(event) => { setQuery(event.target.value); setLimit(FIRST_ROWS) }} aria-label={t('about.search_placeholder')} placeholder={t('about.search_placeholder')} className={cn(INPUT_CLASS, 'pl-10')} />
      </div>
      <p className="text-sm text-gray-600 dark:text-gray-300">{t(items.length > 0 ? 'about.packages_count' : 'about.empty', { count: items.length })}</p>
      <ul className="space-y-2">
        {items.slice(0, limit).map((item) => {
          const id = text(item.id)
          const open = openId === id
          const detail = licenses.details[`${ecosystem}:${id}`]
          return (
            <li key={id} style={{ contentVisibility: 'auto', containIntrinsicSize: '0 48px' }} className="overflow-hidden rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border">
              <button
                type="button"
                aria-expanded={open}
                onClick={() => {
                  setOpenId(open ? null : id)
                  if (!open) void licenses.loadDetail(ecosystem, id)
                }}
                className="flex min-h-12 w-full items-center gap-3 px-4 py-2 text-left hover:bg-pastel-blue/10 dark:hover:bg-dream-border/40"
              >
                <span className="min-w-0 flex-1 text-sm font-bold text-gray-800 [overflow-wrap:anywhere] dark:text-white">{id}</span>
                <span className="max-w-[40%] shrink-0 truncate text-sm text-gray-600 dark:text-gray-300">{text(item.licenses) || text(item.License)}</span>
                <ChevronDown size={17} aria-hidden="true" className={cn('shrink-0 transition-transform', open && 'rotate-180')} />
              </button>
              {open && (
                <div className="border-t border-pastel-blue/30 p-4 dark:border-dream-border">
                  {!detail || detail.status === 'loading' ? <LoadingSpinner size="sm" /> : detail.status === 'ok' ? <LicenseDetail data={detail.data} /> : (
                    <div className="space-y-3">
                      <p role="alert" className="text-sm font-bold text-red-700 dark:text-red-300">{detail.message}</p>
                      <button type="button" onClick={() => void licenses.loadDetail(ecosystem, id)} className="btn-plain min-h-11 px-4 text-sm">{t('common.retry')}</button>
                    </div>
                  )}
                </div>
              )}
            </li>
          )
        })}
      </ul>
      {items.length > limit && <div ref={sentinel} className="py-3"><LoadingSpinner size="sm" className="justify-center" /></div>}
    </div>
  )
}
