# AGENTS.md — AI コーディングエージェントへのデザイン遵守指示

> このファイルは Claude Code / GitHub Copilot / Cursor / Codex 等の
> AI コーディングエージェントが **リポジトリを開いたとき最初に読む指示書** です。
> (Copilot は `.github/copilot-instructions.md`、Cursor は `.cursor/rules` からも本ファイルを参照させてください)

## 絶対ルール (デザイン)

1. **デザインの正は `DESIGN.md`**。UI に関わる変更を行う前に必ず `DESIGN.md` と
   `frontend/src/app/globals.css` を読み、そこに定義されたトークン・共通クラスだけを使うこと。
2. **HEX・色名の直書き禁止**。`bg-[#ff9ec4]`、`style={{ color: '#xxx' }}` などを新規に書かない。
   必要な色は `@theme` トークン (`bg-pastel-blue`, `dark:bg-dream-surface` 等) か
   共通クラス (`.card-puffy`, `.btn-puffy*`) で指定する。
   例外: Minecraft カラーコード・Discord ブランド色などの外部固定色のみ許可 (理由をコメント明記)。
3. **フラットデザイン禁止**。影・角丸 (rounded-xl 以上)・微グラデーションのない要素を新規追加しない。
4. **`dark:` バリアント必須**。新規要素はライト / ダーク両方のスタイルを同時に書く。
5. **Disabled は `opacity` 減色**。無機質なグレーアウト (`bg-gray-300` 等) を使わない。
6. **UI テキストのハードコード禁止**。`data/lang/ja_JP.json` / `en_US.json` に同一キーを追加し、
   `t('key')` で参照する (両言語ファイルの同時更新を忘れない)。
7. **ローディングは `LoadingSpinner` / `loading-dot` を使う**。自作スピナー、
   `animate-bounce` + inline `animationDelay` の組み合わせは禁止。
8. **モーダルは既存パターンをコピー**: オーバーレイ `bg-black/40 backdrop-blur-sm`、
   パネル `.card-puffy` + framer-motion `scale 0.9→1 / y 20→0 / spring(damping 25-28, stiffness 300-320)`。
9. **新しいボタン色が必要なら `globals.css` に `.btn-puffy-*` バリアントを追加** してから使う。
   コンポーネント内での使い捨てグラデーション定義は禁止。
10. **`globals.css` / トークンを変更した場合は、同じ変更セットで `DESIGN.md`
    (と `docs/design-tokens.json`) も更新する。** 片方だけの更新はデザイン破壊とみなす。

## 作業プロセス (AI への出力指示)

- Step 1: 変更方針と対象ファイルを `[New] / [Modify] / [Delete]` で提示する。
- Step 2: 承認後、**変更後ファイルの全量** を出力する。`// ...既存のコード...` 等の省略は絶対禁止。
- 1 ファイル 300 行を超える場合は UI コンポーネントとカスタムフックへ分割する。

## 技術的制約 (旧憲法の継承)

- Next.js 16 App Router: キャッシュは原則 `no-store`。PWA は `@serwist/next` 準拠
  (`navigator.serviceWorker.register` の手動呼び出し禁止)。
- ポート等は `.env` から読む。ハードコード禁止。
- バックエンド: Pydantic v2 / JWT は `joserfc` / ハッシュは `argon2-cffi`。
  (`python-jose`, `passlib` は使用禁止)
- `useEffect` の依存配列・エラーハンドリングを厳密にレビューし、無限リトライを防止する。
