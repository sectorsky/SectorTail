# Contributing to SectorTail / SectorTail への貢献ガイドライン

[English](#english) | [日本語](#日本語)

---

<a id="日本語"></a>
## 日本語 (Japanese)

SectorTail プロジェクトにご関心をお寄せいただき、誠にありがとうございます。  
本プロジェクトはオープンソースソフトウェア (GNU GPLv3 or later) として公開されており、健全で持続可能なコミュニティの発展を目指しています。

円滑な運用のために、本プロジェクトへの貢献方法について以下のポリシーを定めています。参加前に必ずご一読ください。

### 1. Issue（課題・提案）を通じた貢献は大歓迎です

以下のような貢献は、GitHub の **Issues** にて随時受け付けています。お気軽にご投稿ください。

- **バグ報告**: 不具合の再現手順、環境情報 (OS, ブラウザ, サーバー種別)、ログ出力を含めてご報告ください。
- **機能提案・改善要望**: 「このような機能が欲しい」「UI のこの部分を使いやすくしてほしい」といったアイデアやディスカッション。
- **仕様や技術的な相談**: 実装アーキテクチャやセキュリティ、パフォーマンスに関する意見交換。

### 2. Pull Request（コード提供）に関する重要な運用方針

SectorTail では、**外部からのコード Pull Request（PR）の直接マージは原則として行わず、クローズする運用**を採用しています。

#### なぜ PR を直接マージしないのか
オープンソースプロジェクトにおける将来的なライセンス管理、知的財産権の明確化、および多様なプラットフォーム（セルフホスト、クラウド、各種ディストリビューション）への配布形態の柔軟性を担保するため、**コードベース全体の著作権およびコミット権をメンテナ（SectorSky）に一元管理する方針**としています。

#### PR が送信された場合の取り扱い
1. **直接のマージは行いません**: 送信いただいた Pull Request は、内容を確認した上で感謝と共にお知らせし、マージせずにクローズいたします。
2. **コードの直接複製（コピー）は行いません**: PR に含まれるコードを直接コピー＆ペーストしてリポジトリに取り込むことはいたしません。
3. **独立した独自実装**: PR で提示されたアイデア、不具合の解析結果、または再現コードを参考にさせていただき、メンテナ（SectorSky）が**ゼロから独立して独自実装（Clean Room 実装）**を行います。
4. **クレジット（謝辞）の明記**: 有益なアイデア、不具合の指摘、解決方針の提案を行ってくださった貢献者の方には、関連するコミットメッセージおよびリリースノートにて、お名前・GitHub アカウントを記載して深く感謝の意を表します。

### 3. ソースコード・コメント規約（日英2言語併記・禁止表現基準）

SectorTail では、すべてのソースコードにおいて **英語（`EN:`）と日本語（`JA:`）の2言語併記** を義務付けています。
また、初期リリース基準として開発時の仮番号・フェーズ番号、リリース前の改修履歴表現、コメントアウトされた死にコードの残存を厳格に禁止しています。
詳細な規約および監査方法は **`docs/commenting.md`**（英語版: **`docs/commenting.en.md`**）をご確認ください。

---

<a id="english"></a>
## English

Thank you for your interest in SectorTail!  
SectorTail is an open-source project licensed under the GNU General Public License v3.0 or later (GPL-3.0-or-later), aimed at providing a modern, reliable management platform for Minecraft servers.

To ensure long-term maintainability and clear intellectual property stewardship, please read the following guidelines before contributing.

### 1. Issues and Suggestions are Warmly Welcome

We enthusiastically welcome feedback, bug reports, and ideas via GitHub **Issues**:

- **Bug Reports**: Detailed descriptions with reproduction steps, environment details (OS, browser, Minecraft version), and relevant logs.
- **Feature Requests & Ideas**: Suggestions for new features, UI/UX improvements, or workflow optimizations.
- **Technical Discussions**: Discussions around architecture, performance, security, and protocols.

### 2. Policy on Pull Requests (Code Contributions)

SectorTail maintains a strict policy: **we do not directly merge external code Pull Requests (PRs).**

#### Rationale
To preserve long-term licensing flexibility, ensure crystal-clear copyright ownership, and maintain consistency across various deployment options without complex Contributor License Agreements (CLAs), **all copyrights of the SectorTail codebase remain unified under the project maintainer (SectorSky).**

#### How External PRs are Handled
1. **PRs will be closed without merge**: Any submitted code Pull Requests will be reviewed, acknowledged with gratitude, and closed without merging.
2. **No direct copying of submitted code**: We will not copy or cherry-pick the submitted code directly into the repository.
3. **Independent Clean-Room Reimplementation**: The maintainer (SectorSky) will independently reimplement the solution from scratch, utilizing the issue description, reproduction steps, or architectural suggestions provided.
4. **Attribution and Acknowledgement**: If you provided an impactful bug diagnosis, proposal, or solution concept, you will be proudly credited in the commit message and release notes.

### 3. Source Code Commenting Guidelines (Bilingual EN/JA Standards)

All source code in SectorTail requires **bilingual documentation in both English (`EN:`) and Japanese (`JA:`)**.
Additionally, temporary development phase numbers, pre-release changelog comments, and commented-out dead code are strictly prohibited in the release codebase.
For detailed guidelines and programmatic linting procedures, please refer to **`docs/commenting.en.md`** (Japanese: **`docs/commenting.md`**).

---

### ライセンス / License
SectorTail is licensed under the [GNU General Public License v3.0 or later](LICENSE) (SPDX: `GPL-3.0-or-later`).  
Copyright (C) 2026 SectorSky. All Rights Reserved.
