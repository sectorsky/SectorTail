---
# ============================================================================
# SectorTail DESIGN.ja.md (日本語)
# DESIGN.md 仕様に準拠したデザイン定義書:
#   - YAML フロントマター: 機械可読デザイントークン (globals.css と同期)
#   - Markdown 本文      : 人間および実装者が参照する設計原則とルール
# frontend/src/app/globals.css、DESIGN.md、DESIGN.ja.md、
# docs/design-tokens.json はトークン変更時に必ず同一変更内で同期してください。
# ============================================================================
name: "SectorTail UI デザインガイドライン"
version: "1.0.0"
meta:
  product: "SectorTail (Minecraft サーバー統合管理プラットフォーム)"
  concept: "専門知識不要で直感的かつ親しみやすいサーバー運用を支えるパステルデザイン"
  stack: "Next.js 16 (App Router) / Tailwind CSS v4 / framer-motion / React 19"
  source_of_truth: "frontend/src/app/globals.css の @theme ブロックと共通クラス群"
tokens:
  color:
    light:
      pastel-blue: "#BDE0FE"      # プライマリ・ボタン・枠線・既定スクロールバー
      pastel-pink: "#FFC8DD"      # セカンダリ・グラデーション対
      pastel-purple: "#CDB4DB"    # 補助アクセント
      pastel-green: "#B9F0C0"     # 保存・確定アクション
      pastel-yellow: "#FDFFB6"    # 注意・ハイライト
      page-bg: "#F8FBFF"          # ライトモード背景
      card-surface: "#FFFFFF"     # カード面上端 (#FFFFFF -> #F6FAFF グラデ)
    dark:
      dream-bg: "#2B2D42"         # ダークモードページ背景
      dream-surface: "#3D3F5A"    # ダークモードカード・パネル面
      dream-border: "#5A5C7A"     # ダークモード境界線
      dream-neon-pink: "#FF85A1"  # ネオンパステルアクセント
      dream-neon-blue: "#85C1FF"  # ダークモードプライマリ相当
      dream-neon-purple: "#C085FF"# ネオンパステル補助
      dream-neon-green: "#85FFCA" # ネオンパステル成功
      dream-neon-yellow: "#FFE085"# ネオンパステル警告
    surfaces:                     # 溝・囲み・境界線
      panel: "#EEF5FE light / #2A2C41 dark (カード内の囲み)"
      well: "#DDE9F8 light / #1F2033 dark (タブの溝・進捗バー・ダークの入力欄)"
      selected: "#FFFFFF light / #4A4D6F dark (溝の中で選択中の項目)"
      selected-ink: "#1D4ED8 light / #A8D4FF dark (選択中の項目の文字)"
      line: "#98BFE8 light / #676A8C dark (面を見分けるための縁)"
    status-dots:
      running: "bg-green-400 animate-pulse"
      stopped: "bg-gray-300"
      starting: "bg-yellow-400 animate-pulse"
      stopping: "bg-orange-400 animate-pulse"
      crashed: "bg-red-500 animate-pulse"
    badge-only-states:
      lost: "ServerCard STATUS_COLORS 上の紫系バッジ配色"
      installing: "ServerCard STATUS_COLORS 上の青系バッジ配色"
    icon-tones:
      yk-blue: "--yk-blue-from -> --yk-blue-to (#d8eeff->#8ecae6 light / #a8d4ff->#5ba4ff dark)"
      yk-pink: "--yk-pink-from -> --yk-pink-to (#ffe0ec->#ff9ebb light / #ffabc2->#ff6b93 dark)"
      yk-purple: "--yk-purple-from -> --yk-purple-to (#e6d6f5->#b392e0 light / #d8b4ff->#a366ff dark)"
      yk-green: "--yk-green-from -> --yk-green-to (#d4f8da->#7fd88b light / #adffdc->#4ce0a0 dark)"
      yk-yellow: "--yk-yellow-from -> --yk-yellow-to (#fff9c4->#f7c948 light / #ffeb99->#f5b82e dark)"
      yk-danger: "--yk-danger-from -> --yk-danger-to (#ffc2cd->#ff6b8a light / #ff99ac->#ff4d6d dark)"
      yk-neutral: "--yk-neutral-from -> --yk-neutral-to (#e2e8f0->#94a3b8 light / #94a3b8->#64748b dark)"
      yk-gloss: "--yk-gloss (rgba(255,255,255,0.72) light / 0.45 dark)"
    text:
      ink: "#2B2D42 (パステルボタンの文字、両モード共通)"
      gray-400: "#6E7687 light / #B8BDD6 dark (補助テキスト)"
      gray-500: "Tailwind 標準 light / #A5ABC6 dark"
      focus: "#6A8DFF light / #85C1FF dark (キーボード操作時のフォーカス枠)"
    chart:
      chart-line: "#257DE0 light / #85C1FF dark (線が 1 本のグラフ)"
      chart-grid: "#E3E8F0 light / #565876 dark"
      chart-1..8 light: "#257DE0, #F47230, #00B894, #F2A600, #EE7FAC, #008A17, #6A4CE2, #EC4647"
      chart-1..8 dark: "#338CED, #E76624, #00A888, #D28E05, #E24D8B, #0AAC23, #9887EF, #EB6263"
  typography:
    font-family: "Nunito (next/font/google, latin subset) + Rounded M+ 1c (next/font/local, 同梱, 和文)"
    weights: [500, 700, 800]
    base-scale:
      caption: "text-xs (13px、使用できる最小サイズ)"
      body-sm: "text-sm (15px、標準本文・フォームラベル)"
      body: "text-base (17px)"
      title: "text-lg (19px) / text-xl (22px) (カード・セクション見出し)"
      display: "text-2xl (26px) 以上 (ページ見出し・KPI 数値)"
    emphasis: "文章は font-medium、操作とラベルは font-bold、見出しと KPI 数値は font-extrabold"
  spacing:
    unit: "4px (Tailwind 標準スペーシング単位)"
    card-padding: "p-4 〜 p-6"
    control-padding: "px-3 py-2 / px-4 py-2.5 / px-6 py-3 (ボタン)"
  radius:
    card: "rounded-3xl (1.5rem) — .card-puffy"
    control: "rounded-2xl (1rem) — ボタン・入力欄"
    chip: "rounded-xl (0.75rem)"
    pill: "rounded-full — バッジ・状態ドット・プログレスバー"
    special: "rounded-4xl (2rem) / rounded-5xl (2.5rem) — 大型外枠のみ"
  elevation:
    shadow-puffy: "0 8px 32px rgba(189,224,254,.4), 0 2px 8px rgba(0,0,0,.08)"
    shadow-puffy-pink: "0 8px 32px rgba(255,200,221,.4), 0 2px 8px rgba(0,0,0,.08)"
    shadow-puffy-dark: "0 8px 32px rgba(132,193,255,.15), 0 2px 8px rgba(0,0,0,.4)"
    shadow-btn: "0 4px 0 rgba(0,0,0,.15), 0 8px 20px rgba(0,0,0,.1)"
    shadow-btn-dark: "0 4px 0 rgba(0,0,0,.5), 0 8px 20px rgba(132,193,255,.2)"
  motion:
    library: "framer-motion"
    modal-enter: "initial { scale: 0.9, y: 20, opacity: 0 } -> animate { scale: 1, y: 0, opacity: 1 }"
    fade: "opacity 0 -> 1 (duration 0.2)"
    hover: "whileHover { scale: 1.05 } (カード類は 1.02)"
    tap: "whileTap { scale: 0.95 }"
    spring: "type: spring, damping: 25-28, stiffness: 300-320"
    css-keyframes: "bounce-soft / pulse-glow / float / loading-dot (@theme 定義)"
  utilities:
    custom-scrollbar: "Java 実行パス等の横長文字列を操作しやすくする 8px スクロールバー"
---

# SectorTail UI デザインガイドライン (`DESIGN.ja.md`)

> **Language / 言語**: [English (DESIGN.md)](DESIGN.md) | **日本語**

本ファイルは [frontend/src/app/globals.css](frontend/src/app/globals.css) および [docs/design-tokens.json](docs/design-tokens.json) と同期される **SectorTail** の視覚デザイン定義書です。未承認の色・フラット表現・フォント・独自トークンを無断導入しないでください。

---

## 1. 概要（ブランドとスタイル）

SectorTail はライトモード（「白昼の夢」）とダークモード（「トワイライトの夢」）の双方で一貫したゆめかわ調のパステルデザインを採用しています。

- **ブランドパーソナリティ**: やさしく親しみやすい丸みとパステル配色により、サーバー運用の心理的ハードルを下げます。
- **質感規定**: クレイモーフ／グロス調の立体感（微グラデーション・影・1px リング）を基本とし、完全フラットデザインは禁止します。
- **ブランドマーク**: 通常画面は [frontend/public/images/logo.svg](frontend/public/images/logo.svg)、背景同化を避けたいバッジ用途には [frontend/public/images/icon-pwa.svg](frontend/public/images/icon-pwa.svg) を使用します。

ライト／ダークのどちらに切り替えても視認性と統一感が保たれることを品質基準とします。

---

## 2. カラーシステム

アプリケーション全体の配色は [frontend/src/app/globals.css](frontend/src/app/globals.css) の `@theme` トークンを正とします（グラフ・コードエディタ等で HEX 値が必須の領域のみ `frontend/src/lib/designTokens.ts` 経由でミラー参照します）。

### 2.1 ライトモード配色

| トークン名 | 値 | 用途 |
|---|---|---|
| `pastel-blue` | `#BDE0FE` | プライマリボタン、フォーカス枠、境界線、標準スクロールバー |
| `pastel-pink` | `#FFC8DD` | セカンダリアクセント、グラデーション対色 |
| `pastel-purple` | `#CDB4DB` | 補助アクセント、強制停止等の強操作 |
| `pastel-green` | `#B9F0C0` | 保存・確定系アクション |
| `pastel-yellow` | `#FDFFB6` | 注意喚起・ハイライト |
| ページ背景 | `#F8FBFF` | 既定キャンバス (`--color-bg`) および `bg-gradient-light` (`#BDE0FE -> #FFC8DD`, 135deg) |
| カード面 | `#FFFFFF -> #F6FAFF` | `.card-puffy` の微縦グラデーション |

### 2.2 ダークモード配色

| トークン名 | 値 | 用途 |
|---|---|---|
| `dream-bg` | `#2B2D42` | ダークモードページ背景 (`--color-bg`) および `bg-gradient-dark` (`#2B2D42 -> #3D3F5A`, 135deg) |
| `dream-surface` | `#3D3F5A` | カード・パネル面 (`#43455E -> #34364C` の微グラデ) |
| `dream-border` | `#5A5C7A` | 境界線、区切り線、ダークモードスクロールバー |
| `dream-neon-pink` | `#FF85A1` | 彩度を抑えたネオンパステルアクセント |
| `dream-neon-blue` | `#85C1FF` | ダークモードのプライマリ相当色 |
| `dream-neon-purple` | `#C085FF` | ダークモード補助アクセント |
| `dream-neon-green` | `#85FFCA` | ダークモード成功アクセント |
| `dream-neon-yellow` | `#FFE085` | ダークモード警告アクセント |

- ダークモードは `.dark` クラス（`@custom-variant dark (&:where(.dark, .dark *))`）で制御し、全 UI 要素に `dark:` バリアントを併記します。
- 発光スタイル `.neon-text`・`.neon-border` の使用は画面内で強調したい要点のみに留めます。

### 2.3 セマンティックステータス配色

`globals.css` には 5 状態の `.status-dot.<state>` クラスが定義され、`ServerCard` のバッジ群は全 7 状態をカバーします:

| 状態 | `.status-dot` 定義 (`globals.css`) | ライトバッジ | ダークバッジ |
|---|---|---|---|
| `running` | `animate-pulse bg-green-400` | `bg-green-100 text-green-700` | `bg-green-900/30 text-green-400` |
| `stopped` | `bg-gray-300` | `bg-gray-100 text-gray-500` | `bg-dream-surface text-gray-400` |
| `starting` | `animate-pulse bg-yellow-400` | `bg-yellow-100 text-yellow-700` | `bg-yellow-900/30 text-yellow-400` |
| `stopping` | `animate-pulse bg-orange-400` | `bg-orange-100 text-orange-600` | `bg-orange-900/30 text-orange-400` |
| `crashed` | `animate-pulse bg-red-500` | `bg-red-100 text-red-600` | `bg-red-900/30 text-red-400` |
| `lost` | *(バッジ表示専用状態)* | `bg-purple-100 text-purple-600` | `bg-purple-900/30 text-purple-400` |
| `installing` | *(バッジ表示専用状態)* | `bg-blue-100 text-blue-700` | `bg-blue-900/30 text-blue-400` |

### 2.4 グラフの配色

- 線が 1 本のグラフには `--chart-line`、目盛り線には `--chart-grid` を使います。
- サーバーを並べて比べるときは `--chart-1` から `--chart-8` までをこの順に使います。色覚の違いがあっても隣り合う色を見分けられる順番のため、入れ替えや使い回しはしません。色はサーバーごとに固定し、絞り込みで変えません。
- 色だけに頼らず、凡例を付けます。縦軸が 2 つあるグラフは作りません。

### 2.5 無効化 (Disabled) 表現

無機質なグレー塗りつぶしは禁止です。パステルの色相を残したまま `disabled:opacity-50`（用途に応じて 40%〜70%）と `disabled:cursor-not-allowed` で減色表現します。

---

## 3. タイポグラフィ

- **フォントファミリ**: 欧文は **Nunito**（`next/font/google`、`--font-nunito`）、和文は **Rounded M+ 1c**（`next/font/local`、`--font-rounded`）です。和文書体は [frontend/src/app/fonts/](frontend/src/app/fonts/) に同梱し、[scripts/build_ui_fonts.py](scripts/build_ui_fonts.py) で生成します。使用頻度の低い文字は別ファイルに分け、必要なときだけブラウザが取得します。他書体の無断追加は禁止です。
- **フォントウェイト**: 和文にも同梱している 3 段階だけを使います。文章は `font-medium`（500）、ボタン・ラベル・名前は `font-bold`（700）、見出しと主要な数値は `font-extrabold`（800）です。ほかの太さは 1 行の中で和文と英数字の太さがそろわないため、`check_design.py` で禁止しています。
- **等幅フォント**: `font-mono` は、1 文字ずつの並びに意味があるもの（コンソール・ログ・コマンド・コード・ID・回復コード）だけに使います。接続先・ファイル名・日時・数値は、UI の書体に `tabular-nums` を付けて表示します。

| レベル | 指定クラス | 用途 |
|---|---|---|
| Caption | `text-xs`（13px） | バッジ、日時、補助ラベル。これより小さくしない（`check_design.py` で検査） |
| Body Small | `text-sm`（15px） | 標準本文・フォーム入力・ラベル |
| Body | `text-base`（17px） | 強調したい本文 |
| Title | `text-lg` / `text-xl` + `font-bold` | カード・セクション見出し |
| Display | `text-2xl` 以上 + `font-extrabold` | ページ見出し・KPI 指標数値 |

見出しとタブの名前は、`globals.css` の `word-break: auto-phrase` により文節の区切りで改行します。

文字色はライトで `text-gray-700`/`text-gray-800`、ダークで `dark:text-white`/`dark:text-gray-200`（補助は `gray-400`〜`gray-600` / `dark:text-gray-300`〜`400`）を使用します。

---

## 4. レイアウトとスペーシング

- **画面の組み立て**: どの画面も「結論 → 主な操作 → くわしい設定」の順に重ねます。主ボタン（`.btn-puffy`）は 1 つの領域に 1 つとし、並べる操作は `.btn-plain`、残りは `ActionMenu`、多くの人が触らない設定は `AdvancedSection` に入れます。閉じた見出しには必ず中の項目名を示し、機能を隠しません。
- **スペーシンググリッド**: Tailwind の 4px グリッド（`p-2`, `p-4`, `p-6`, `gap-4`, `gap-6`）を使用し、端数 px 指定を避けます。
- **画面シェル**: `AppLayout` が共通の枠（`AppShell`）を描画します。行き先は `navConfig.ts` で定義する 5 つだけとし、`lg:` 以上ではサイドバー、それ未満では画面下のタブバーに表示します。画面名は上部バーに出すため、本文には繰り返しません。サーバー内の画面は `app/servers/[id]/layout.tsx` が名前・状態・主な操作・タブを固定表示します。追従表示する要素の下端には `bottom-tabbar` を使い、タブバーに隠れないようにします。
- **z-index 階層**: 本文 < 上部バー (`z-30`) < タブバー (`z-40`) < 標準モーダル (`z-50`) < 操作メニュー (`z-[55]`) < ネスト確認モーダル (`z-[60]`〜`z-[70]`) < 画面遷移・スプラッシュ・高優先モーダル (`z-[9999]`〜`z-[10000]`) < 全画面更新オーバーレイ (`z-[10001]`) < `ReauthModal` (`z-[10020]`) < `Toaster` (`zIndex: 10050`)。対象コンポーネントの詳細は [frontend/AGENTS.ja.md](frontend/AGENTS.ja.md) 第 1 節を参照してください。

---

## 5. 奥行き・影・立体感

立体感は「落ち影」「1px リング」「微縦グラデーション」の組み合わせで構築します:

| トークン | 役割 |
|---|---|
| `shadow-puffy` | ライトカード用パステルブルー発光＋落ち影 |
| `shadow-puffy-pink` | ピンク強調カード用シャドウ |
| `shadow-puffy-dark` | ダークカード用ネオンブルー微発光＋深い影 |
| `shadow-btn` / `shadow-btn-dark` | ボタン下端 4px の押下感 (`active:translate-y-0.5` と連動) |

カード内の行要素境界には `.card-row-divider` を使用します。

### 面の役割

どの領域も、両テーマで次のいずれかの役割に当てはめます。浮いて見せるのは、操作を実行するボタンだけです。

| 役割 | クラス | 用途 |
|---|---|---|
| カード | `.card-puffy` | 画面に置く独立したまとまり |
| 囲み | `.surface-inset`（幅いっぱいの行は `bg-panel`） | カードの中で情報をまとめる。折りたたみの入れ物 |
| 溝 | `.surface-groove` | タブ・切り替え・進捗バーの入れ物 |
| 選択中 | `bg-selected text-selected-ink` と `ring-line` | 溝の中で選択中の項目 |
| 縁 | `border-line` | 入力欄・一覧・カード内の白い囲み |

- 縁は画面の背景とカードの両方に対して 1.5 以上、選択中の項目はその面か縁が溝に対して 1.5 以上のコントラスト比にします。`surfaceContrast.test.ts` が `globals.css` を読み、両テーマを検査します。
- 囲みを半透明の `bg-dream-bg/NN` や `bg-pastel-blue/NN` で塗りません。画面の背景に紛れるため、`check_design.py` で禁止しています。

---

## 6. 形状言語とスクロールバー

角の丸い有機的なフォルム（`rounded-xl` 以上。直角 `rounded-none` は原則禁止）を維持します:

| 要素種別 | 角丸指定 |
|---|---|
| カード・モーダル・大パネル | `rounded-3xl` |
| ボタン・入力欄・コンソール窓 | `rounded-2xl` |
| チップ・テーブル行・小パネル | `rounded-xl` |
| バッジ・状態ドット・プログレスバー | `rounded-full` |
| 大型外枠コンテナ | `rounded-4xl` / `rounded-5xl` |

標準スクロールバーは `6px`・丸端（ライト: `bg-pastel-blue`、ダーク: `bg-dream-border`）です。Java 実行パス等の横スクロール領域には `globals.css` の `.custom-scrollbar`（`8px` 幅）を適用します。

---

## 7. コンポーネント設計パターン

- **カード (`.card-puffy`)**: `rounded-3xl`、1px リング、縦方向微グラデーションを備える共通コンテナ。
- **ボタン (`.btn-puffy*`・`.btn-plain`)**: `globals.css` に定義されたパステルグラデーションです。文字は常に濃い色（`text-ink`）とし、パステル面に白文字を置きません。`components` レイヤーで定義しているため、要素に書いた余白や文字のユーティリティが優先されます:
  - `.btn-puffy`（`#BDE0FE -> #A0D4FC`）: 標準主操作
  - `.btn-plain`（白 `-> #EAF2FF`）: 主ボタンに並べる副操作
  - `.btn-puffy-pink`（`#FFC8DD -> #FFAECF`）: 停止・副操作
  - `.btn-puffy-danger`（`#FF8FA3 -> #FF6B8A`）: 削除等の危険操作
  - `.btn-puffy-green`（`#B9F0C0 -> #95E8A0`）: 保存・確定
  - `.btn-puffy-violet`（`#CDB4F6 -> #B197FC`）: 強制停止等の強警告
  - `.btn-puffy-dark`（`#85C1FF -> #6AAFFF`）: ダークコンテキスト用
  新しい配色ボタンが必要な場合は必ず先に `globals.css` へバリアントを追加してください。
- **モーダル**: 新しく作る場合は `Dialog` を使います（スマホでは下から表示し、題名と操作ボタンを常に見せ、キーボードの選択を中に保つ）。既存のモーダルは、背景オーバーレイ `fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4` 内に `.card-puffy` を配置し、Framer Motion の `initial={{ scale: 0.9, y: 20, opacity: 0 }}` とスプリング（`damping: 25–28`, `stiffness: 300–320`）で開閉します。
- **状態ドット・進捗**: `.status-dot.<state>` と `.progress-bar`（`from-pastel-blue to-pastel-pink`）。
- **コンソール窓 (`.console-window`)**: ログ可読性のため例外的に暗色端末スタイル（`bg-gray-950 text-green-400 font-mono`）を採用する領域です。
- **ローディング表示**: `LoadingSpinner` およびスプラッシュ用の `.loading-dot` + `.loading-dot--1/2/3` クラスを使用し、`animation` shorthand とインライン `animationDelay` を混在させません。`prefers-reduced-motion: reduce` 対応を維持します。
- **トースト通知**: `react-hot-toast`（角丸 `16px` + 共通 UI 書体）。
- **共通部品 (`frontend/src/components/ui/`)**: 新しく作る前に `PageIntro`・`SectionCard`・`EmptyState`・`TabNav`・`SectionNav`・`SegmentedTabs`・`ActionMenu`・`AdvancedSection`・`Dialog`・`Field`・`StepProgress`・`ChoiceCard`・`StatusPill`・`Switch`・`CheckList`・`PasswordInput`・`SearchPickerDialog`・`SettingsSearchBox`・`CopyAddress`・`CopyField`・`CastImage` を使います。
- **切り替えと操作の見分け**: 画面や区分の移動は `TabNav`（4 つまで）か `SectionNav`（5 つ以上。収まらない幅ではアイコンを上に置いたタイルになり、すべての行き先を常に見せる）、同じ画面の表示の切り替えは `SegmentedTabs` を使います。3 つとも溝の中に置き、中の角丸は「外側の角丸 − 余白」にそろえます。スマホのサーバー内のタイルは本文の一部とし、上部バーの下へスクロールさせます。`.btn-puffy` は操作だけに使い、1 か所に並べるときは主な操作 1 つに限って、残りは `.btn-plain` か `ActionMenu` にします。横スクロールするタブと、行き先を「ほか」にまとめるタブは作りません。
- **配置の編集**: 利用者が並べ替えられる画面では、`ArrangeBar`・`ArrangeFrame`・`ArrangeActions` を使います。編集は画面の上で行い、中身は見えるが操作できない状態にします。保存とキャンセルは、画面の下に固定します。
- **ベクターアイコン (`YumekawaIcon` / `CountryFlagIcon`)**: 環境差による絵文字崩れを避けるため、UI 上の絵文字は使用せず `--yk-*` トークン参照 SVG（`YumekawaIcon`）、`lucide-react`、および `country-flag-icons`（未定義時は `globe` フォールバック）を使用します。外部 Discord Bot / Webhook テンプレートのみ Unicode 絵文字を例外許可します。

---

## 8. 同梱ビジュアルアセット一覧 (`frontend/public/images/`)

`frontend/public/images/` には **26 種の一次創作 SVG** と **15 種の PNG PWA / Apple Touch アイコン**（計 `41` ファイル）を同梱しています:

- **ブランド・PWA マーク (SVG 2 種 + PNG 15 種)**: `logo.svg`（公式ブランドエンブレム）、`icon-pwa.svg`（マスク対応スクエア PWA／favicon アイコン）、Apple Touch アイコン（`apple-touch-icon-120.png`, `apple-touch-icon-152.png`, `apple-touch-icon-167.png`, `apple-touch-icon-180.png`）、マスク対応 PWA アイコン（`icon-192-maskable.png`, `icon-512-maskable.png`）、および標準アイコン群（`icon-72.png`, `icon-96.png`, `icon-128.png`, `icon-144.png`, `icon-192.png`, `icon-256.png`, `icon-384.png`, `icon-512.png`, `icon-1024.png`）。
- **UI・操作アイコン (SVG 8 種)**: `icon-grass.svg`, `icon-console.svg`, `icon-start.svg`, `icon-stop.svg`, `icon-crashed.svg`, `icon-backup.svg`, `icon-settings.svg`, `icon-discord.svg`。
- **対応 16 サーバーエディションバッジ (SVG 16 種)**: `icon-vanilla.svg`, `icon-bedrock.svg`, `icon-forge.svg`, `icon-neoforge.svg`, `icon-fabric.svg`, `icon-paper.svg`, `icon-purpur.svg`, `icon-folia.svg`, `icon-velocity.svg`, `icon-bungeecord.svg`, `icon-waterdogpe.svg`, `icon-viaproxy.svg`, `icon-geyser.svg`, `icon-bedrockconnect.svg`, `icon-mcxboxbroadcast.svg`, `icon-youer.svg`。

- **キャラクター画像 (`images/cast/` の WebP 6 点)**: `carry`、`finale`、`point`、`puzzled`、`walker`、`wave`。`CastImage` を通して、初回案内・空の画面・完了画面だけで使います。GPL の対象外です。[利用条件](frontend/public/images/cast/LICENSE.ja.md) を参照してください。

---

## 9. 遵守事項と変更管理

- **遵守 (Do)**: `@theme` トークン・共通クラスを使い、ライト／ダーク両対応（`dark:`）と日英 `data/lang/` i18n キー化を徹底し、300 行を超える UI（`check_design.py` で検査）は `frontend/src/hooks/` へフック分割します。
- **禁止 (Don't)**: 外部ブランド固定色以外の HEX 直書き・Tailwind 任意色クラス（`python3 scripts/check_design.py` で検出）、フラット表現、灰色塗りつぶし Disabled、`text-xs` より小さい文字、shorthand `animation` とインライン `animationDelay` の併用を禁止します。
- **同期ルール**: デザイントークンを変更する場合は [frontend/src/app/globals.css](frontend/src/app/globals.css)、[DESIGN.md](DESIGN.md)、`DESIGN.ja.md`、[docs/design-tokens.json](docs/design-tokens.json) を同一変更セットで更新してください。
