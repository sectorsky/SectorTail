> [!IMPORTANT]
> **Notice on External Contributions / 外部貢献に関する重要なお知らせ**
>
> Under SectorTail's copyright stewardship policy, external code Pull Requests are not merged directly and will be closed. We warmly welcome bug reports, design discussions, and feature proposals via Issues. See [CONTRIBUTING.md](../CONTRIBUTING.md) for details.
>
> 本プロジェクトではコードベース全体の著作権一元管理方針に基づき、外部からのコード Pull Request は原則としてマージを行わずクローズいたします。バグ報告や機能提案・議論は Issues にて歓迎しております。詳細は [CONTRIBUTING.ja.md](../CONTRIBUTING.ja.md) をご確認ください。

## Summary / 変更内容

<!-- Concise explanation of what changed and why / 何を・なぜ変更したか簡潔に記述 -->

## Verification Checklist / 確認チェックリスト

All applicable items must be checked before merging (`UI 変更なし / Backend-docs only` may skip frontend-specific UI checks).  
マージ前に該当項目をすべて確認してください（UI を含まない場合は先頭にチェックし、UI 専用項目を省略可）。

- [ ] No UI changes (backend, scripts, or docs only) / UI 変更なし（バックエンド・スクリプト・文書のみ）
- [ ] Reviewed `DESIGN.md` (`DESIGN.ja.md`) and `frontend/src/app/globals.css`; used `@theme` tokens and shared `.card-puffy` / `.btn-puffy*` classes only
- [ ] No hardcoded HEX or arbitrary color classes in TS/TSX/CSS (`python3 scripts/check_design.py` passes)
- [ ] Both light and dark (`dark:`) styles verified, with rounded corners (`rounded-xl`+) and depth
- [ ] Disabled states use `disabled:opacity-*` rather than flat gray fills
- [ ] All user-facing strings use symmetric i18n keys in `data/lang/en_US.json` and `data/lang/ja_JP.json` (`python3 scripts/check_i18n.py` passes)
- [ ] Loading states use `LoadingSpinner` or `.loading-dot`; modals follow standard overlay/spring conventions
- [ ] Token changes in `globals.css` are synchronized across `DESIGN.md`, `DESIGN.ja.md`, and `docs/design-tokens.json`
- [ ] Bilingual documentation pairs (`*.md` / `*.ja.md`, `docs/en/` / `docs/ja/`) updated together (`python3 scripts/check_docs_sync.py --strict --require-full-tree` passes)
- [ ] Bilingual `EN:`/`JA:` comments, SPDX headers, tests, frontend checks (`tsc`, `lint`, `test:unit`, `build`, `validate-licenses.js`), and static linters pass (`ruff`, `pytest`, `check_comments.py --strict`, `check_spdx.py`, `check_app_info_sync.py`, `check_config.py`)

## Screenshots (when UI changed / UI 変更時)

| Light Mode / ライト | Dark Mode / ダーク |
|---|---|
| <!-- before/after --> | <!-- before/after --> |
