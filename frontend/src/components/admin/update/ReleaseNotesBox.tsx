'use client'
/**
 * ReleaseNotesBox — GitHub Release Notes (Markdown) の安全な描画コンポーネント
 *
 * XSS 対策として dangerouslySetInnerHTML は一切使用せず、
 * 見出し・箇条書き・コードブロック・インライン装飾・https/http リンクのみを
 * React 要素として安全に描画する。
 */
import type { ReactNode } from 'react'
import { ExternalLink } from 'lucide-react'

interface ReleaseNotesBoxProps {
  markdown: string | null | undefined
  emptyLabel: string
}

const INLINE_TOKEN_RE = /(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\(https?:\/\/[^\s)]+\))/g
const SAFE_LINK_RE = /^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/

function renderInline(text: string): ReactNode[] {
  const parts = text.split(INLINE_TOKEN_RE)
  return parts.map((part, idx) => {
    if (!part) return null
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return (
        <strong key={idx} className="font-black text-gray-800 dark:text-white">
          {part.slice(2, -2)}
        </strong>
      )
    }
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return (
        <code
          key={idx}
          className="rounded-lg bg-pastel-blue/25 dark:bg-dream-bg px-1.5 py-0.5 font-mono text-xs font-bold text-gray-800 dark:text-dream-neon-blue"
        >
          {part.slice(1, -1)}
        </code>
      )
    }
    const linkMatch = SAFE_LINK_RE.exec(part)
    if (linkMatch) {
      return (
        <a
          key={idx}
          href={linkMatch[2]}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-0.5 font-bold text-blue-600 dark:text-dream-neon-blue underline decoration-dotted underline-offset-2 hover:opacity-80"
        >
          <span>{linkMatch[1]}</span>
          <ExternalLink size={11} className="flex-shrink-0" />
        </a>
      )
    }
    return <span key={idx}>{part}</span>
  })
}

export default function ReleaseNotesBox({ markdown, emptyLabel }: ReleaseNotesBoxProps) {
  const trimmed = (markdown || '').trim()
  if (!trimmed) {
    return (
      <div className="rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-pastel-blue/10 dark:bg-dream-bg/60 px-4 py-3 text-xs font-semibold text-gray-500 dark:text-gray-400">
        {emptyLabel}
      </div>
    )
  }

  const lines = trimmed.replace(/\r\n/g, '\n').split('\n')
  const blocks: ReactNode[] = []
  let idx = 0

  while (idx < lines.length) {
    const rawLine = lines[idx]
    const line = rawLine.trim()

    if (!line) {
      idx += 1
      continue
    }

    if (line.startsWith('```')) {
      const codeLines: string[] = []
      idx += 1
      while (idx < lines.length && !lines[idx].trim().startsWith('```')) {
        codeLines.push(lines[idx])
        idx += 1
      }
      idx += 1
      blocks.push(
        <pre
          key={`code-${idx}`}
          className="overflow-x-auto rounded-2xl bg-gray-900 dark:bg-dream-bg p-3 font-mono text-xs text-green-300"
        >
          {codeLines.join('\n')}
        </pre>,
      )
      continue
    }

    if (/^#{1,4}\s+/.test(line)) {
      const headingText = line.replace(/^#{1,4}\s+/, '')
      blocks.push(
        <h4
          key={`h-${idx}`}
          className="pt-1 text-sm font-black text-gray-800 dark:text-white"
        >
          {renderInline(headingText)}
        </h4>,
      )
      idx += 1
      continue
    }

    if (/^[-*+]\s+/.test(line)) {
      const items: string[] = []
      while (idx < lines.length && /^[-*+]\s+/.test(lines[idx].trim())) {
        items.push(lines[idx].trim().replace(/^[-*+]\s+/, ''))
        idx += 1
      }
      blocks.push(
        <ul key={`ul-${idx}`} className="list-disc space-y-1 pl-5 text-sm text-gray-700 dark:text-gray-200">
          {items.map((item, itemIdx) => (
            <li key={itemIdx} className="leading-relaxed">
              {renderInline(item)}
            </li>
          ))}
        </ul>,
      )
      continue
    }

    if (/^---+$/.test(line)) {
      blocks.push(
        <hr key={`hr-${idx}`} className="border-pastel-blue/30 dark:border-dream-border" />,
      )
      idx += 1
      continue
    }

    blocks.push(
      <p key={`p-${idx}`} className="text-sm leading-relaxed text-gray-700 dark:text-gray-200">
        {renderInline(line)}
      </p>,
    )
    idx += 1
  }

  return (
    <div className="max-h-72 overflow-y-auto rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-white/80 dark:bg-dream-bg/70 p-4 space-y-2.5 shadow-inner">
      {blocks}
    </div>
  )
}
