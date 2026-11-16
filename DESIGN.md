---
# ============================================================================
# SectorTail DESIGN.md
# Google 公式 DESIGN.md 仕様 (google-labs-code/design.md) 準拠
#   - YAML フロントマター: 機械可読デザイントークン (Source of Truth)
#   - Markdown 本文      : 人間・AI 両方が読む設計根拠とガイダンス
# このファイルはデザインに関する唯一の正規情報源です。
# globals.css・コンポーネント・本ファイルのいずれかを変更する場合は、
# 必ず残りすべてを同じ PR で同期してください。
# ============================================================================
name: "SectorTail — Yumekawa Design System"
version: "1.0.0"
meta:
  product: "SectorTail (Minecraft サーバー統合管理プラットフォーム)"
  concept: "専門知識不要で、直感的かつ『かわいく』サーバー運用ができるツール"
  stack: "Next.js 16 (App Router) / Tailwind CSS v4 / framer-motion / React 19"
  source_of_truth: "frontend/src/app/globals.css の @theme ブロックと共通クラス群"
tokens:
  color:
    light:
      pastel-blue: "#BDE0FE"      # プライマリ。基調色・ボタン・スクロールバー
      pastel-pink: "#FFC8DD"      # セカンダリ。アクセント・強調
      pastel-purple: "#CDB4DB"    # 補助アクセント
      pastel-green: "#B9F0C0"     # 成功系アクション
      pastel-yellow: "#FDFFB6"    # 注意・ハイライト
      page-bg: "#F8FBFF"          # ライトモードのページ背景
      card-surface: "#FFFFFF"     # カード基調 (下端 #F6FAFF への微グラデ)
    dark:
      dream-bg: "#2B2D42"         # ダークモードのページ背景
      dream-surface: "#3D3F5A"    # カード・パネル面
      dream-border: "#5A5C7A"     # ダークモードの境界線
      neon-pink: "#FF85A1"        # ネオンパステル (アクセント)
      neon-blue: "#85C1FF"        # ネオンパステル (プライマリ相当)
      neon-purple: "#C085FF"      # ネオンパステル
      neon-green: "#85FFCA"       # ネオンパステル (成功)
      neon-yellow: "#FFE085"      # ネオンパステル (警告)
    semantic:
      running: "green-400 / green-100+green-700 (light), green-900/30+green-400 (dark)"
      stopped: "gray-300 (ドット) / gray-100+gray-500 (バッジ)"
      starting: "yellow-400 系"
      stopping: "orange-400 系"
      crashed: "red-500 系"
      lost: "purple 系"
      installing: "blue-100+blue-700 系"
    icon-tones:
      yk-blue: "--yk-blue-from -> --yk-blue-to (#d8eeff->#8ecae6 light / #a8d4ff->#5ba4ff dark)"
      yk-pink: "--yk-pink-from -> --yk-pink-to (#ffe0ec->#ff9ebb light / #ffabc2->#ff6b93 dark)"
      yk-purple: "--yk-purple-from -> --yk-purple-to (#e6d6f5->#b392e0 light / #d8b4ff->#a366ff dark)"
      yk-green: "--yk-green-from -> --yk-green-to (#d4f8da->#7fd88b light / #adffdc->#4ce0a0 dark)"
      yk-yellow: "--yk-yellow-from -> --yk-yellow-to (#fff9c4->#f7c948 light / #ffeb99->#f5b82e dark)"
      yk-danger: "--yk-danger-from -> --yk-danger-to (#ffc2cd->#ff6b8a light / #ff99ac->#ff4d6d dark)"
      yk-neutral: "--yk-neutral-from -> --yk-neutral-to (#e2e8f0->#94a3b8 light / #94a3b8->#64748b dark)"
      yk-gloss: "--yk-gloss (rgba(255,255,255,0.72) light / 0.45 dark)"
  typography:
    font-family: "Nunito (next/font/google, subsets: latin)"
    weights: [400, 500, 600, 700, 800, 900]
    base-scale:
      caption: "text-[10px] / text-[11px] / text-xs (補助・バッジ)"
      body-sm: "text-sm (本文の標準)"
      body: "text-base"
      title: "text-lg / text-xl (カード・セクション見出し)"
    emphasis: "font-bold が標準。見出し・数値には font-black を使用可"
  spacing:
    unit: "4px (Tailwind 標準スケール)"
    card-padding: "p-4 〜 p-6"
    control-padding: "px-3 py-2 / px-4 py-2.5 / px-6 py-3 (ボタン)"
  radius:
    card: "rounded-3xl (1.5rem) — .card-puffy"
    control: "rounded-2xl (1rem) — ボタン・入力"
    chip: "rounded-xl (0.75rem)"
    pill: "rounded-full — バッジ・ステータス・プログレス"
    special: "rounded-4xl (2rem) / rounded-5xl (2.5rem) — 大型コンテナのみ"
  elevation:
    shadow-puffy: "0 8px 32px rgba(189,224,254,.4), 0 2px 8px rgba(0,0,0,.08)"
    shadow-puffy-pink: "0 8px 32px rgba(255,200,221,.4), 0 2px 8px rgba(0,0,0,.08)"
    shadow-puffy-dark: "0 8px 32px rgba(132,193,255,.15), 0 2px 8px rgba(0,0,0,.4)"
    shadow-btn: "0 4px 0 rgba(0,0,0,.15), 0 8px 20px rgba(0,0,0,.1)"
    shadow-btn-dark: "0 4px 0 rgba(0,0,0,.5), 0 8px 20px rgba(132,193,255,.2)"
  motion:
    library: "framer-motion"
    modal-enter: "initial { scale: 0.9, y: 20, opacity: 0 } → animate { scale: 1, y: 0, opacity: 1 }"
    fade: "opacity 0 → 1 (duration 0.2)"
    hover: "whileHover { scale: 1.05 } (ボタンは 1.02)"
    tap: "whileTap { scale: 0.95 } (カード等は 0.98)"
    spring: "type: spring, damping: 25–28, stiffness: 300–320"
    css-keyframes: "bounce-soft / pulse-glow / float / loading-dot (@theme 定義)"
---

# SectorTail DESIGN.md — "Yumekawa" Design System

> 本ファイルは Google 公式 [DESIGN.md 仕様](https://github.com/google-labs-code/design.md) に準拠した、
> SectorTail の視覚的アイデンティティ定義書です。
> **人間・AI コーディングエージェント双方が、このファイルをデザインの「憲法」として参照してください。**
> ここに書かれていない色・形状・動きを新規に導入してはいけません。

---

## 1. Overview (Brand & Style)

SectorTail は **「ゆめかわ (Yumekawa)」** をテーマにした、Minecraft サーバー統合管理プラットフォームです。

- **ブランドパーソナリティ:** やさしい・かわいい・親しみやすい。サーバー運用という「難しそうな作業」を、パステルカラーと丸みのある形で心理的ハードルを下げる。
- **ターゲット:** Minecraft サーバーを趣味で運営する個人〜小規模コミュニティ。CLI やインフラの専門知識を前提としない。
- **UI が呼び起こすべき感情:** 「触っていて楽しい」「失敗しても怖くない」。管理ツール特有の無機質さ・堅苦しさは最大限排除する。
- **質感の約束:** **3D 風のぷっくりとした質感 (クレイモーフ / グロススタイル)**。フラットデザインは禁止。ツヤ感・立体感・やわらかい影をすべての要素に与える。
- **ブランドマーク:** frontend/public/images/logo.svgをロゴに使用する。ただし、背景と同化し見にくくなる可能性がある場合は、背景付きのfrontend/public/images/icon-pwa.svgを使用する。

ライトモードは「白昼の夢」、ダークモードは「トワイライトの夢」を意識し、どちらでも同じ世界観に見えることが品質基準です。

---

## 2. Colors

カラーはすべて `frontend/src/app/globals.css` の `@theme` ブロックで定義されるトークンを **唯一の正** とします。
コンポーネント内での HEX 直書きは禁止 (例外は §8 参照)。

### 2.1 ライトモード (基調: パステル)

| トークン | 値 | 用途 |
|---|---|---|
| `pastel-blue` | `#BDE0FE` | プライマリ。ボタン・枠線・スクロールバー・選択状態 |
| `pastel-pink` | `#FFC8DD` | セカンダリ。アクセント・グラデーションの対 |
| `pastel-purple` | `#CDB4DB` | 補助アクセント (強い警告操作など) |
| `pastel-green` | `#B9F0C0` | 成功アクション (保存・確定など) |
| `pastel-yellow` | `#FDFFB6` | 注意喚起・ハイライト |
| ページ背景 | `#F8FBFF` | `body` 背景 (`--color-bg`) |
| カード面 | `#FFFFFF → #F6FAFF` | `.card-puffy` の微グラデーション |

ページ全体の背景グラデーションは `bg-gradient-light` (`#BDE0FE → #FFC8DD`, 135deg) を使用します。

### 2.2 ダークモード (基調: トワイライト + ネオンパステル)

| トークン | 値 | 用途 |
|---|---|---|
| `dream-bg` | `#2B2D42` | ページ背景 |
| `dream-surface` | `#3D3F5A` | カード・パネル面 (`#43455E → #34364C` の微グラデ) |
| `dream-border` | `#5A5C7A` | 境界線・区切り |
| `neon-pink` | `#FF85A1` | アクセント (彩度を抑えた発光パステル) |
| `neon-blue` | `#85C1FF` | プライマリ相当 |
| `neon-purple` | `#C085FF` | 補助アクセント |
| `neon-green` | `#85FFCA` | 成功 |
| `neon-yellow` | `#FFE085` | 警告 |

- ダークモードの切替は `.dark` クラス (`@custom-variant dark`) で行い、全コンポーネントに `dark:` バリアントを併記します。
- ダーク背景上での発光表現には `.neon-text` (text-shadow によるグロー) と `.neon-border` を使用します。乱用は禁止 (強調したい 1 箇所まで)。

### 2.3 状態カラー (セマンティック)

サーバーステータスは `status-dot` / バッジで一貫させます。

| 状態 | ライト | ダーク |
|---|---|---|
| running | `bg-green-100 text-green-700` | `bg-green-900/30 text-green-400` |
| stopped | `bg-gray-100 text-gray-500` | `bg-dream-surface text-gray-400` |
| starting | `bg-yellow-100 text-yellow-700` | `bg-yellow-900/30 text-yellow-400` |
| stopping | `bg-orange-100 text-orange-600` | `bg-orange-900/30 text-orange-400` |
| crashed | `bg-red-100 text-red-600` | `bg-red-900/30 text-red-400` |
| lost | `bg-purple-100 text-purple-600` | `bg-purple-900/30 text-purple-400` |
| installing | `bg-blue-100 text-blue-700` | `bg-blue-900/30 text-blue-400` |

※ 参照実装: `frontend/src/components/server/ServerCard.tsx` の `STATUS_COLORS`。

### 2.4 無効化 (Disabled) の色

**無機質なグレーアウトは禁止。** 彩度を保ったまま `disabled:opacity-50` (用途に応じ 40〜70) と `disabled:cursor-not-allowed` で「パステルの減色」として表現します。

---

## 3. Typography

- **書体:** **Nunito** (`next/font/google`, `--font-nunito` CSS 変数経由, `sans-serif` フォールバック)。丸ゴシック由来のやわらかさが Yumekawa の骨格です。**他書体の新規導入は禁止。**
- **ウェイト:** 400 / 500 / 600 / 700 / 800 / 900。本文は 600 (semibold)〜700 (bold) を標準とし、見出し・KPI 数値・ブランド名には 900 (black) を使います。
- **等幅:** コンソール・ファイルエディタ・コード表示のみ `font-mono`。

### タイポグラフィレベル

| レベル | クラス | 用途 |
|---|---|---|
| Caption | `text-[10px]` / `text-[11px]` / `text-xs` | バッジ・補助ラベル・タイムスタンプ |
| Body Small | `text-sm` | 本文の標準 (フォーム・説明文) |
| Body | `text-base` | 強調したい本文 |
| Title | `text-lg` / `text-xl` + `font-bold` | カード見出し・セクションタイトル |
| Display | `text-2xl` 以上 + `font-black` | ページタイトル・KPI 大数字 |

**ルール:** 本文テキストカラーは ライト: `text-gray-700`/`gray-800` (補助は `gray-400`〜`gray-600`)、ダーク: `dark:text-white`/`dark:text-gray-200` (補助は `dark:text-gray-300`/`dark:text-gray-400`) の組み合わせに統一します。

---

## 4. Layout & Spacing

- **スペーシング単位:** Tailwind 標準の 4px グリッド。`p-2`(8px) / `p-4`(16px) / `p-6`(24px) を基本とし、半端な任意値 (`p-[13px]` 等) は使いません。
- **カード内余白:** `p-4` 〜 `p-6`。カード間の gap は `gap-4` または `gap-6`。
- **フォームコントロール:** `px-3 py-2` (小) / `px-4 py-2.5` (標準) / `px-6 py-3` (主ボタン)。
- **画面構成:** `AppLayout` (Header + Sidebar) を共通シェルとし、各ページは `card-puffy` のグリッドで構成。ブレークポイントは `sm:` / `md:` / `lg:` を使用し、モバイルではサイドバーをオーバーレイ化します。
- **z-index 階層:** ページコンテンツ < サイドバー/ドロワー (`z-40`) < モーダル (`z-50`) < ネストモーダル (`z-[60]`, `z-[70]`) < グローバルオーバーレイ (`z-[9999]` 以上)。新しい層を勝手に追加しないこと。

---

## 5. Elevation & Depth

立体感は「影」と「リング」と「微グラデーション」の 3 層で作ります (フラット禁止)。

| トークン | 定義 | 用途 |
|---|---|---|
| `shadow-puffy` | パステルブルー発光 + 落ち影 | ライトのカード |
| `shadow-puffy-pink` | ピンク発光版 | ピンク系の強調カード |
| `shadow-puffy-dark` | ネオンブルー微発光 + 深い影 | ダークのカード |
| `shadow-btn` / `shadow-btn-dark` | 下端 4px の硬い影 + 拡散影 | ボタンの「押せる感」 |

**カードの標準仕様 (`.card-puffy`):**
- `rounded-3xl` + 1px リング (`box-shadow: 0 0 0 1px rgba(189,224,254,.55)`) でページ背景との分離を保証する。
- 背景は単色ではなく `#FFFFFF → #F6FAFF` (ダークは `#43455E → #34364C`) のごく緩い縦グラデーション。

**ボタンの押下表現:** `active:translate-y-0.5 active:shadow-sm` で「沈み込み」を必ず付ける。ホバー時は `translateY(-1px)` + 影の増幅で浮き上がらせる。

---

## 6. Shapes

形状言語は **「角の取れた有機的な丸み」** です。直角 (`rounded-none`) や小さすぎる角丸 (`rounded` 以下) は使用しません。

| 要素 | 角丸 |
|---|---|
| カード・モーダル・大パネル | `rounded-3xl` |
| ボタン・入力・コンソール窓 | `rounded-2xl` |
| チップ・小パネル・行要素 | `rounded-xl` |
| バッジ・ステータス・プログレス・スクロールバー | `rounded-full` |
| アイコンタイル (ブランド) | `rounded-3xl` + グラデ + `shadow-puffy` |

スクロールバーは細く (6px) 丸く (`rounded-full`)、ライトは `bg-pastel-blue`、ダークは `bg-dream-border` に統一します。

---

## 7. Components

新規コンポーネントは以下の「原子」に倣ってください。既存クラスの再発明 (別名での二重定義) は禁止です。

### 7.1 カード — `.card-puffy`
全画面共通のコンテナ。内側の行要素を区切る場合は `.card-row-divider` を併用する。

### 7.2 ボタン — `.btn-puffy` ファミリー
`px-6 py-3 rounded-2xl font-bold text-white shadow-btn` が骨格。背景は 135deg のペアグラデーション。

| バリアント | グラデーション | 用途 |
|---|---|---|
| `.btn-puffy` | `#BDE0FE → #A0D4FC` | 標準アクション |
| `.btn-puffy-pink` | `#FFC8DD → #FFAECF` | 停止など副アクション |
| `.btn-puffy-danger` | `#FF8FA3 → #FF6B8A` | 削除など危険操作 |
| `.btn-puffy-green` | `#B9F0C0 → #95E8A0` | 保存・確定 |
| `.btn-puffy-violet` | `#CDB4F6 → #B197FC` | 強制停止など「より強い警告」 |
| `.btn-puffy-dark` | `#85C1FF → #6AAFFF` | ダークコンテキスト |

新バリアントが必要になった場合も「パステル 2 色の 135deg グラデーション」という構文を守り、`globals.css` に追加してから使います。

### 7.3 モーダル
- オーバーレイ: `fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4` (ネスト時のみ z を +10)。
- パネル: `.card-puffy` 準拠 + framer-motion の `initial { scale: 0.9, y: 20, opacity: 0 } → animate { scale: 1, y: 0, opacity: 1 }` (spring, damping 25–28 / stiffness 300–320)。
- モバイルでは `items-end sm:items-center` のボトムシート化を許可。

### 7.4 ステータス表示 — `.status-dot`
`h-2.5 w-2.5 rounded-full` のドット。稼働・遷移中は `animate-pulse` を付与。色は §2.3 のみ。

### 7.5 コンソール — `.console-window`
`rounded-2xl bg-gray-950 text-green-400 font-mono`。コンソールのみ例外的にダーク固定の「端末らしさ」を許可する唯一の領域。

### 7.6 プログレス — `.progress-bar`
`h-3 rounded-full` + `from-pastel-blue to-pastel-pink` グラデーション。

### 7.7 ローディング
- 画面全体: `LoadingSpinner` (グロー + 回転リング) を必ず使用。自作スピナー禁止。
- 起動スプラッシュ: `loading-dot` キーフレームの 3 点ドット (delay は CSS クラス側で指定。`animation` shorthand との競合を避けるため inline `animationDelay` は使わない)。
- データ待ちの領域はスケルトン UI でちらつきを防止する。

### 7.8 アニメーション (framer-motion)
- フェード: `opacity 0→1`, `duration: 0.2`。
- ホバー: `whileHover {{ scale: 1.05 }}` (大型カードは `1.02`)。タップ: `whileTap {{ scale: 0.95 }}`。
- 装飾ループ: `animate-bounce-soft` / `animate-float` / `animate-pulse-glow`。
- **`prefers-reduced-motion: reduce` 環境では全モーションをフェードのみに縮退させること** (globals.css の実装パターンに従う)。

### 7.9 トースト
`react-hot-toast`。`borderRadius: 16px` + Nunito + `fontWeight: 600` (layout.tsx の Toaster 設定) を崩さない。

### 7.10 ベクターアイコン — `YumekawaIcon` & `CountryFlagIcon`
- OS / ブラウザ間の絵文字描画差異を排除するため、UI 上の絵文字表現は禁止し、`YumekawaIcon`（`var(--yk-*)` トークン参照によるパステルグラデーション＋ツヤハイライト付き SVG）および補助用の `lucide-react` アイコンを用いる。
- 言語・地域国旗には `country-flag-icons` ベースの `CountryFlagIcon`（未対応コードは `globe` ベクターへフォールバック）を用いる。
- 例外: 外部 Discord API へ送信する Bot / Webhook メッセージおよび Discord テンプレート文字列では Unicode 絵文字の使用を許可する。

---

## 8. Do's and Don'ts

### ✅ Do
- 色・影・角丸は **`@theme` トークンと共通クラス (`.card-puffy` / `.btn-puffy*` 等) 経由** で指定する。
- すべての要素に **ライト / ダーク両方のスタイル** を書く (`dark:` バリアント必須)。
- 新しい UI テキストは **必ず i18n キー化** (`data/lang/ja_JP.json` / `en_US.json` に同一キーを追加し `t('key')` で参照)。日本語ハードコード禁止。
- モーダル・カード・ボタンは §7 の既存パターンをコピーして作る。
- `globals.css` を変更したら **本 DESIGN.md のフロントマターを同じ PR で更新** する。

### ❌ Don't
- TSX / TS / CSS への **HEX 直書き禁止** (例外: Minecraft カラーコード・Discord ブランド色 `#5865F2` 等の「外部サービス固定色」。その場合は行内コメントで理由を明記)。
- **フラットデザイン禁止** — 影なし・角丸なし・単色ベタの要素を新規追加しない。
- **グレーアウト式の disabled 禁止** — 必ず opacity 減色で。
- **新フォント・新カラーパレット・新アニメーションライブラリの無断導入禁止。**
- `animate-bounce` 等の animation shorthand と inline `animationDelay` の併用禁止 (不具合①の再発防止)。
- Tailwind 標準色 (`text-blue-500` 等) を「それっぽいから」で新規採用しない。まずパステルトークンで表現できないか検討する。
- 1 ファイル 300 行超の肥大化禁止 (UI とフックに分割 — 旧憲法 §3-1 を継承)。

---

## 変更管理 (Governance)

1. デザインに関わる変更は、**① `globals.css` → ② 本 `DESIGN.md` → ③ 必要に応じ `docs/design-tokens.json`** の 3 点を同一 PR で更新する。
2. PR テンプレートの「デザイン一貫性チェックリスト」を通過しない PR はマージ不可。
3. CI (`design-lint` ワークフロー) が HEX 直書き・禁止パターンを検出した場合は失敗させる。
4. 本ファイルとコードが矛盾した場合、**コード側を本ファイルに寄せる**ことを原則とする (本ファイルが意図の正)。
