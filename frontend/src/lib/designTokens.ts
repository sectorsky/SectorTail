/**
 * designTokens.ts — @theme (globals.css) の HEX ミラー
 *
 * recharts / Monaco Editor など、ライブラリの API が HEX 文字列しか
 * 受け付けない箇所で使用するための定数集。
 * 値は frontend/src/app/globals.css の @theme ブロックおよび
 * docs/design-tokens.json と常に同一に保つこと (DESIGN.md §8 / AGENTS.md 10)。
 * このファイル以外での HEX 直書きは scripts/check_design.py で検出される。
 */
export const DESIGN_HEX = {
  pastelBlue: '#BDE0FE', // design-allow: @theme --color-pastel-blue のミラー (recharts/monaco が HEX 要求)
  pastelPink: '#FFC8DD', // design-allow: @theme --color-pastel-pink のミラー (recharts/monaco が HEX 要求)
  pastelPurple: '#CDB4DB', // design-allow: @theme --color-pastel-purple のミラー (recharts/monaco が HEX 要求)
  pastelGreen: '#B9F0C0', // design-allow: @theme --color-pastel-green のミラー (recharts/monaco が HEX 要求)
  pastelYellow: '#FDFFB6', // design-allow: @theme --color-pastel-yellow のミラー (recharts/monaco が HEX 要求)
  dreamBg: '#2B2D42', // design-allow: @theme --color-dream-bg のミラー (monaco が HEX 要求)
  dreamSurface: '#3D3F5A', // design-allow: @theme --color-dream-surface のミラー (monaco が HEX 要求)
  dreamBorder: '#5A5C7A', // design-allow: @theme --color-dream-border のミラー (monaco が HEX 要求)
  neonPink: '#FF85A1', // design-allow: @theme --color-dream-neon-pink のミラー (monaco が HEX 要求)
  neonBlue: '#85C1FF', // design-allow: @theme --color-dream-neon-blue のミラー (monaco が HEX 要求)
  neonPurple: '#C085FF', // design-allow: @theme --color-dream-neon-purple のミラー (monaco が HEX 要求)
  neonGreen: '#85FFCA', // design-allow: @theme --color-dream-neon-green のミラー (monaco が HEX 要求)
  neonYellow: '#FFE085', // design-allow: @theme --color-dream-neon-yellow のミラー (monaco が HEX 要求)
  white: '#FFFFFF', // design-allow: @theme card-surface のミラー (monaco が HEX 要求)
  chartGrid: '#E5E7EB', // design-allow: チャート罫線 (Tailwind gray-200 相当。recharts が HEX 要求)
} as const
