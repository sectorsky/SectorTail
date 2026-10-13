> [!IMPORTANT]
> **外部貢献に関する重要なお知らせ / Important Notice on External Contributions**
> 
> 本プロジェクトでは、コードベース全体の著作権一元管理方針に基づき、外部からのコード Pull Request は原則としてマージを行わずクローズいたします。
> ご提案やバグ報告・ディスカッションは Issues にて歓迎しております。詳細は [CONTRIBUTING.md](CONTRIBUTING.md) をご確認ください。
> 
> Under our copyright stewardship policy, external code Pull Requests are not merged directly and will be closed. We warmly welcome bug reports and proposals via Issues. Please review [CONTRIBUTING.md](CONTRIBUTING.md) for details.

## 変更内容

<!-- 何を・なぜ変更したか簡潔に -->

## デザイン一貫性チェックリスト (Yumekawa / DESIGN.md 準拠)

UI に関わる変更を含む場合、**すべてチェックが付かない PR はマージできません**。
該当しない場合は「UI 変更なし」にチェックしてください。

- [ ] UI 変更なし (バックエンドのみ等)
- [ ] `DESIGN.md` と `frontend/src/app/globals.css` を読み、定義済みトークン/共通クラスのみ使用した
- [ ] TSX/TS/CSS に新規の HEX 直書き・任意色クラス (`bg-[#...]` 等) がない
- [ ] 新規要素に `dark:` バリアント (ライト/ダーク両対応) がある
- [ ] 角丸は `rounded-xl` 以上、影 (`shadow-puffy`/`shadow-btn` 系) がありフラットでない
- [ ] Disabled 表現は `disabled:opacity-*` による減色である (グレーアウトしていない)
- [ ] UI テキストは i18n キー化され、`ja_JP.json` / `en_US.json` の両方に追加した
- [ ] ローディングは `LoadingSpinner` / `loading-dot` を使用した (自作していない)
- [ ] モーダルは標準パターン (`.card-puffy` + spring アニメーション) に従った
- [ ] 新規ボタン色は `globals.css` に `.btn-puffy-*` バリアントとして追加した
- [ ] `globals.css` / トークンを変更した場合、`DESIGN.md` と `docs/design-tokens.json` を同一 PR で更新した
- [ ] ライト / ダーク両モードで目視確認した (スクリーンショット推奨)

## スクリーンショット (UI 変更時)

| ライト | ダーク |
|---|---|
| <!-- before/after --> | <!-- before/after --> |
