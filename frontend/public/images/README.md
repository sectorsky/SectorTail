# Icon Assets

Pure SVG vector icons styled with the SectorTail Yumekawa pastel palette and soft shadows (free of OS-dependent emoji `<text>` glyphs). Reference specifications for icon motifs:

## icon-grass.svg
**Prompt**: 3D puffy icon of Minecraft grass block, soft clay style, pastel green #7EC850, glossy finish, isometric, isolated on white background

## icon-paper.svg
**Prompt**: 3D puffy icon of paper scroll, pastel blue, glossy finish, rounded corners, isolated on white background

## icon-forge.svg
**Prompt**: 3D puffy icon of glowing orange cogwheel, pastel orange, glossy finish, metallic look, isolated on white background

## icon-fabric.svg
**Prompt**: 3D puffy icon of fabric weave pattern, pastel purple, soft clay style, glossy finish, isolated on white background

## icon-bedrock.svg
**Prompt**: 3D puffy icon of Minecraft bedrock block, grey stone style, pastel, glossy finish, isometric, isolated on white background

## icon-vanilla.svg
**Prompt**: 3D puffy icon of Minecraft vanilla block, soft pastel yellow, clay style, glossy finish, isolated on white background

## icon-start.svg
**Prompt**: 3D puffy play button icon, pastel green #B9F0C0, glossy finish, rounded, isolated on white background

## icon-stop.svg
**Prompt**: 3D puffy stop button icon, pastel pink #FFC8DD, glossy finish, rounded, isolated on white background

## icon-settings.svg
**Prompt**: 3D puffy gear/settings icon, pastel blue #BDE0FE, glossy finish, soft clay style, isolated on white background

## icon-discord.svg
**Prompt**: 3D puffy Discord logo icon, pastel purple, glossy finish, rounded, isolated on white background

## icon-backup.svg
**Prompt**: 3D puffy floppy disk / save icon, pastel blue, soft clay style, glossy finish, isolated on white background

## icon-console.svg
**Prompt**: 3D puffy terminal/console icon, dark pastel, glossy finish, neon green text, isolated on white background

## icon-pwa.svg
**Prompt**: 3D puffy rocket icon, pastel blue sky, glossy finish, kawaii style, isolated on white background

## icon-crashed.svg
**Prompt**: 3D puffy warning/explosion icon, pastel red, glossy finish, soft clay style, isolated on white background


---

## PWA アイコン PNG 群 (2026-08-31 追加)

`logo.svg` を元に、DESIGN.md のブランドグラデーション (#BDE0FE → #FFC8DD, 135deg) 背景付きで生成。
いずれも正方形キャンバス中央配置。再生成が必要な場合は `logo.svg` から同規則で出力すること。

| ファイル | 用途 |
|---|---|
| `icon-72/96/128/144/192/256/384/512/1024.png` | manifest `purpose: "any"` (ロゴ比率 82%) |
| `icon-192-maskable.png` / `icon-512-maskable.png` | manifest `purpose: "maskable"` (ロゴ比率 62%、セーフゾーン確保) |
| `apple-touch-icon-120/152/167/180.png` | iOS ホーム画面追加用 (iOS は SVG 非対応のため PNG 必須) |

---

## PWA アイコン PNG 群 再生成 (2026-08-31 差し替え)

旧グラデ背景 (#BDE0FE → #FFC8DD) ではロゴ (同系パステル) が背景に溶け込み視認性不足だったため、
背景をブランドのダークトークン由来の微弱縦グラデ (#43455E → #2B2D42) に変更して再生成。
ロゴ本体の配色は logo.svg 定義のまま無変更。`any` はロゴ比率 82%、`maskable` は 62% (全面不透明背景)、
apple-touch-icon は 80% で不透明背景込み。
