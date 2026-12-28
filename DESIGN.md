---
# ============================================================================
# SectorTail DESIGN.md (English)
# Aligned with the open DESIGN.md specification:
#   - YAML Frontmatter: Machine-readable design tokens (synchronized with globals.css)
#   - Markdown Body   : Human and engineering visual identity rules
# Update frontend/src/app/globals.css, DESIGN.md, DESIGN.ja.md, and
# docs/design-tokens.json together in the same change whenever tokens change.
# ============================================================================
name: "SectorTail UI Design Guidelines"
version: "1.0.0"
meta:
  product: "SectorTail (Integrated Minecraft Server Management Platform)"
  concept: "Intuitive, approachable pastel aesthetics removing intimidation from server administration"
  stack: "Next.js 16 (App Router) / Tailwind CSS v4 / framer-motion / React 19"
  source_of_truth: "frontend/src/app/globals.css @theme block and shared utility classes"
tokens:
  color:
    light:
      pastel-blue: "#BDE0FE"      # Primary accents, buttons, scrollbars, focus rings
      pastel-pink: "#FFC8DD"      # Secondary accents, gradient pairs
      pastel-purple: "#CDB4DB"    # Supplementary accent
      pastel-green: "#B9F0C0"     # Confirmation / save actions
      pastel-yellow: "#FDFFB6"    # Caution / highlight callouts
      page-bg: "#F8FBFF"          # Light mode page background
      card-surface: "#FFFFFF"     # Card surface gradient top (#FFFFFF -> #F6FAFF)
    dark:
      dream-bg: "#2B2D42"         # Dark mode page background
      dream-surface: "#3D3F5A"    # Dark mode card and panel surface
      dream-border: "#5A5C7A"     # Dark mode dividers and borders
      dream-neon-pink: "#FF85A1"  # Pastel neon accent
      dream-neon-blue: "#85C1FF"  # Pastel neon primary equivalent
      dream-neon-purple: "#C085FF"# Pastel neon supplementary accent
      dream-neon-green: "#85FFCA" # Pastel neon success accent
      dream-neon-yellow: "#FFE085"# Pastel neon warning accent
    surfaces:                     # panels, grooves, and edges
      panel: "#EEF5FE light / #2A2C41 dark (panel inside a card)"
      well: "#DDE9F8 light / #1F2033 dark (tab groove, progress bar, dark input)"
      selected: "#FFFFFF light / #4A4D6F dark (selected item inside a groove)"
      selected-ink: "#1D4ED8 light / #A8D4FF dark (text of the selected item)"
      line: "#98BFE8 light / #676A8C dark (edge that separates surfaces)"
    status-dots:
      running: "bg-green-400 animate-pulse"
      stopped: "bg-gray-300"
      starting: "bg-yellow-400 animate-pulse"
      stopping: "bg-orange-400 animate-pulse"
      crashed: "bg-red-500 animate-pulse"
    badge-only-states:
      lost: "purple badge styling in ServerCard STATUS_COLORS"
      installing: "blue badge styling in ServerCard STATUS_COLORS"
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
      ink: "#2B2D42 (text on pastel buttons, both modes)"
      gray-400: "#6E7687 light / #B8BDD6 dark (supporting text)"
      gray-500: "Tailwind default light / #A5ABC6 dark"
      focus: "#6A8DFF light / #85C1FF dark (keyboard focus ring)"
    chart:
      chart-line: "#257DE0 light / #85C1FF dark (charts with one line)"
      chart-grid: "#E3E8F0 light / #565876 dark"
      chart-1..8 light: "#257DE0, #F47230, #00B894, #F2A600, #EE7FAC, #008A17, #6A4CE2, #EC4647"
      chart-1..8 dark: "#338CED, #E76624, #00A888, #D28E05, #E24D8B, #0AAC23, #9887EF, #EB6263"
  typography:
    font-family: "Nunito (next/font/google, latin subset) + Rounded M+ 1c (next/font/local, bundled, Japanese)"
    weights: [500, 700, 800]
    base-scale:
      caption: "text-xs (13px, smallest size allowed)"
      body-sm: "text-sm (15px, standard body & form copy)"
      body: "text-base (17px)"
      title: "text-lg (19px) / text-xl (22px) (card & section titles)"
      display: "text-2xl (26px) and above (page headings, KPI numerals)"
    emphasis: "font-medium for text, font-bold for controls and labels, font-extrabold for headings and KPI metrics"
  spacing:
    unit: "4px (standard Tailwind spacing grid)"
    card-padding: "p-4 to p-6"
    control-padding: "px-3 py-2 / px-4 py-2.5 / px-6 py-3 (buttons)"
  radius:
    card: "rounded-3xl (1.5rem) — .card-puffy"
    control: "rounded-2xl (1rem) — buttons & inputs"
    chip: "rounded-xl (0.75rem)"
    pill: "rounded-full — badges, status indicators, progress"
    special: "rounded-4xl (2rem) / rounded-5xl (2.5rem) — large outer shells only"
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
    hover: "whileHover { scale: 1.05 } (cards 1.02)"
    tap: "whileTap { scale: 0.95 }"
    spring: "type: spring, damping: 25-28, stiffness: 300-320"
    css-keyframes: "bounce-soft / pulse-glow / float / loading-dot (@theme)"
  utilities:
    custom-scrollbar: "8px scrollbar track for long horizontal values such as Java executable paths"
---

# SectorTail UI Design Guidelines (`DESIGN.md`)

> **Language / 言語**: **English** | [日本語 (DESIGN.ja.md)](DESIGN.ja.md)

This document defines the authoritative visual identity for **SectorTail**, kept synchronized with [frontend/src/app/globals.css](frontend/src/app/globals.css) and [docs/design-tokens.json](docs/design-tokens.json). Do not introduce ad-hoc colors, flat surfaces, unapproved fonts, or conflicting layout tokens outside this specification.

---

## 1. Overview (Brand & Style)

SectorTail adopts a yumekawa-inspired (dreamy pastel) visual style across both Light ("Daydream") and Dark ("Twilight") modes:

- **Brand Personality**: Gentle, playful, and approachable—softening system administration with rounded silhouettes and balanced pastel contrast.
- **Tactile Surface Language**: Subtle 3D puffy clay/gloss depth across cards and interactive controls. Strict flat design is prohibited.
- **Primary Brand Marks**: Use [frontend/public/images/logo.svg](frontend/public/images/logo.svg) for general brand contexts, or [frontend/public/images/icon-pwa.svg](frontend/public/images/icon-pwa.svg) when a padded badge silhouette improves foreground contrast.

Both Light and Dark themes must feel cohesive and accessible across every view.

---

## 2. Colors

All application colors come from `@theme` tokens defined in [frontend/src/app/globals.css](frontend/src/app/globals.css) (and mirrored in `frontend/src/lib/designTokens.ts` only for canvas/chart libraries requiring hex values).

### 2.1 Light Mode Palette

| Token | Value | Purpose |
|---|---|---|
| `pastel-blue` | `#BDE0FE` | Primary buttons, focus rings, borders, default scrollbar thumb |
| `pastel-pink` | `#FFC8DD` | Secondary accents and dual-tone gradients |
| `pastel-purple` | `#CDB4DB` | Supplementary accents and force actions |
| `pastel-green` | `#B9F0C0` | Confirmation and save actions |
| `pastel-yellow` | `#FDFFB6` | Caution states and highlights |
| Page background | `#F8FBFF` | Base canvas (`--color-bg`), plus `bg-gradient-light` (`#BDE0FE -> #FFC8DD`, 135deg) |
| Card surface | `#FFFFFF -> #F6FAFF` | Soft vertical gradient on `.card-puffy` |

### 2.2 Dark Mode Palette

| Token | Value | Purpose |
|---|---|---|
| `dream-bg` | `#2B2D42` | Dark page background (`--color-bg`), plus `bg-gradient-dark` (`#2B2D42 -> #3D3F5A`, 135deg) |
| `dream-surface` | `#3D3F5A` | Card and panel surfaces (`#43455E -> #34364C` vertical gradient) |
| `dream-border` | `#5A5C7A` | Borders, dividers, and dark scrollbars |
| `dream-neon-pink` | `#FF85A1` | Desaturated neon pastel accent |
| `dream-neon-blue` | `#85C1FF` | Dark mode primary accent |
| `dream-neon-purple` | `#C085FF` | Dark mode supplementary accent |
| `dream-neon-green` | `#85FFCA` | Dark mode success accent |
| `dream-neon-yellow` | `#FFE085` | Dark mode warning accent |

- Toggle dark mode via `.dark` (`@custom-variant dark (&:where(.dark, .dark *))`) and supply explicit `dark:` styles on all UI elements.
- Reserve `.neon-text` and `.neon-border` sparingly for single focal accents in dark mode.

### 2.3 Semantic Server Statuses

Five states define `.status-dot.<state>` classes in `globals.css`, while `ServerCard` badge styling covers all seven runtime statuses:

| State | `.status-dot` Class (`globals.css`) | Light Badge | Dark Badge |
|---|---|---|---|
| `running` | `animate-pulse bg-green-400` | `bg-green-100 text-green-700` | `bg-green-900/30 text-green-400` |
| `stopped` | `bg-gray-300` | `bg-gray-100 text-gray-500` | `bg-dream-surface text-gray-400` |
| `starting` | `animate-pulse bg-yellow-400` | `bg-yellow-100 text-yellow-700` | `bg-yellow-900/30 text-yellow-400` |
| `stopping` | `animate-pulse bg-orange-400` | `bg-orange-100 text-orange-600` | `bg-orange-900/30 text-orange-400` |
| `crashed` | `animate-pulse bg-red-500` | `bg-red-100 text-red-600` | `bg-red-900/30 text-red-400` |
| `lost` | *(badge-only state)* | `bg-purple-100 text-purple-600` | `bg-purple-900/30 text-purple-400` |
| `installing` | *(badge-only state)* | `bg-blue-100 text-blue-700` | `bg-blue-900/30 text-blue-400` |

### 2.4 Chart Colors

- Use `--chart-line` for a chart with one line and `--chart-grid` for grid lines.
- When servers are compared side by side, use `--chart-1` to `--chart-8` in this order. Neighboring colors stay distinguishable with color vision deficiencies only in this order, so never reorder or repeat them. A server keeps its color when the selection changes.
- Never rely on color alone: add a legend. Never draw a chart with two vertical axes.

### 2.5 Disabled Controls

Avoid flat gray disabled fills. Preserve pastel hue using `disabled:opacity-50` (within 40%–70% as needed) and `disabled:cursor-not-allowed`.

---

## 3. Typography

- **Typeface**: **Nunito** (`next/font/google`, `--font-nunito`) for Latin text and **Rounded M+ 1c** for Japanese (`next/font/local`, `--font-rounded`). The Japanese font is bundled in [frontend/src/app/fonts/](frontend/src/app/fonts/) and built by [scripts/build_ui_fonts.py](scripts/build_ui_fonts.py); rarely used characters live in a second file that browsers fetch only when needed. No unapproved custom UI fonts.
- **Weights**: Only three, each bundled for Japanese as well: `font-medium` (500) for text, `font-bold` (700) for buttons, labels, and names, and `font-extrabold` (800) for headings and key figures. Any other weight makes Japanese and Latin text in one line look uneven, so `check_design.py` rejects it.
- **Monospace**: Use `font-mono` only where every character matters: consoles, logs, commands, code, IDs, and recovery codes. Addresses, file names, dates, and numbers use the UI typeface with `tabular-nums`.

| Level | Utility Classes | Usage |
|---|---|---|
| Caption | `text-xs` (13px) | Badges, timestamps, helper labels. Never go smaller (`check_design.py`) |
| Body Small | `text-sm` (15px) | Standard prose and form labels |
| Body | `text-base` (17px) | Emphasized body copy |
| Title | `text-lg` / `text-xl` + `font-bold` | Card and section headers |
| Display | `text-2xl`+ + `font-extrabold` | Page headings and primary KPIs |

Headings and tab names break between Japanese phrases (`word-break: auto-phrase` in `globals.css`).

Use `text-gray-700`/`text-gray-800` in Light mode and `dark:text-white`/`dark:text-gray-200` in Dark mode (with `gray-400`–`gray-600` / `dark:text-gray-300`–`400` for secondary captions).

---

## 4. Layout & Spacing

- **Screen Composition**: Stack every screen as *result → main action → advanced settings*. Show one primary button (`.btn-puffy`) per area, use `.btn-plain` beside it, put the rest into `ActionMenu`, and move settings that most people never touch into `AdvancedSection`. Its closed heading always lists what is inside, so no feature is hidden.
- **Spacing Grid**: Use Tailwind's 4px grid (`p-2`, `p-4`, `p-6`, `gap-4`, `gap-6`); avoid arbitrary pixel spacing values.
- **Application Shell**: `AppLayout` draws the shared frame (`AppShell`). There are only five destinations, defined in `navConfig.ts`; they appear in the sidebar from `lg:` up and in a bottom tab bar below it. The top bar already shows the page name, so do not repeat it in the content. For pages inside a server, `app/servers/[id]/layout.tsx` keeps the name, state, main action, and tabs in place. Give sticky footers `bottom-tabbar` so the tab bar never covers them.
- **z-index Hierarchy**: Page content < Top bar (`z-30`) < Tab bar (`z-40`) < Standard modals (`z-50`) < Action menus (`z-[55]`) < Nested confirmation modals (`z-[60]`–`z-[70]`) < Navigation/splash/priority modals (`z-[9999]`–`z-[10000]`) < Fullscreen update overlay (`z-[10001]`) < `ReauthModal` (`z-[10020]`) < `Toaster` (`zIndex: 10050`). Component-level details live in [frontend/AGENTS.md](frontend/AGENTS.md) Section 1.

---

## 5. Elevation & Depth

Tactile depth combines shadows, 1px hairline rings, and subtle vertical gradients:

| Token | Visual Role |
|---|---|
| `shadow-puffy` | Light card pastel blue aura and drop shadow |
| `shadow-puffy-pink` | Emphasized pink card elevation |
| `shadow-puffy-dark` | Dark card neon-blue tint and deep shadow |
| `shadow-btn` / `shadow-btn-dark` | Tactile 4px lower lip shadow supporting `active:translate-y-0.5` press feedback |

Apply `.card-row-divider` between stacked rows inside cards.

### Surface Roles

Every area belongs to one of these roles, in both themes. Only buttons that perform an action look raised.

| Role | Class | Use |
|---|---|---|
| Card | `.card-puffy` | Independent block on the page |
| Panel | `.surface-inset` (`bg-panel` for full-width rows) | Groups information inside a card, and holds folded sections |
| Groove | `.surface-groove` | Holds tabs, segmented controls, and progress bars |
| Selected | `bg-selected text-selected-ink` with `ring-line` | Current item inside a groove |
| Edge | `border-line` | Inputs, lists, and nested white panels |

- An edge contrasts with the page and with cards by at least 1.5, and a selected item or its edge contrasts with its groove by at least 1.5. `surfaceContrast.test.ts` reads `globals.css` and checks both themes.
- Never fill a panel with translucent `bg-dream-bg/NN` or `bg-pastel-blue/NN`: they blend into the page. `check_design.py` rejects them.

---

## 6. Shapes & Scrollbars

Maintain organic rounded corners (`rounded-xl` minimum on controls; avoid sharp `rounded-none` boxes):

| Element | Border Radius |
|---|---|
| Cards, modals, major panels | `rounded-3xl` |
| Buttons, inputs, console containers | `rounded-2xl` |
| Chips, table rows, sub-panels | `rounded-xl` |
| Badges, status dots, progress bars | `rounded-full` |
| Large outer decorative frames | `rounded-4xl` / `rounded-5xl` |

Default WebKit scrollbars use `6px` rounded thumbs (`bg-pastel-blue` in light, `bg-dream-border` in dark). Apply `.custom-scrollbar` (`8px` track/thumb in `globals.css`) on wide horizontal fields such as Java executable paths.

---

## 7. Components & Patterns

- **Cards (`.card-puffy`)**: Shared container with `rounded-3xl`, 1px ring shadow, and vertical surface gradient.
- **Buttons (`.btn-puffy*`, `.btn-plain`)**: Pastel gradients in `globals.css`, always with ink text (`text-ink`). Never put white text on a pastel button. The classes live in the `components` layer, so padding and text utilities on the element take effect:
  - `.btn-puffy` (`#BDE0FE -> #A0D4FC`): primary actions
  - `.btn-plain` (white `-> #EAF2FF`): secondary actions beside a primary button
  - `.btn-puffy-pink` (`#FFC8DD -> #FFAECF`): stop / secondary actions
  - `.btn-puffy-danger` (`#FF8FA3 -> #FF6B8A`): destructive actions
  - `.btn-puffy-green` (`#B9F0C0 -> #95E8A0`): save / confirm
  - `.btn-puffy-violet` (`#CDB4F6 -> #B197FC`): force stop / high-caution
  - `.btn-puffy-dark` (`#85C1FF -> #6AAFFF`): dark-mode accent button
  Add new button variants in `globals.css` before using them in TSX components.
- **Modals**: Build new ones with `Dialog`, which slides up from the bottom on phones, keeps the title and buttons in view, and keeps keyboard focus inside. Existing modals use a backdrop `fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4` wrapping `.card-puffy` with Framer Motion `initial={{ scale: 0.9, y: 20, opacity: 0 }}` and `spring` (`damping: 25–28`, `stiffness: 300–320`).
- **Status & Progress**: `.status-dot.<state>` dots and `.progress-bar` (`from-pastel-blue to-pastel-pink`).
- **Console (`.console-window`)**: Exceptionally dark terminal window (`bg-gray-950 text-green-400 font-mono`) for readable server logs.
- **Loading States**: Use `LoadingSpinner` for view loaders and `.loading-dot` + `.loading-dot--1/2/3` classes for splash indicators (never combine shorthand animations with inline `animationDelay`). Respect `prefers-reduced-motion: reduce`.
- **Toasts**: `react-hot-toast` with `16px` border radius and the shared UI font configured in layout.
- **Shared Parts (`frontend/src/components/ui/`)**: Reuse `PageIntro`, `SectionCard`, `EmptyState`, `TabNav`, `SectionNav`, `SegmentedTabs`, `ActionMenu`, `AdvancedSection`, `Dialog`, `Field`, `StepProgress`, `ChoiceCard`, `StatusPill`, `Switch`, `CheckList`, `PasswordInput`, `SearchPickerDialog`, `SettingsSearchBox`, `CopyAddress`, `CopyField`, and `CastImage` before writing a new variant.
- **Switching vs. Acting**: Move between pages or sections with `TabNav` (up to four) or `SectionNav` (five or more; where the row does not fit, it becomes tiles with the icon on top, and every destination stays in view), and switch the view of one page with `SegmentedTabs`. All three sit in a groove, and the inner radius is the outer radius minus the padding. On phones, the tiles of a server belong to the page and scroll under the top bar. Keep `.btn-puffy` for actions, and give it to one main action per group; the rest use `.btn-plain` or `ActionMenu`. Never build tabs that scroll sideways or fold destinations into "More".
- **Arranging a page**: Pages that the reader can rearrange use `ArrangeBar`, `ArrangeFrame`, and `ArrangeActions`. Editing happens on the page itself, with the cards visible but not usable, and the buttons to save or cancel stay at the bottom of the screen.
- **Vector Icons (`YumekawaIcon` & `CountryFlagIcon`)**: Avoid OS emoji inconsistency in Web UI by rendering gradient-filled `YumekawaIcon` tokens (`--yk-*`), `lucide-react` strokes, and `country-flag-icons` flags (falling back to `globe`). External Discord message templates remain exempt for Discord Unicode emoji compatibility.

---

## 8. First-Party Visual Asset Inventory (`frontend/public/images/`)

SectorTail ships **26 first-party vector SVGs** and **15 PNG PWA / Apple Touch icons** (`41` files total in `frontend/public/images/`):

- **Brand & PWA Marks (2 SVGs + 15 PNGs)**: `logo.svg` (primary SectorTail brand emblem), `icon-pwa.svg` (maskable square PWA & favicon mark), Apple Touch icons (`apple-touch-icon-120.png`, `apple-touch-icon-152.png`, `apple-touch-icon-167.png`, `apple-touch-icon-180.png`), maskable PWA icons (`icon-192-maskable.png`, `icon-512-maskable.png`), and standard icons (`icon-72.png`, `icon-96.png`, `icon-128.png`, `icon-144.png`, `icon-192.png`, `icon-256.png`, `icon-384.png`, `icon-512.png`, `icon-1024.png`).
- **UI & Operations Icons (8 SVGs)**: `icon-grass.svg`, `icon-console.svg`, `icon-start.svg`, `icon-stop.svg`, `icon-crashed.svg`, `icon-backup.svg`, `icon-settings.svg`, `icon-discord.svg`.
- **Server Edition Badges (16 SVGs covering all 16 server types)**: `icon-vanilla.svg`, `icon-bedrock.svg`, `icon-forge.svg`, `icon-neoforge.svg`, `icon-fabric.svg`, `icon-paper.svg`, `icon-purpur.svg`, `icon-folia.svg`, `icon-velocity.svg`, `icon-bungeecord.svg`, `icon-waterdogpe.svg`, `icon-viaproxy.svg`, `icon-geyser.svg`, `icon-bedrockconnect.svg`, `icon-mcxboxbroadcast.svg`, `icon-youer.svg`.

- **Mascot Artwork (6 WebP files in `images/cast/`)**: `carry`, `finale`, `point`, `puzzled`, `walker`, `wave`. Use them through `CastImage`, only on first-run, empty, and completion screens. They are **not** covered by the GPL; see [their terms](frontend/public/images/cast/LICENSE.md).

---

## 9. Do's, Don'ts & Governance

- **Do**: Reference `@theme` tokens and shared utility classes; provide both light and `dark:` classes; store every visible string in both `data/lang/en_US.json` and `data/lang/ja_JP.json`; split components exceeding 300 lines (enforced by `check_design.py`) into reusable subcomponents and custom hooks under `frontend/src/hooks/`.
- **Don't**: Hardcode HEX or Tailwind arbitrary colors outside annotated Minecraft/Discord brand constants (`python3 scripts/check_design.py`); introduce sharp/flat elements or gray disabled states; set text smaller than `text-xs`; mix inline `animationDelay` with shorthand `animation`.
- **Synchronization Rule**: Any token update must modify [frontend/src/app/globals.css](frontend/src/app/globals.css), `DESIGN.md`, [DESIGN.ja.md](DESIGN.ja.md), and [docs/design-tokens.json](docs/design-tokens.json) in the same change set.
