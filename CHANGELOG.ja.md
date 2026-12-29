# 変更履歴 (`CHANGELOG.ja.md`)

> **Language / 言語**: [English (CHANGELOG.md)](CHANGELOG.md) | **日本語**

**SectorTail** における主な変更点を本ファイルに記録します。  
形式は [Keep a Changelog](https://keepachangelog.com/ja/1.1.0/) に準拠し、バージョン番号の正本は [data/app-info.json](data/app-info.json) に従います。GitHub Releases 公開・リリースノート整備の手順は [リリース作業ガイド](docs/ja/release-guide.md) を参照してください。

---

## [Unreleased]

将来拡張や要望事項は [GitHub Issues](https://github.com/sectorsky/SectorTail/issues) にて管理します。

---

## [0.0.16] - 2026-12-29

### アップグレード時のご注意 (Upgrade Notice)
- **`v0.0.8`〜`v0.0.15` から**: `/admin/update` から直接更新できます。Python・Node.js のパッケージは `v0.0.14`・`v0.0.15` と同じです。`v0.0.13` 以前から更新する場合はパッケージが変わるため、オフライン環境では、事前に pip と npm のキャッシュを準備してください。
- **既存の設定**: 今あるバックアップ設定の保存場所は変わりません。
- **やり直しの回数**: 設定した回数が、保存先への送信にも適用されます。`0` はやり直さないという意味になります。これまでは `0` でもやり直していました。
- **データベース**: 初回起動時に、バックアップ用の列と、表 1 つを自動で追加します。これまでのバックアップは履歴に残ります。
- **以前の版へ戻す場合**: 「別の場所だけ」の設定は、ローカルにも残る動作になります。詳しくは [更新とロールバック](docs/ja/updating-and-rollback.md) を参照してください。

### 追加 (Added)
- **別の場所だけに残すバックアップ**: 「ローカルだけ」「ローカルと別の場所」「別の場所だけ」から選べます。届いたことを確かめてからローカルのファイルを消します。どこにも送れなかったときは最新の 1 回分だけを一時保管し、「送り直す」か「破棄」を選べます。
- **直接書き込み (`backup_direct.py`)**: ローカルに一時ファイルを作らず、保存先へ直接書き込みます。サーバーは動かしたままにするか、止めるかを選べます。保存先が複数の場合は、1 か所目から残りへ送ります。
- **空きが足りないときの復元**: 確認のうえで、別の場所から直接戻せます。
- **保存後の読み戻し**: 保存先のファイルをもう一度読み、中身まで確かめる設定を追加しました（初期値はオフ）。
- **接続情報の保持 (`backup_connections.py`)**: 設定や保存先を削除しても、そこにしかないバックアップを取り出せます。接続情報は暗号化して残し、不要になると自動で消します。すぐに消すこともできます。
- **一部失敗の表示**: 一部の保存先に送れなかったことが、履歴で分かります。
- **保存先の種類「別のフォルダ」**: 外付けディスクなどを、画面から保存先に追加できます。

### 変更 (Changed)
- **復元の順序 (`backup_restore.py`)**: ファイルの取り出しと照合が終わってからサーバーを止めます。取り出しに失敗しても、サーバーは動いたままです。
- **別の場所にあるバックアップ**: ZIP の一覧と一部の復元では、必要な部分だけを読みます。
- **ダウンロード**: ブラウザの標準機能で受け取るため、大きなファイルでも途中で止まりません。復号パスワードが違う場合は、始める前に知らせます。
- **古いバックアップの整理**: 今回の保存が成功したときだけ行います。

### 修正 (Fixed)
- **Google Drive・OneDrive からの復元**: 必ず失敗していました。
- **時間のかかる復元とダウンロード**: 画面からの操作が 30 秒、SFTP からの取り出しが 60 秒で失敗していました。
- **保存先のフォルダを変えた後の復元**: 以前のフォルダにあるバックアップを見つけられませんでした。
- **WebDAV・FTP・Google Drive**: WebDAV ではサイズが違っても成功と記録し、FTP では存在の確認と削除に失敗することがあり、Google Drive ではファイル全体をメモリに読み込んでいました。
- **強制終了の後**: 作りかけや取り出しかけのファイルが残り、容量を使い続けていました。
- **上限を超えるバックアップの復元**: 圧縮率・容量・ファイル数の上限を超えると、戻している途中で止まり、新旧のファイルが混ざっていました。始める前に調べ、何も変えずに知らせます。
- **保存後の失敗**: 保存が済んだ後の処理でエラーが起きると、できあがったバックアップまで消えることがありました。
- **「…」のメニュー**: 長い文字を入力した直後に開くと、すぐに閉じることがありました。
- **Modpack の取り込み (`modpack_worker.py`)**: 一時フォルダとサーバーのフォルダが別のディスクにあると、完了と表示されるのに Mod が入りませんでした。Ubuntu や Docker、サーバーを別のドライブに置いた Windows で起きることがあります。
- **グループの再起動で 2 台目以降が起動しない問題 (`server_lifecycle_service.py`)**: 停止した Bedrock サーバーなどの接続が最大 1 分ほどポートに残り、「ポートがほかのアプリで使われています」と誤って表示していました。接続だけが残っている場合は、空くまで待ってから起動します。個別の起動・再起動、オートメーション、Discord からの起動も同じです。ほかのアプリが使っている場合は、これまでどおりエラーにし、ポートと使用中のプロセスをログに残します。
- **TCP で接続を受け付ける Bedrock サーバー (`server_group_runner.py`)**: 起動していても、グループの操作が「時間内に準備が終わりませんでした」で失敗していました。

---

## [0.0.15] - 2026-12-28

### アップグレード時のご注意 (Upgrade Notice)
- **`v0.0.8`〜`v0.0.14` から**: `/admin/update` から直接更新できます。Python・Node.js のパッケージは `v0.0.14` と同じです。`v0.0.13` 以前から更新する場合はパッケージが変わるため、オフライン環境では、事前に pip と npm のキャッシュを準備してください。データベースの構造は `v0.0.12`〜`v0.0.14` と同じです。
- **記録を残す日数**: `.env` の `METRICS_RETENTION_DAYS` が有効になります。これまでは効果がなく、常に 30 日でした。30 より小さい値を書いている場合、個別に日数を決めていないサーバーの古い記録は、更新から 1 日以内に削除されます。残したい場合は、更新の前に `.env` の値を大きくしてください。
- **ログの設定**: システムログの画面で保存したレベル・保存日数・ファイルサイズが、再起動後も有効になります。これまでは、気付かないうちに `.env` の値へ戻っていました。以前に保存したことがある場合は、更新後に内容を確かめてください。
- **`v0.0.14` 以前へ戻す場合**: アプリで変更した設定の多くは、`.env` の値に戻ります。詳しくは [更新とロールバック](docs/ja/updating-and-rollback.md) を参照してください。
- **廃止した環境変数**: `DISCORD_BOT_TOKEN` と `DISCORD_GUILD_ID` は、効果がなかったため廃止しました。Discord Bot はアプリの画面で設定します。`.env` に残っていても無視され、起動に影響しません。

### 追加 (Added)
- **`.env` の設定をアプリ上で変更 (`setting_registry.py`, `runtime_settings.py`)**: SFTP、CurseForge のキー、ログインを保つ時間、家庭や社内のネットワークへのバックアップ、取り込みとダウンロードの上限など、新たに 29 項目を再起動なしで変えられます。`.env` は書き換えません。変えた設定には印と元の値を表示し、初期値に戻せます。
- **「全体の設定」の検索**: 設定の名前、ふだんの言葉、`.env` での名前から探せます。ログインの安全やログの画面にある設定も見つかります。
- **`.env` でだけ変えられる設定の一覧**: `.env` に残している理由とともに表示します。
- **重要な設定の保護**: キー、SFTP、家庭や社内のネットワークへのバックアップ、ログインを保つ時間、HTTPS の強制を変えるには、管理者の本人確認が必要です。キーは暗号化して保存します。監査ログには変更前後の値を残し、キーの内容は残しません。
- **設定の検査 (`check_config.py`)**: すべての設定を「アプリ上で変更可能」か「`.env` のみ」に分類していること、日英の文言と文書がそれに一致すること、存在しない設定を参照していないことを検査します。

### 変更 (Changed)
- **全体の設定**: アプリで保存していない場合、バックアップを残す数と記録をとる間隔に、常に 10 ではなく `.env` の値を表示します。3 つ目のタブの名前を「詳細」に変えました。
- **`PATCH /api/settings`**: 不正な値が 1 つでもあれば、ほかの値も保存しません。

### 修正 (Fixed)
- **ワールドの取り込み (`servers.py`)**: サーバーの設定からワールドの ZIP を取り込むと、存在しない設定を参照していたため、必ず失敗していました。
- **管理画面のポート開放 (`port_mapping_manager.py`)**: `APP_PORT` を変えていても、常に `11443` を開放していました。

---

## [0.0.14] - 2026-12-28

### アップグレード時のご注意 (Upgrade Notice)
- **`v0.0.8`〜`v0.0.13` から**: `/admin/update` から直接更新できます。Python・Node.js のパッケージを更新したため、オフライン環境では、事前に pip と npm のキャッシュを準備してください。データベースの構造は `v0.0.12`・`v0.0.13` と同じです。
- **送信や取り込みの途中で更新する場合**: ファイルの送信中や処理中は更新できません。途中で止まっている取り込みは、更新後に同じファイルを選び直すと続けられます。
- **`v0.0.13` 以前へ戻す場合**: 先に送信と取り込みを終えるか、取り消してください。詳しくは [更新とロールバック](docs/ja/updating-and-rollback.md) を参照してください。
- **旧スケジューラーの URL**: `/admin/scheduler` と `/servers/[id]/scheduler`（各 `/test`）から新しい画面への転送を、予告していた `v0.1.0` より早く削除しました。`v0.0.9` 以前に登録したブックマークは、`/admin/automation` と `/servers/[id]/automation` に変更してください。
- **廃止した環境変数**: `IMPORT_MAX_SESSIONS` と `IMPORT_UPLOAD_RATE_LIMIT_BYTES` は、これまでも効果がなかったため廃止しました。`.env` に残っていても無視され、起動に影響しません。

### 追加 (Added)
- **ファイルマネージャーでの大規模な送信 (`file_upload_service.py`, `file_placement.py`, `fileUploads.ts`)**: ファイル単位でもフォルダ単位でも、数十万ファイル・数百 GB を送れます。件数・容量・速度・残り時間を表示し、一時停止、通信断や再起動の後の自動再開、タブを閉じた後の再開、ほかの画面へ移っても続くことに対応します。サーバーの取り込みとも同時に使えます。
- **同じ名前のファイルの確認**: 送る前に 1 回だけ、上書きする・送らない・両方残す から選べます。以前は確認せずに上書きしていました。
- **まとめて配置**: 送ったファイルは、すべて届いてから送り先に置きます。途中でやめたり失敗したりしても、送り先は元のままです。稼働中のサーバーのワールドを上書きするときは、先に停止するかどうかを尋ねます。
- **圧縮ファイルの取り込みの再開**: フォルダと同じように、一時停止、ほかの画面での進み具合の表示、タブを閉じた後の再開ができます。続きに別のファイルを選んだ場合は、送信を止めて知らせます。
- **失敗した取り込みのやり直し (`import_execution_worker.py`)**: 容量不足や想定外のエラーのときも送ったデータを 7 日間残し、送り直さずにもう一度試せます。残っている量と期限を表示し、お知らせでも伝えます。

### 変更 (Changed)
- **「フォルダを送る」の場所 (`FileToolbar.tsx`)**: 「新規作成」メニューの中から出し、「ファイルを送る」の隣に並べました。
- **アップロードのお知らせと監査ログ**: 1 回の送信につき 1 件にまとめました。
- **ブラウザのメモリ使用量 (`sourceFiles.ts`)**: ファイルを送る直前に開くようにし、ファイル数が多いときのメモリを減らしました。サーバーの取り込みにも効きます。
- **圧縮ファイルの件数の上限 (`IMPORT_MAX_ENTRIES`)**: 既定値を `200000` から `1000000` に上げました。`.env` に値がある場合は、その値を使います。容量と圧縮率の上限は変わりません。
- **依存パッケージの更新**: `axios` 1.22.0、`framer-motion` 15.0.3、`date-fns` 4.4.0、`tailwind-merge` 3.7.3、`@playwright/test` 1.65.2、`pyotp` 2.12.5、`pytest-asyncio` 1.5 以降に更新し、使っていなかった `cross-env` を削除しました。
- **送信中のアクセスログ (`core/logging.py`)**: アップロードの一部を正常に受け取った記録を、1 件ずつ書かないようにしました。数万行になるうえ、ディスクが混んでいる間は、この書き込みがほかの画面を待たせていました。失敗は今までどおり記録します。
- **レート制限の Python 3.16 対応 (`rate_limiter.py`)**: `slowapi` を `0.1.10` に更新し、Python 3.16 で削除される関数を使わないようにしました。

### 修正 (Fixed)
- **大きなサーバーを削除すると、削除できているのに失敗と表示される問題 (`server_removal.py`, `serverDeletion.ts`)**: ファイルをすべて消し終えてから返事をしていましたが、ブラウザと内蔵の中継は 30 秒しか待ちません。サーバーはすぐに一覧から消し、ファイルは裏で削除して、結果をお知らせで伝えるようにしました。ファイルマネージャーの時間のかかる操作も、長く待つようにしました。
- **サーバーグループの再起動で、一部のサーバーがときどき失敗する問題 (`server_group_runner.py`, `minecraft_control.py`)**: 停止した直後のサーバーのポートは少しの間ふさがっていることがありますが、グループの再起動だけは空くのを待っていませんでした。データベースが混んでいる場合や、同時にバックアップが始まった場合も、失敗しないようにしました。お知らせには理由も表示します。
- **接続が切れると、開いていたウィンドウや入力中の内容が消える問題 (`StartupHealthGate.tsx`)**: 待機画面を、ページと入れ替えずに上から重ねるようにしました。
- **ファイル操作がお知らせに表示されない問題 (`files.py`)**: フォルダの作成・削除・圧縮・展開・ダウンロードを、操作した本人に知らせます。
- **設定やプレイヤー操作で古い文言が表示される問題 (`data/lang/`)**: 20 個の文言が二重に定義され、古いほうが表示されていました。`check_i18n.py` で検出できるようにしました。
- **複数のファイルやフォルダを送れない問題 (`FileToolbar.tsx`, `FileList.tsx`)**: 2 個目以降を読み取れずに失敗し、一覧へのフォルダのドラッグも失敗していました。
- **30 秒を超えるアップロードが必ず失敗する問題 (`api.ts`)**: ほかの通信と同じ制限時間を適用していました。
- **ネットワークが戻ると送信が失われる問題 (`next.config.js`)**: 通信が一度切れて戻ると、ページ全体が自動で再読み込みされ、実行中の取り込みや入力中の内容が失われていました。
- **ファイルが非常に多いフォルダを開くと画面が固まる問題 (`FileList.tsx`, `file_service.py`)**: 一覧は 500 行ずつ表示し、読み取り中もほかの操作を待たせないようにしました。
- **アップロードに失敗すると元のファイルが消える問題 (`files.py`)**: 受信がすべて終わってから置き換えます。
- **圧縮ファイルが壊れることがある問題 (`import_upload_service.py`)**: 書き込みが途中で失敗した後に再送すると、余分なデータが混ざっていました。
- **処理中に再起動した取り込みが失敗する問題 (`import_execution_worker.py`)**: 進んだ段階から再開できず、データを削除していました。
- **取り込んだサーバーが最新版として登録される問題 (`McVersionSelector.tsx`, `ImportServerFields.tsx`)**: バージョンを選んでいなくても、最新版とそれに合う Java が自動で指定されていました。利用者が選んだときだけその値を使い、それ以外はファイルから判定します。画面にも、自動で判定することを表示します。
- **Windows で管理者が SFTP を使えない問題 (`sftp_service.py`)**: ドライブ文字を含むパスを正しく変換できず、すべての操作が拒否されていました。リンク先の読み取りも直しました。

---

## [0.0.13] - 2026-12-26

### アップグレード時のご注意 (Upgrade Notice)
- **`v0.0.8`〜`v0.0.12` から**: `/admin/update` から直接更新できます。`v0.0.9` 以降からは依存に変更がなく、オフライン環境でも追加の準備は不要です。
- **取り込みの途中で更新する場合**: ファイルの送信中や処理中は更新できません。途中で止まっている取り込みは、更新後に同じフォルダを選び直すと続けられます。
- **`v0.0.12` 以前へ戻す場合**: 先に取り込みを終えるか、取り消してください。送信途中のデータは以前の版に引き継がれず、`servers/.import-staging` に残ります。

### 追加 (Added)
- **大きなフォルダの取り込み (`import_batch_service.py`, `import_state_store.py`, `folderUpload.ts`)**: 10 万ファイル規模のフォルダを「この端末のフォルダ」から取り込めます。小さなファイルはまとめ、大きなファイルは分割して送ります。
- **取り込みの進み具合 (`FolderUploadStatus.tsx`, `ImportProgressPill.tsx`)**: 段階・件数・容量・速度・残り時間を表示します。一時停止でき、ほかの画面へ移っても転送を続けて小さく表示します。
- **途中からの再開**: 通信断やサーバーの再起動の後は自動で続けます。タブを閉じた場合も、同じフォルダを選び直すと残りだけを送ります。
- **大きなフォルダの確認と案内 (`LargeFolderNotice.tsx`)**: 5 GB または 2 万ファイルを超えると、送る前に容量・空き・時間の目安と、ブラウザを通さない方法を示します。
- **送れなかったファイルの確認**: 読み取れないファイルがあっても残りを送り、もう一度送るか、除いて取り込むかを選べます。

### 変更 (Changed)
- **受信中のファイルの置き場所 (`import_session_service.py`)**: `servers` フォルダの中に移しました。Docker でも、取り込みの最後に全体をコピーし直しません。更新前に始めた取り込みは、そのまま続けられます。
- **フォルダ送信の同時リクエスト数 (`IMPORT_FOLDER_PARALLEL`)**: 既定値を `6` から `3` に変え、ブラウザ側の上限を `4` にしました。画面の操作に使う接続を空けておくためです。
- **検査を減らさない CI の高速化 (`ci.yml`, `release.yml`, `find_verified_run.py`, `conftest.py`)**: バックエンドのテストを並列化し、使い捨て DB のコミットごとのディスク同期待ちをなくしました。PR・`main`・リリースでは、まったく同じファイル一式を直近 1 時間以内に全件検証した結果を再利用します。脆弱性監査は毎回実行します。リリースは、Windows を含む全件 CI の合格後にだけ公開されます。`lint.yml` と `design-lint.yml` は `ci.yml` に統合し、必須ステータスチェックは `CI gate` 1 件になりました。

### 修正 (Fixed)
- **フォルダの取り込みが進まない・画面が落ちる問題 (`import_upload_service.py`, `import_sessions.py`)**: 1 ファイル受け取るたびに全ファイルの一覧を読み書きし、同じ一覧を画面にも送り続けていました。一覧を主データベースから分け、進み具合だけを返すようにしました。
- **「SectorTail につながりません」の誤表示 (`StartupHealthGate.tsx`)**: 1 件の通信の失敗で画面全体が切り替わり、入力中の内容が失われていました。サーバーの応答がないことを確かめてから表示します。
- **送り終えたデータが失われる問題 (`import_execution_worker.py`)**: 起動用の JAR が複数ある場合や、名前が重なった場合に、受信したデータをすべて削除していました。データを残したまま選び直せます。
- **空き容量の確認先**: OS のドライブではなく、サーバーを保存するドライブを調べます。
- **取り込みの取り消し**: 大量のファイルの削除を待たずに、すぐ終わります。
- **Windows の予約名を含む取り込み (`safety.py`)**: `CON.txt` のような名前のファイルを、Windows で保存できる名前（`CON_.txt`）に直します。これまでの置き換え後の名前は、Windows で保存できませんでした。
- **ダイアログの先頭にあるボタンの表示 (`Dialog.tsx`)**: 取り込み画面の「選び直す」など、いちばん上のボタンの上端が切れていました。

### セキュリティ (Security)
- **取り込み時のサーバー名の検証 (`validate_server_name`)**: `../` などを含む名前で、`servers` フォルダの外に配置できる問題を修正しました。この操作ができたのは、サーバーの作成権限を持つアカウントだけです。

---

## [0.0.12] - 2026-12-25

### 追加 (Added)
- **くわしい設定をいつも開く (`ui_preferences_service.py`, `useUiPreferences.ts`)**: 折りたたまれた設定を最初から表示するかを、アカウントごとに選べます。選んだ内容はすべての端末に反映されます。
- **日本語の丸ゴシック (`frontend/src/app/fonts/`)**: 和文に、公式サイトと同じ Rounded M+ 1c を使います。同梱しているため、オフライン環境でも表示できます。
- **設定の入口 (`/settings`)**: すべての設定を 1 つの画面から開けます。目的別に色分けしてまとめ、平易な説明を付けました。検索もできます。権限のある項目だけを表示します。
- **サーバー内のタブ (`ServerWorkspaceLayout.tsx`)**: サーバーの名前・状態・起動と停止のボタンを上部に固定し、タブで別の画面へ直接移動できます。いったんサーバーの画面へ戻る必要がなくなりました。スマホでは、すべての行き先をアイコン付きのタイルで並べます。「メニューを閉じる」で隠すこともできます。
- **3 つの質問で終わるサーバー作成 (`CreateServerModal.tsx`)**: 遊び方、名前とバージョン、おまかせの順に決めるだけで作成できます。1 画面で全項目を決める方法も選べます。
- **おまかせ (`autoBackup.ts`, `ServerCareCard.tsx`)**: 作成時に、エラーで止まったときの自動再起動と自動バックアップを選択済みの状態で提示します。既存のサーバーでは「概要」から始められます。API の初期値は変わりません。
- **遊び終わったらバックアップ (`play_time.py`)**: 電源をこまめに切る環境向けのオートメーションのテンプレートです。新しい条件「前回の成功から遊ばれた時間」を使い、直後に電源を切った場合も次の起動時に保存します。
- **友達を呼ぶ (`InviteFriendsCard.tsx`)**: 相手が同じ Wi-Fi の中にいるか離れた場所にいるかに合わせて、使える接続先をコピーできます。離れた場所については、ポート開放（自動・手動）とトンネルの手順を案内します。
- **ホームの「留守のあいだの記録」と「次にすること」 (`dashboard_guide_service.py`)**: 遊ばれた時間、保存の回数、エラーでの停止と、次にするとよいことを表示します。
- **概要の配置 (`OverviewEditor.tsx`)**: サーバーの「概要」のカード 13 枚の順番と横幅を、ホームと同じように画面の上で変えられます。編集は、起動・停止ボタンの隣の「…」から始めます。用意された 5 種類の配置から選べ、自分の並びにも名前を付けて 5 件まで保存できます。配置はアカウントごとに保存されます。
- **はじめの案内 (`SetupGuide.tsx`)**: サーバーがまだない環境で、言語と時刻の確認から最初のサーバーまでを案内します。
- **サーバー設定の検索 (`SettingsSearch.tsx`)**: 項目名や `server.properties` のキーで探すと、その項目があるタブを開いて場所を示します。
- **おすすめのバージョンを入れるボタン (`ModDetailView.tsx`)**: Mod・プラグインの詳細から、サーバーに合う正式版を 1 回で選べます。ほかのバージョンも一覧から選べます。
- **復元する範囲の選択 (`RestoreModal.tsx`)**: 復元の画面で、ワールドだけ・全体・選んだファイルだけのどれを戻すかを最初に選べます。
- **スマホの下部タブバー (`BottomNav.tsx`)**: 主な行き先に、いつでも親指で届きます。引き出し式のメニューは廃止しました。
- **お知らせのまとめ表示 (`/notifications`)**: 通知を日付ごとに表示し、種類や状態で絞り込めます。
- **通知ルールを文で表示 (`alertRules.ts`)**: 「CPU 使用率が 90% 以上の状態が 5 分続いたら知らせます。」のように、ルールの内容を文で確かめながら作成できます。
- **分析のまとめ (`useAnalytics.ts`)**: 選んだ期間の結論を最初に文で示し、グラフの配色を色覚の違いに配慮したものに変えました。
- **Java の準備を調べる欄 (`JavaFinderCard.tsx`)**: Minecraft のバージョンを選ぶと、必要な Java と、導入済みかどうかが分かります。
- **ポート開放を使えるかの判定 (`GatewayDiagnosticsCard.tsx`)**: 回線を調べ、自動で開けるか、手動で開くか、トンネルが必要かを示します。
- **家の IP アドレスの取得 (`public_ip_service.py`)**: ポート開放の案内を開くと、友達に伝える接続先を自動で調べます。ルーターから分からない場合だけ外部サービスに問い合わせ、オフにもできます。家の IP アドレスは、「表示」を押すまで伏せます。
- **サーバーグループ (`server_group_service.py`)**: いっしょに使うサーバーを、起動する順にまとめられます。サーバー一覧・左のメニュー・ホームに、同じまとまりで表示します。
- **グループのまとめて起動・停止・再起動 (`server_group_runner.py`)**: 前のサーバーの準備が終わるのを待ちながら、1 台ずつ順に起動します。停止は逆の順に進みます。途中で失敗したときは、原因を示して続きから起動できます。
- **サーバーグループのオートメーション (`automation_scope.py`)**: グループ全体の起動・停止・再起動を、時刻やできごとに合わせて任せられます。グループの参加人数の合計も条件に使えます。個別のサーバーや全体用のオートメーションとは、別の画面で管理します。

### 変更 (Changed)
- **文字とボタンの読みやすさ (`globals.css`)**: 全体の文字を大きくし、最小サイズを 13px にしました。ボタンの文字は濃い色になります。これまでは、画面側の指定にかかわらず、水色の背景に白い文字で表示されていました。
- **キーボード操作 (`globals.css`)**: キーボードで選択中の項目に、はっきりした枠を表示します。
- **行き先を 5 つに整理 (`navConfig.ts`)**: 20 項目あったメニューを、ホーム・サーバー・お知らせ・分析・設定にまとめました。URL は変わりません。以前の画面名でも Ctrl+K で検索できます。
- **分かりやすい名前**: ダッシュボードは「ホーム」、アラート設定は「通知ルール」、インシデント履歴は「トラブルの記録」、アクセス制御 (RBAC) は「ユーザーと権限」に変わります。
- **サーバーの主ボタンを 1 つに (`ServerPowerControls.tsx`)**: 起動または停止を主な操作として表示します。再起動・強制停止・マップ・分析は「…」にまとめました。
- **サーバー一覧の検索と一括操作 (`ServerFilterBar.tsx`, `ServerBulkBar.tsx`)**: 検索・絞り込みと、複数サーバーの一括操作は「…」から開きます。検索・絞り込みを開いたままにすると、次回も開いた状態で始まります。
- **Mod とデータパックの切り替え (`SegmentedTabs.tsx`)**: 表示の切り替えと操作ボタンを、見た目で区別できるようにしました。主な操作の「探して追加」だけを目立つ色にしています。
- **サーバーの各画面を「主な操作」と「くわしい設定」に整理**: コンソール、プレイヤー、Mod・プラグイン、バックアップ、オートメーション、ファイル、設定で、よく使う操作を先に表示します。項目は減らしていません。
- **バックアップの画面 (`BackupStatusCard.tsx`)**: 最後にいつ保存したかと自動バックアップの状態を最初に示し、その場で保存や復元ができます。
- **オートメーションの一覧と編集 (`describe.ts`)**: それぞれの内容を「〜したら、〜する」の文で表示します。試したときは、動くかどうかの結論を先に示します。
- **プレイヤーの画面 (`PlayerRow.tsx`)**: 参加中の人を先頭に表示し、人ごとの操作を「…」にまとめました。
- **ファイルの一覧とエディター (`FileRow.tsx`, `EditorToolbar.tsx`)**: 右クリックに加えて、各行の「…」からも操作できます。エディターのボタンは、よく使う 4 つに絞りました。
- **サーバーの設定 (`ServerSettingsTabs`)**: `server.properties` の項目に説明と選択肢を付けました。変更があるときだけ、保存ボタンを画面の下に固定します。
- **Discord の接続情報**: 「資格情報セット」という呼び名を「接続情報」に改めました。
- **ホームの初期配置**: 確認すること、サーバー、留守のあいだの記録、次にすることの 4 つを表示します。以前の配置は「運用コックピット」として選べます。変更済みの配置はそのまま残ります。
- **サーバーの「概要」**: いまの状態を 1 文で示し、友達の呼び方とおまかせを続けて表示します。数値・グラフ・MOTD は「もっと見る」にまとめました。
- **サーバー一覧のカード (`ServerCard.tsx`)**: 参加中の人数を表示し、ボタンは必要な操作 1 つに絞りました。ほかの操作は「…」にあります。
- **サーバーの取り込み (`ImportModal.tsx`)**: 最初にファイルの場所を選び、多くの場合そのままでよい項目は「くわしい設定」にまとめました。
- **保存中の起動 (`useServerCardActions.ts`)**: 停止中のサーバーをバックアップしている間に起動しようとすると、確認を表示します。
- **画面の切り替え (`NavigationProgress.tsx`)**: 画面全体を覆う表示をやめ、上端の細いバーで進行を示します。
- **管理者の画面 (`/admin/*`)**: 更新、Java、ネットワーク・公開、ユーザーと権限、全員のログインと安全、監査ログ、システムログ、全体の設定で、結論とよく使う操作を先に表示します。更新・復元・権限の処理と再認証の手順は変わりません。
- **共通のオートメーション (`/admin/automation`)**: 複数のサーバーにまたがるものを作る画面だと分かるようにし、サーバーごとの一覧へ移動できるボタンを付けました。
- **ユーザーと権限 (`PermissionPicker.tsx`, `GrantForm.tsx`)**: 権限を、キーではなく分かりやすい名前で選べます。名前での検索と、対象のサーバーの指定もできます。
- **自分のログインと安全 (`/security`)**: 2 段階認証、パスキー、ログイン中の端末、外部サービスでのログインを、説明と一緒に 1 つの画面にまとめました。
- **ログイン画面 (`app/page.tsx`)**: 入力欄とボタンを大きくし、パスキーなどのほかの方法と、ログインできないときの案内を分けて配置しました。
- **MOTD の見本 (`MotdPreview.tsx`)**: ライトモードの画面になじむ配色で表示します。編集中は、ゲーム内と同じ暗い背景で確認できます。
- **SectorTail について (`AboutAppModal.tsx`)**: アプリの情報と、使用しているソフトウェアのライセンスを分けて表示します。
- **文字の太さと書体 (`globals.css`, `frontend/src/app/fonts/`)**: 画面によって文字の太さや書体が違って見えないよう、太さを 3 段階にそろえました。接続先や紹介文の欄にあった等幅フォントは、コンソール・ログ・コードなどに限りました。
- **面の境界 (`globals.css`)**: タブ・切り替え・囲み・入力欄が背景に紛れないよう、面の色と縁の役割を両テーマで定め、全画面に適用しました。浮いて見えるのは、操作を実行するボタンだけです。

### 修正 (Fixed)
- **書体 (`layout.tsx`)**: アプリの書体が一度も適用されず、端末の標準書体で表示されていた問題を修正しました。
- **Discord Bot 設定のリンク切れ**: 設定画面へのリンクが 404 になる問題を修正しました。
- **停止中のコンソール**: 停止しているサーバーのコンソールを開くたびに、同じ内容の通知が出る問題を修正しました。案内はコンソールの中だけに表示します。
- **友達に伝える接続先**: SectorTail を `localhost` で開いていると、ほかの人には使えない接続先を表示していた問題を修正しました。
- **はじめの案内が開かない問題**: 標準の手順で導入した場合に、案内が一度も開かない問題を修正しました。
- **すばやい起動後のコンソール (`useConsoleConnection.ts`)**: 状態確認の合間に起動が終わった場合も、コンソールが再接続します。
- **「無制限」の世代数 (`backup_runtime.py`)**: 残す数を「無制限」にしても、古いバックアップが 10 件を超えると削除されていた問題を修正しました。
- **フックによるバックアップの失敗 (`backup_runtime.py`)**: 「安全フラッシュ」を選ぶと、サーバー用のコマンドがパソコン側で実行され、バックアップが失敗していた問題を修正しました。`say` はサーバーのコンソールへ送ります。
- **バックアップ設定の削除 (`backup.py`)**: 一度でも使った設定を削除すると、内部エラー（HTTP 500）になる問題を修正しました。作成済みのバックアップは残ります。
- **復元時の自動停止 (`RestoreModal.tsx`)**: 「自動で止める」を選んでも、サーバーが停止されず復元できない問題を修正しました。また、復元の開始時に「完了しました」と表示していた問題も修正しました。
- **バックアップの「古い」表示 (`dashboard_widget_builders.py`)**: 保存に成功していても、ホームで古いと表示され続ける問題を修正しました。
- **Mod とデータパックの絞り込み (`useModVersions.ts`)**: 画面を開いてすぐに検索すると、サーバーのバージョンで絞り込まれない問題を修正しました。
- **検索元の切り替え (`useModSearch.ts`)**: 項目を開いたまま検索元を変えると、別の検索元の項目として導入しようとする問題を修正しました。
- **ファイル画面からの移動 (`useFileManager.ts`)**: 一覧の読み込みが終わる瞬間に別の画面へ移動しようとすると、移動が取り消される問題を修正しました。
- **読み込み中の誤った表示**: 権限や参加者を読み込んでいる間に、「権限がありません」「だれもいません」と一瞬表示される問題を修正しました。
- **メモリの入力 (`ServerResourceLimitsCard.tsx`)**: 最小が最大を超えたときに、権限がないという誤った案内が出る問題を修正しました。
- **スマホでの横はみ出し**: 長い文字列によって、通知とセキュリティの画面が横にはみ出す問題を修正しました。
- **起動画面のロゴ (`SystemStatusScreen.tsx`, `startup_gate_template.py`)**: 起動待ちの画面に、アプリのものではないロゴが表示されていた問題を修正しました。文章は選んだ言語で表示し、追加した言語にも対応します。
- **監査ログの日時と操作名 (`audit.py`)**: 日時がタイムゾーンの分だけずれる問題と、操作した人が「不明」になる問題、多くの操作名が内部の名前のまま表示される問題を修正しました。日付での絞り込みも、画面の時刻に合わせます。
- **システムログの重要度 (`logClassifier.ts`)**: ロガー名に `error` を含むだけの行が、エラーとして赤く表示・抽出される問題を修正しました。
- **通知ルールの時間帯 (`alertRules.ts`)**: 「知らせる時間帯」が、入力した時刻ではなく UTC として扱われる問題を修正しました。
- **分析の時刻と基準 (`ComparePanel.tsx`, `MetricChart.tsx`)**: 混み合う時間帯や出来事の時刻が UTC で表示される問題と、「いつもの範囲」が正しく描かれない問題、欠測の数が実際と合わない問題を修正しました。
- **通知のサーバー名**: 通知に、サーバーの表示名ではなく内部の名前が出る問題を修正しました。
- **日付の言語 (`datetimeTz.ts`)**: 表示言語と違う言語で日付が表示される問題と、画面の言語が常に日本語としてブラウザへ伝わる問題を修正しました。
- **通知ルールの通知文 (`alert_notify.py`)**: 発生した時刻が UTC で書かれる問題を修正しました。ゲーム内への警告には、何がどの値になったかを表示します。
- **権限がない画面の案内 (`PermissionGate.tsx`)**: ユーザー・ロール・委任の画面を権限のない人が開くと、「まだありません」と表示される問題を修正しました。
- **権限の操作で出るエラー**: ロール・グループ・委任の一部のエラーが、翻訳されない内部の文字で表示される問題を修正しました。
- **トンネルの追加 (`TunnelFormModal.tsx`)**: 最初に表示されるポートが、選ばれているサーバーと合わない問題を修正しました。
- **パスワードの変更後の案内 (`PasswordChangeForm.tsx`)**: 再ログインが不要な場合にも、必要だと案内していた問題を修正しました。
- **起動直後の参加人数 (`servers.py`)**: 最初の計測が終わるまでの間、サーバーへの人数の問い合わせが必ず失敗していた問題を修正しました。

### アップグレード時のご注意 (Upgrade Notice)
- **`v0.0.8`〜`v0.0.11` から `v0.0.12` への更新について**: Web UI **`/admin/update`**（オンライン更新または手動 ZIP 更新）からそのまま更新できます。`v0.0.9`〜`v0.0.11` からは Python・Node.js の依存に変更がなく、オフライン環境でも追加の準備は不要です。`v0.0.8` からは `npm ci --include=dev` が自動実行されるため、オフライン環境では事前に npm キャッシュを準備してください。
- **画面の名前と場所**: メニューと画面の構成が変わりますが、機能と URL は減っていません。以前の画面名でも Ctrl+K で検索できます。新旧の名前の対応は [ユーザーガイド](docs/ja/user-guide.md) を参照してください。
- **外部サービスへの問い合わせ**: ポート開放の案内で「自分で開ける」を開いたとき、ルーターから家の IP アドレスが分からなければ、`api.ipify.org` または `checkip.amazonaws.com` に問い合わせます。使わない場合は、**設定 → ネットワーク・公開 → くわしい設定** でオフにしてください。
- **`v0.0.10` 以前からの更新**: ローカルのバックアップ保存先と委任ルールを確認してください。詳しくは `[0.0.11]` の「アップグレード時のご注意」を参照してください。
- **`v0.0.11` 以前へ戻す場合**: 「コード＋DB」を選んでください。「コードのみ」で戻すと、サーバーグループのオートメーションは全体用として読み込まれて操作に失敗し、条件「前回の成功から遊ばれた時間」を使うオートメーション（「いいえ、遊ぶときだけつけます」を選んで始めた自動バックアップなど）は実行されません。「コードのみ」で戻す必要がある場合は、先に前者をオフにし、後者を毎日決まった時刻の実行へ変更してください。
- **`v0.0.1`〜`v0.0.7` から `v0.0.12` への更新について**: `v0.0.7` 以前の旧 `apply_clean_sync()` 除外不具合を回避するため、一度だけ CLI／インストーラ／Docker（`sudo bash install-ubuntu-service.sh`、`git pull --ff-only && bash setup-ubuntu.sh`、`setup-windows.ps1`、`setup-termux.sh`、または `docker compose up -d --build`）で更新してください。

---

## [0.0.11] - 2026-12-24

### 追加 (Added)
- **クラッシュ解析 (`crash_analysis_service.py`, `ServerCrashCard.tsx`, `LogCrashAnalysisPanel.tsx`)**: サーバーがクラッシュすると、クラッシュレポートとログから推定原因（Java の不一致、メモリ不足、Mod の不足など）と、関与が疑われる Mod / プラグインを最大 3 件表示します。サーバー画面、ログ画面、通知、Discord で確認できます。
- **クラッシュを繰り返すサーバーの自動起動を遮断 (`crash_guard_service.py`)**: 30 分以内のクラッシュが上限を超えた場合や、再起動しても解消しない原因の場合は、自動での起動・再起動を止めます。手動で起動するか、サーバー画面から解除すると元に戻ります。
- **自動ワールドリセット (`world_reset/`, `WorldResetScheduleSection.tsx`)**: 毎月・毎週などの周期で、予定時刻または次の起動直前にワールドをリセットできます。地形だけのリセットとワールド全体の作り直しに対応し、プラグインで追加したワールドも対象にできます。リセット前にバックアップを作成し、途中で失敗した場合は元のワールドに戻します。
- **ワールドリセットのテンプレート (`automationTemplates.ts`)**: 「毎月のワールドリセット」と「毎週のワールドリセット」から設定を始められます。

### 修正 (Fixed)
- **Minecraft 26.1 以降のワールドリセット (`world_manager.py`)**: 26.1 以降のワールドで、オーバーワールドをリセットしても何も消去されずに成功と表示される問題と、ネザーとエンドをリセットできない問題を修正しました。シード値も表示されるようになります。
- **ワールドリセットの失敗 (`world_manager.py`)**: ファイルを削除できなくても成功と表示される問題を修正しました。失敗した場合は元のワールドに戻します。サーバーの起動やバックアップと同時に実行される問題と、`level-name` の書き方によって別のワールドが対象になる問題も修正しました。
- **リセット前バックアップの復元 (`world_manager.py`)**: ネザーまたはエンドの復元前に作られたバックアップを復元すると、ワールド全体が置き換わる問題を修正しました。
- **クラッシュ後の自動再起動 (`minecraft.py`)**: 「クラッシュ時に自動再起動」が有効でも再起動されず、「起動中」のまま操作できなくなる問題を修正しました。物理メモリ上限の超過による停止処理が途中で中断される問題も、同じ原因のため修正しました。
- **正常停止と誤認されるクラッシュ (`minecraft.py`)**: クラッシュレポートの保存後に終了コード 0 で終わったサーバーを、クラッシュとして扱います。
- **NeoForge Mod の名称とバージョン (`mod_parser.py`)**: `neoforge.mods.toml` だけを含む Mod の情報が一覧に表示されない問題を修正しました。
- **`server.properties` の次の設定が無効になる問題 (`server_properties.py`)**: Java 版で値の末尾が `\` の場合に、次の行が値の一部として読み込まれる問題を修正しました。
- **委任ルールとグループ操作のエラー (`delegation_service.py`)**: 委任ルールの作成、委任先の変更、非管理者によるグループメンバーの変更が、内部エラー（HTTP 500）で失敗する問題を修正しました。
- **同名バックアップの上書き (`backup.py`)**: 既存のファイルと同じ名前のバックアップをアップロードすると、確認なしに置き換わる問題を修正しました。同名の場合は HTTP 409 を返します。

### 変更 (Changed)
- **手動のワールドリセット (`world_manager.py`)**: 26.1 より前の Paper 系サーバーでネザーまたはエンドをリセットしたとき、地形だけを消去してシード値と設定を維持します。以前はフォルダごと消去していたため、シード値が変わることがありました。
- **クラッシュ時の通知 (`crash_guard_service.py`)**: 自動再起動が無効のサーバーでも、クラッシュをアプリ内通知に表示します。
- **遮断中のオートメーション (`minecraft_control.py`)**: クラッシュによる遮断中は、オートメーション、バックアップの付随処理、SectorTail 起動時の自動起動を見送ります。
- **委任ルールの判定単位 (`delegation_service.py`)**: 複数の委任ルールの権限とサーバーを組み合わせず、1 つのルールに収まる操作だけを許可します。ロールは付与に加えて剥奪も委任範囲内に限り、ロールが効力を持つサーバーの範囲も検証します。
- **ローカルバックアップ保存先の制限 (`backup_scope.py`)**: 非管理者が設定できるローカルの保存先は `BACKUP_DIR/<サーバー ID>` 配下だけになります。他サーバーのバックアップフォルダを指す既存の設定は、管理者のものも含めて実行時に拒否されます。

### セキュリティ (Security)
- **チャットによるサーバーの強制終了 (`minecraft.py`)**: プレイヤーが `Segmentation fault` などの文字列を発言すると、クラッシュと誤認してサーバーを強制終了する問題を修正しました。
- **RCON パスワード保護の回避 (`server_properties.py`)**: `server.settings.write` 権限を持つ利用者が、キー名の末尾に空白を付けるなどの方法で、再認証なしに RCON パスワードを変更できる問題を修正しました。空白、`=`、`:`、`\`、制御文字を含むキー名と、`#` または `!` で始まるキー名は保存時にエラーになります。
- **管理者への権限昇格 (`user_service.py`)**: `user.update` 権限と委任ルールを持つ非管理者が、他のユーザーを管理者に変更できる問題を修正しました。
- **他サーバーのバックアップへのアクセス (`backup.py`, `backup_scope.py`)**: バックアップ権限を持つ利用者が、ローカルの保存先を通じて、権限のないサーバーのバックアップを閲覧・復元・上書き・削除できる問題を修正しました。
- **起動ファイル保護の回避 (`path_safety.py`, `files.py`)**: 非管理者が `run.sh/.` のような表記、シンボリックリンク、親フォルダの削除・移動によって、起動スクリプトや JVM 引数ファイルを変更できる問題を修正しました。
- **復元による起動ファイルの置き換え (`backup_restore.py`)**: 非管理者が復元する場合、SectorTail が作成したバックアップとハッシュが一致しないアーカイブの起動ファイルは復元せず、現在のファイルを維持します。
- **保存済み認証情報の流用 (`backup.py`)**: バックアップ保存先のホスト、ポート、種別を変更した場合、保存済みのパスワードや鍵を再利用せず、再入力を求めます。
- **上位の権限を持つユーザーの認証情報リセット (`users.py`)**: 非管理者は、自分が持たない権限を持つユーザーのパスワードと MFA をリセットできません。
- **他サーバー内のフォルダの取り込み (`import_local.py`)**: `orphan` インポートの対象を `SERVERS_DIR` 直下のフォルダに限定しました。
- **ファイルダウンロードチケットの再検証 (`files.py`)**: チケットの使用時に、発行したユーザーの有効状態と閲覧権限を再確認します。

### アップグレード時のご注意 (Upgrade Notice)
- **`v0.0.8`〜`v0.0.10` から `v0.0.11` への更新について**: Web UI **`/admin/update`**（オンライン更新または手動 ZIP 更新）からそのまま更新できます。`v0.0.9`・`v0.0.10` からは Python・Node.js の依存に変更がなく、オフライン環境でも追加の準備は不要です。`v0.0.8` からは `npm ci --include=dev` が自動実行されるため、オフライン環境では事前に npm キャッシュを準備してください。
- **ローカルのバックアップ保存先**: 他サーバーのバックアップフォルダを保存先にしているプロファイルは、更新後にその保存先への保存が失敗します。保存先を変更してください。
- **委任ルール**: 複数のルールを組み合わせて許可していた操作は拒否されます。必要な権限とサーバーを 1 つのルールにまとめてください。
- **自動起動の遮断**: クラッシュを繰り返すサーバーは自動で起動しなくなります。原因に対処してから、手動で起動してください。
- **`v0.0.10` へ戻す場合**: 「コード＋DB」を選んでください。先にワールドリセットの予約を取り消し、実行中のリセットがないことを確認してください。「コードのみ」で戻すと、自動ワールドリセットは何も行いませんが、実行履歴には成功と記録されます。
- **`v0.0.1`〜`v0.0.7` から `v0.0.11` への更新について**: `v0.0.7` 以前の旧 `apply_clean_sync()` 除外不具合を回避するため、一度だけ CLI／インストーラ／Docker（`sudo bash install-ubuntu-service.sh`、`git pull --ff-only && bash setup-ubuntu.sh`、`setup-windows.ps1`、`setup-termux.sh`、または `docker compose up -d --build`）で更新してください。

---

## [0.0.10] - 2026-12-23

### 追加 (Added)
- **イベントで動くオートメーション (`event_dispatcher.py`, `AutomationTypePicker.tsx`)**: 作成時に「スケジュール」か「イベント」を選びます。イベントは複数登録でき、いずれかが発生するたびに 1 回実行します。「条件」には状態の AND / OR と「直近 N 秒以内にイベントが発生した／していない」を指定できます。
- **状態の変化トリガー (`state.changed`)**: 「CPU が 90% 以上」などの条件が成立へ変わったときに 1 回実行します。成立中に繰り返す間隔も指定できます。
- **通知センターの表示設定 (`notification_center_mode`)**: オートメーションごとに「常に表示」「失敗時のみ」「表示しない」を選べます。初期値はスケジュールが「常に表示」、イベントが「失敗時のみ」です。実行履歴、ログ、Discord 送信、承認依頼、アプリ内通知アクションには影響しません。
- **種別タブと要約 (`AutomationListView.tsx`)**: 一覧を「すべて／スケジュール／イベント」で切り替え、各カードでトリガー・条件・アクションを確認できます。
- **Discord 変数の選択制御 (`discord_placeholder_service.py`)**: `{player}` などは、選んだきっかけから値を得られる場合だけ選択できます。
- **古くなった文書記載の自動検出 (`doc_facts.py`, `check_docs_sync.py`, `check_app_info_sync.py`, `check_design.py`)**: `check_docs_sync.py --require-full-tree` が、文書に記載された件数、CI・Docker のランタイム版、`pip-audit` の除外指定をソースと照合します。`check_app_info_sync.py` は文書内の全バージョン表記と最新リリースへのリンクを検査します。`check_design.py` はコンポーネント 300 行の上限を検査し、既存の超過 10 ファイルの行数増加を防ぎます。
- **変更時の連動更新マップ (`AGENTS.{md,ja.md}`, `release-guide.md`, `CLAUDE.md`)**: バージョン更新などで同時に直すべき箇所を一覧化し、`AGENTS.md` を取り込む `CLAUDE.md` を新設しました。

### 変更 (Changed)
- **スケジューラーを「オートメーション」へ改称・再設計**: 画面、DB テーブル、権限キー、翻訳キーを統一しました。
  - 画面の URL は `/admin/automation` と `/servers/[id]/automation`（各 `/test`）です。旧 URL の `/admin/scheduler`、`/servers/[id]/scheduler`（各 `/test`）は 307 で転送します。この転送は v0.1.0 で削除する予定です。
  - API は `/api/automations`、権限キーは `server.automation.{read,write,execute}` と `menu.automation.read` です。
  - ログの出力先は `logs/tasks/automation_YYYY-MM-DD.log`、ロガー名は `tasks.automation` です。
- **既存設定の自動移行 (`automation_migration.py`)**: 初回起動時に、スケジュール、実行履歴、承認、権限、委任ルールを変換します。通知センターの表示は「常に表示」になります。新形式で表現できない設定は、名前とアクションを残して無効化し、元のきっかけをログに記録します。
- **見送りの記録と承認の順序**: 条件を満たさず見送った実行は必ず履歴に残ります。承認は「条件」を満たした場合だけ依頼します。
- **Ubuntu の新規導入を Node.js 22 へ変更 (`setup-ubuntu.sh`, `install-ubuntu-service.sh`)**: 上流サポートが 2026-04-30 に終了した Node.js 20 に代えて、22 を導入します。既存の Node.js `20.9+` は置き換えません。

### 削除 (Removed)
- **`/api/scheduler`**: 外部から利用している場合は `/api/automations` へ変更してください。
- **旧形式の JSON 取り込み**: v0.0.9 以前に書き出したスケジュールの JSON（形式バージョン 1）は取り込めません。
- **動作しない選択肢**: 発生元のないイベント 6 種（`host.net_anomaly`、`backup.verified_failed`、`backup.rotation_done`、`update.server_update_detected`、`update.download_done`、`update.incompatible`）と、測定値のない条件 3 種（`host.cpu_temp`、`backup.size_changed_mb`、`world.dimension_size_growth_mb`）を外しました。

### 修正 (Fixed)
- **参加通知の重複と見送り通知の大量発生**: 1 件のイベントで 1 回だけ実行します。参加通知テンプレートもイベント方式へ変更しました。
- **外部イベントなどによる連続実行**: 一度届いたイベントやログの一致で実行が続く問題を修正しました。
- **キャンセルした実行の表示**: 通知が実行中のまま残らず、履歴に中断として記録されます。
- **条件の要約文 (`data/lang/{en_US,ja_JP}.json`)**: 英語の「CPU usage is 80 is less than」のような語順の誤りと、日本語の助詞の重複を修正しました。
- **開発モード利用後の更新失敗 (`frontend/scripts/run-next.js`)**: 開発サーバーが残した型情報が削除済みの画面を参照し、本番ビルドとアプリ内更新が失敗することを防ぎます。
- **テスト用 DB の分離 (`backend/tests/conftest.py`)**: pytest が作業中の `data/sector_tail.db` に触れないよう、一時 DB を使います。
- **Termux のデータ保存場所 (`start-termux.sh`)**: バックエンドをリポジトリルートで起動し、`data/`・`servers/`・`backups/` の場所を `start-termux-dev.sh`・`start-termux-prod.sh` と統一しました。`backend/data/sector_tail.db` が既にある環境では、警告を表示して `backend/` を使い続けます。
- **文書の訂正**: コンソール WebSocket のパス、実在しない環境変数 `DATA_ENCRYPTION_KEY`、`SECRET_KEY` の仮値、`pip-audit` コマンド、古い件数とランタイム版、索引へのリンク、過去のリリース記録の不整合とリンク切れを修正しました。

### アップグレード時のご注意 (Upgrade Notice)
- **`v0.0.8`・`v0.0.9` から `v0.0.10` への更新について**: Web UI **`/admin/update`**（オンライン更新または手動 ZIP 更新）からそのまま更新できます。`v0.0.9` からは Python・Node.js の依存に変更がなく、オフライン環境でも追加の準備は不要です。`v0.0.8` からは `npm ci --include=dev` が自動実行されるため、オフライン環境では事前に npm キャッシュを準備してください。
- **初回起動時の自動変換**: スケジューラーの設定・実行履歴・承認・権限をオートメーションへ変換します。更新後に `/admin/automation` で設定を確認してください。
- **`v0.0.9` 以前へ戻す場合**: 「コード＋DB」を選んでください。「コードのみ」ではスケジュールが空に見え、管理者以外は権限の再設定が必要です。
- **通知センターの設定とバックアップ**: 「失敗時のみ」「表示しない」のオートメーションが実行中のバックアップは、通知センターからキャンセルできません。
- **`v0.0.1`〜`v0.0.7` から `v0.0.10` への更新について**: `v0.0.7` 以前の旧 `apply_clean_sync()` 除外不具合を回避するため、一度だけ CLI／インストーラ／Docker（`sudo bash install-ubuntu-service.sh`、`git pull --ff-only && bash setup-ubuntu.sh`、`setup-windows.ps1`、`setup-termux.sh`、または `docker compose up -d --build`）で更新してください。

---

## [0.0.9] - 2026-12-22

### 追加 (Added)
- **サーバー別 Discord Bot 資格情報セット参照連携 (`models.py`, `database.py`, `schemas.py`, `discord_credentials.py`, `discord_service.py`, `routers/discord_credentials.py`, `routers/discord_bot.py`, `routers/servers.py`, `DiscordBotTokenSourceField`, `useBotCredentialOptions`)**: `minecraft_servers.discord_bot_credential_id`（NULL 許可・インデックス付き）による参照 ID 連携と `credential` / `direct` モード切替をサーバー別設定および新規作成モーダル（作成時はグローバル Bot セット限定）へ追加。`default_channel_id` フォールバック、参照中削除時の HTTP `409 Conflict` ガード（`in_use_by_servers`）と「使用中」バッジ、無効化時の稼働中 Bot 即時停止、トークン更新時の稼働中 Bot 限定再起動、参照切替時の旧 `discord_bot_token` 消去、クローン時の参照クリア、未作成時のパネル展開導線、および既存個別トークンの後方互換性を実装しました。

### 修正 (Fixed)
- **統合版・Java 版・プロキシ全動的プレースホルダー伝播および全 42+6 種総点検修正 (`state_tracker.py`, `log_event_bridge.py`, `bedrock_players.py`, `metrics_service.py`, `server_properties.py`, `backup_runtime.py`, `minecraft.py`, `condition_eval.py`, `legacy_resource_monitor.py`, `scheduler_service.py`, `task_executor.py`, `task_handlers.py`, `task_handler_discord.py`, `discord_avatar_service.py`, `discord_placeholder_service.py`, `discord_delivery_service.py`, `discord_service.py`, `alert_service.py`, `alert_notify.py`, `dry_run_simulator.py`)**: イベント固有 `trigger_meta` を条件評価・スケジューラ実行（連続参加の FIFO 直列待機 `queue_if_running=True` によるロック先行取得、1 tick 最大 16 件排出、承認待機でのメタ保持、プレイヤー条件付き `run_mode="manual"` のみ補完）・Discord 描画まで一貫伝播させ、`profile.schedule_type`・`tracker.get_recent_events`・`discord_placeholder_service.py` 循環 import・`routers/servers.py` 旧トークン消去漏れ・`player.ban`/`player.whitelist_reject` 正規表現を解消。統合版 BDS（`NO LOG FILE! - `・ミリ秒区切り・`pfid`・`Version:`）・Java 9 エディション（`UUID of player` キャッシュ・Floodgate UUID→XUID・Geyser `.`/空白名・Folia ヘッダ、なりすまし防止維持）・主要 4 プロキシ（Velocity / BungeeCord / Geyser Standalone / WaterdogPE）のログ解析を強化し、揮発性プレイヤー識別キャッシュと多段 BDS XUID／アバター解決（GeyserMC → `mcprofile.io`/許可済み Gamerpic → HTTP 200 `image/*` 検証済み `mc-api.io` → `MHF_Steve`）を追加。さらに `_LATEST_METRICS` キー不整合、0 人時の過去 `player_list` 混入、`read_server_max_players_for_type`、バックアップ名／サイズおよびクラッシュ `detail` 伝播、`alert_service` 表示名、`alert_notify` 数値整形とテスト `server_name`、`resolve_tz` 互換性、60 秒未満 `uptime`、Discord→MC `clean_content`/カスタム絵文字整形、空 Markdown 装飾 Embed フィールド除外、フロントエンド `bedrock_version` ライブプレビュー反映を一括修正しました。
- **フロントエンドテスト依存・セキュリティ監査改善 (`frontend/package.json`, `frontend/package-lock.json`, `frontend/vitest.config.ts`, `frontend/vitest.setup.ts`, `data/license/node-licenses.json`, `.github/workflows/ci.yml`)**: High 脆弱性 `parse5`（`GHSA-wp8c-jm64-5g84`）を内包していた `jsdom` を `happy-dom@^21.0.4`（MIT、Node `>=20.0.0`、純増減 `-30` パッケージ、収録 Node ライセンス `557` 件）へ置換し、`minimatch@^11.0.0` オーバーライド（`11.0.21`）で Low 脆弱性 `GHSA-3924-r96c-gp9w` を解消。あわせて上流修正版未公開の `Pillow 13.0.0` `CVE-2026-137940`（`fix_versions: []`、SectorTail 未使用の `PIL.ImageMath` 経路）を CI の `pip-audit` で暫定除外する注釈を追加しました。

### アップグレード時のご注意 (Upgrade Notice)
- **`v0.0.8` から `v0.0.9` への更新について**: Web UI **`/admin/update`**（オンライン更新または手動 ZIP 更新）からそのまま更新できます。オンライン環境では `devDependencies`（`happy-dom` / `minimatch`）変更に伴い自動で `npm ci --include=dev` が実行され、起動時に `minecraft_servers.discord_bot_credential_id` の冪等マイグレーションが適用されます（既存の暗号化済み `discord_bot_token` はそのまま `direct` モードで動作継続）。オフライン／閉域網環境では `devDependencies` 変更のため事前に npm キャッシュを準備してください。
- **`v0.0.1`〜`v0.0.7` から `v0.0.9` への更新について**: `v0.0.7` 以前の旧 `apply_clean_sync()` 除外不具合を回避するため、一度だけ CLI／インストーラ／Docker（`sudo bash install-ubuntu-service.sh`、`git pull --ff-only && bash setup-ubuntu.sh`、`setup-windows.ps1`、`setup-termux.sh`、または `docker compose up -d --build`）で更新してください。

---

## [0.0.8] - 2026-12-22

### 修正 (Fixed)
- **Web UI 更新後に本番 `/servers`・`/admin/logs` が 404 になる不具合の修正 (`update_archive.py`, `update_service.py`, `rollback_update.py`, `check_spdx.py`, `.dockerignore`)**: `update_archive.py` の全階層共通除外セット `EXCLUDED_DIR_NAMES` から実行時ディレクトリ名（`servers`, `backups`, `java_runtimes`, `logs`, `env`）を除去してルート（`PROTECTED_REL_PREFIXES`）および `backend/` 直下（`EXCLUDED_BACKEND_TOP_DIRS`）限定へ修正し、配布 ZIP・クリーン同期・スナップショットから欠落していた計 18 ファイル（`frontend/src/app/servers/**` 12 ページ、`frontend/src/app/admin/logs/page.tsx`、`frontend/src/components/logs/*.tsx` 5 コンポーネント）を完全復元。あわせて `REQUIRED_FRONTEND_ROUTE_FILES` / `REQUIRED_BUILT_APP_ROUTES` によるアーカイブ検査・ビルド前後マニフェスト検証（欠落時自動ロールバック）、`check_spdx.py`・`.dockerignore` のルートアンカー統一、`release.yml` での ZIP 展開 `next build` 全ルート検証、および Playwright 本番主要ルート遷移・リロード E2E 検証を追加しました。
- **コマンドパレットのサーバー個別サブルート 404 不具合の修正 (`sidebarNavConfig.ts`, `CommandPaletteModal.tsx`, `CommandPaletteRoutes.test.tsx`)**: `sidebarNavConfig.ts` の `SERVER_SUBROUTES` において存在しない `/servers/[id]/backups` へ遷移していたバックアップ項目を `/servers/[id]/backup` へ修正し、存在しない `/servers/[id]/metrics` へ遷移していたメトリクス項目を `resolveServerSubrouteHref` により `/analytics?server=<id>`（`menu.metrics.read` 権限チェック付き）へ修正。あわせて `NAV_ITEMS`・`ADMIN_NAV_GROUPS`・`SERVER_SUBROUTES` の全遷移先が実在する App Router `page.tsx` を指すことを検証する単体テストを追加しました。

### アップグレード時のご注意 (Upgrade Notice)
- **`v0.0.1`〜`v0.0.7` から `v0.0.8` への更新について**: `v0.0.7` 以前の稼働中バックエンドは旧 `apply_clean_sync()` の除外ルールを実行してしまい、`frontend/src/app/servers/**`・`frontend/src/app/admin/logs/**`・`frontend/src/components/logs/**` を再び除外・削除するため、`v0.0.8` への移行時のみ一度だけ CLI／インストーラ／Docker（`sudo bash install-ubuntu-service.sh`、`git pull --ff-only && bash setup-ubuntu.sh`、`setup-windows.ps1`、`setup-termux.sh`、または `docker compose up -d --build`）で更新してください。`v0.0.8` 到達後は Web UI `/admin/update` およびロールバックが全 39 ルートを安全に保全します。

---

## [0.0.7] - 2026-12-21

### 追加 (Added)
- **全 16 サーバー種別ケイパビリティ集中管理・プロトコル Ping・監視設定 UI (`server_capabilities.py`, `server_protocol_ping.py`, `metrics_service.py`, `routers/settings.py`, `AdminGeneralSettingsTab`)**: 全 16 種別の監視・制御ケイパビリティ定義、Python 標準ライブラリ実装の Java SLP (TCP) / Bedrock RakNet Unconnected Ping (UDP)、管理者設定 `metrics_player_probe_mode`（`auto` / `log_only` / `console_list`）および `metrics_console_probe_interval_seconds`（既定 `60` 秒）、Mojang 公式リンク API 主系（`Bedrock-OSS` フォールバック）による Bedrock 安定版/プレビュー版チャンネル切替、および明示的ライブ同期用 `GET /api/players/{server_id}/online?refresh=true` を追加しました。
- **Discord 資格情報セットのテスト送信・今すぐ実行の条件バイパス (`discord_credentials.py`, `scheduler.py`, `DiscordCredentialsPanel`, `SchedulerRunNowModal`, `SchedulerExecutionHistoryDrawer`)**: グローバルおよびサーバー別 `POST /api/discord/credentials/{credential_id}/test`（監査ログ `DISCORD_CREDENTIAL_TEST`、Bot テスト先チャンネル指定モーダル・SSRF 検証付き Webhook テスト）を追加。また `POST /api/scheduler/profiles/{profile_id}/run-now` に `bypass_conditions` を追加し、条件付きプロファイルの確認モーダル（`SchedulerRunNowModal`）では既定 ON で承認／排他ロックを維持したまま即時テスト可能化するとともに、スキップ時も `status="skipped"` で履歴記録し、実行履歴ドロワーにタスク単位の結果・HTTP ステータス・エラー詳細を展開表示するようにしました。
- **統合 Discord 動的プレースホルダー・2D/3D アバター・ローカルアイコン添付・テンプレート管理 (`discord_placeholder_service.py`, `discord_avatar_service.py`, `discord_delivery_service.py`, `discord_template_catalog.py`, `discord_templates.py`, `DiscordPlaceholderPicker`, `DiscordTemplateBar`, `DiscordMessagePreview`)**: サーバーイベント・双方向チャット中継・スケジューラ `discord_send`・アラート通知で共通利用する単一パス 42 変数エンジンと安全既定の `allowed_mentions`（`{"parse": []}`）、2D/3D プレイヤーアバター（`mc-heads.net`＋Mojang／GeyserMC Bedrock 照会と上限付き TTL キャッシュ）、ローカル `server-icon.png` の `attachment://server-icon.png` multipart 添付、組み込み 17 プリセット、および DB 保存型カスタムテンプレート（`DiscordMessageTemplate` / `discord_message_templates`、`/api/discord/placeholders`・`/api/discord/templates`・`/api/servers/{server_id}/discord/templates`）を追加し、クリック挿入ピッカー・上書き確認付きテンプレートバー・ライブプレビューを整備しました。
- **サーバー別双方向チャット中継・イベント別制御・アラート Discord Embed 配信 (`discord_service.py`, `alert_notify.py`, `alert_service.py`, `ServerDiscordChatRelayCard`, `ServerDiscordEventNotificationsCard`, `AlertDiscordChannelSection`)**: `minecraft_servers.discord_config_json` により MC→Discord 中継方式（`plain` / `embed` / `webhook_persona`・`2d`/`3d` アバター）、Discord→MC フォーマット／色／Bedrock `tellraw|say`、および 6 イベント（`start`, `stop`, `crash`, `restart`, `force_kill`, `backup`）別の有効切替・メンション可否・カスタムテンプレートに対応。さらに `alert_discord_template_json` による重要度色付き Embed 配信および `POST /api/alerts/channels/test` の `"discord"` テスト送信を追加しました。
- **画面横断のツールチップ・案内カード・スタータープリセット整備（スケジューラ・アラート・セキュリティ・ネットワーク・バックアップ・サーバー／管理設定）**: `NonDiscordTaskPresetsBar`、条件クイックプリセット、`discord_daily_report`／`player_join_discord_welcome` テンプレート、アラートルール 7 プリセット＋指標/詳細ツールチップ＋SMTP プリセット、WebAuthn および SSO（Authentik / Keycloak / Entra ID）案内・プリセット、トンネルプロバイダ案内と UPnP 診断ツールチップ、バックアップ編集画面のモジュール分割と WebDAV/S3/FTP-SFTP/パス/事前事後コマンドプリセット、`proxy_lightweight` ランタイムプリセット、上書き確認付き MOTD スターター、`server.properties` よく使うキーチップ、保持日数ピル、JMX スニペットコピー補助、OAuth コンソール案内、`DEBUG` ログ警告ヒント、および `JavaVersionQuickRefCard` を追加しました。

### 変更 (Changed)
- **Discord 項目別変数ピッカー・レスポンシブライブプレビュー・スケジューラタスク表示改善 (`DiscordPlaceholderInsertButton`, `DiscordPlaceholderPicker`, `DiscordResponsiveWorkspace`, `DiscordMessagePreview`, `DiscordMessageEditorFields`, `SchedulerProfileModal`, `SchedulerTaskList`, `TaskItemEditor`, `TaskDynamicForm`, `TaskFieldRow`, `TaskStructuredInputs`, `TaskCommonMetaEditor`, `SchedulerProfileCard`, `ConditionRow`)**: 離れた常設チップ欄と PC ホバー限定 `title` を廃止し、各入力欄横（`embed_fields` の `name`/`value`・Discord→MC 形式含む）の `+ 変数` ボタンから開くポータル型ピッカー（PC はポップオーバー／スマホはボトムシート）へ統一。検索・日英の名称/説明/サンプル直接表示・URL 欄での URL 系変数自動絞り込み・1 タップ挿入＆自動クローズに対応しました。さらに全 4 Discord 編集画面へ `DiscordResponsiveWorkspace`（PC は 2 カラム追従、スマホは編集／プレビュータブ切替＋全画面プレビューモーダル）を導入し、狭幅時のアバター／サムネイル／長文折り返しを最適化しました。スケジューラでもタスクカードの上部ヘッダー化・折りたたみ（複数時は先頭のみ展開＋1 行要約＋一括開閉）、`tasks` タブ全幅化、コンパクト項目の 2 カラム配置、重複していた旧 `discord_send` `template` プルダウンの整理、`TaskCommonMetaEditor` の二重枠解消、`ConditionRow` のスマホ整列、および `SchedulerProfileCard` のタスク要約チップ表示を実施しました。

### 修正 (Fixed)
- **Bedrock および全コアのアップグレード失敗・設定消失・解決ロジック共通化・`/mc-versions` 競合修正 (`server_download.py`, `server_upgrade.py`, `routers/servers.py`, `useCreateServerVersions.ts`, `DownloadUrlPreview.tsx`, `CreateServerVersionFields.tsx`, `ServerVersionUpgradeModal.tsx`, `ServerUpgradeNotices.tsx`, `ServerGeneralSettingsTab.tsx`, `ServerSettingsTabBar.tsx`, `next.config.js`)**: 非 Vanilla サーバーへ Java 版最新バージョンが混入するマウント競合を修正し、新規作成・プレビュー・アップグレードの Bedrock 解決ロジックを共通化（`resolve_bedrock_download_target` / `normalize_bedrock_version`）。非 4 セグメント文字列が渡された場合も 400 で止めず警告ログ記録の上で選択チャンネル最新へ安全にフォールバック（手動 URL の SSRF 検証は厳格維持）し、新規作成完了時にも解決済みバージョンを DB の `mc_version` へ書き戻すよう統一。あわせてモーダル再同期、すでに最新版導入済みバナーと**再インストール（修復）**表示、`ServerGeneralSettingsTab` / `ServerSettingsTabBar` の Bedrock 版数表示と `server.description.*` 参照修正、開発環境限定 `/_next/static/:path*` の `Cache-Control: no-store, must-revalidate` 付与、`server.properties`/`allowlist.json`/`permissions.json` の展開前保護と実行バイナリ `.bak` ロールバック、`geyser_standalone` の `target_build` 名修正、アップグレード通信タイムアウト 10 分延長、実プロセス/DL 競合チェック、HTTP ステータス等の実エラー返却、および `compareMcVersions` の 4 セグメント対応を実施しました。
- **`list` コマンド定期送信によるログ肥大化と非対応アプリ誤送信の解消 (`metrics_service.py`, `metrics_probe.py`, `minecraft.py`, `routers/servers.py`, `routers/players.py`, `dashboard_widget_builders.py`, `discord_service.py`, `runtime_resolver.py`)**: 毎周期の `list` 連打をログ無汚染の SLP/RakNet＋入退室ログハイブリッド方式と共有キャッシュ参照へ刷新（連続乖離またはオーファン回収直後のみ最短 5 分クールダウンで 1 回だけ RCON 優先 `list` 同期）。プロキシ群および `mc_xbox_broadcast` への `list` 送信を完全禁止（`mc_xbox_broadcast` は CPU/RAM 計測成功時に `collection_status="ok"` として `data_missing` 誤警告を解消）、`tps`/`mspt` 等の stdin コマンドを RCON 優先＋`metrics_console_probe_interval_seconds` 間引きへ改善し、`metrics_probe.py` でも Bedrock 2 行形式 `list` 解析に対応しました。
- **統合版・Java 版プレイヤー参加/退出検知および 2000 行リングバッファ停止不具合の修正 (`log_event_bridge.py`, `state_tracker.py`, `condition_eval.py`, `legacy_resource_monitor.py`, `metrics_probe.py`, `runtime_resolver.py`, `minecraft.py`)**: 統合版 Bedrock Dedicated Server の `Player connected:` / `Player Spawned:`（120 秒重複抑止＋補完）/ `Player disconnected:`（空白入りゲーマータグ対応）および Java 版各サーバー（Vanilla / Paper / Spigot / Purpur / Fabric / Forge / NeoForge）の公式ログヘッダ厳格検証を追加し、ANSI/`§` 除去とチャット偽装ブロックを実装。あわせて `scan_logs_and_record`（単調増加 `total_lines` カーソル）および `metrics_probe._capture_response` の 2000 行到達後の検知停止バグ、条件駆動プロファイルの二重評価による `edge="rising"` 破綻、`player.join` 連番消費による連続参加取りこぼし・同一イベント再発火、`player.specific_player` 未評価、および統合版 `There are X/Y players online` 推定未対応を一括解消しました。
- **スケジューラの Discord Bot REST API 送信統一・チャンネル上書き・失敗時エラートースト修正 (`task_handler_discord.py`, `discord_credentials.py`, `task_normalize.py`, `TaskDynamicForm`, `validateProfileForm`)**: タスク実行ごとの `discord.Client().start()` Gateway 接続および稼働中別 Bot への誤相乗りを廃止し、Discord REST API v10（`httpx` による `POST /channels/{channel_id}/messages`）へ統一。Bot トークン正規化（空白・改行・先頭 `Bot ` 除去）、タスク側 `channel_id` による資格情報セット既定チャンネル上書き、17〜20 桁 Snowflake 形式・空本文/Embed バリデーション、HTTP `401` / `403`（`50001`/`50013`）/ `404` / `429` / タイムアウト構造化エラー返却、および「今すぐ実行」失敗時の誤った緑トーストを詳細エラー表示へ修正しました。
- **スケジューラテンプレートの `send_command` エイリアス正規化および項目メタ情報補完 (`task_normalize.py`, `task_definitions.py`, `taskDefinitions.ts`, `schedulerTemplates.ts`)**: バックエンド・フロントエンド双方で `send_command` → `command` の正規化を追加し、`countdown_restart`・`periodic_save` テンプレートを `command` 直接出力へ統一、`countdown_restart` の Cron 式を `0 5 * * *` へ整合させるとともに、非 Discord 系タスク定義（`backup_run_profile.profile_id`, `notify`, `webhook`, `http_request`, `command`, `script`）の `tooltip_key`/`placeholder_key` 欠落を解消しました。

### アップグレード時のご注意 (Upgrade Notice)
- **`v0.0.6` からの更新と旧版（`v0.0.1`〜`v0.0.5`）からの更新について**:
  - すでに **`v0.0.6`** をご利用中の環境は、Web UI **`/admin/update`**（オンライン更新または手動 ZIP 更新）からそのまま `v0.0.7` へ更新できます。
  - **`v0.0.4`〜`v0.0.5`（Ubuntu `systemd` `/opt/sectortail`・Android Termux `start-termux-prod.sh`・グローバル `NODE_ENV=production`）** および **`v0.0.1`〜`v0.0.3`（全 OS 共通）** から直接 `v0.0.7` へ上げる場合は、一度だけ CLI／インストーラ／Docker（`sudo bash install-ubuntu-service.sh`、`git pull --ff-only && bash setup-ubuntu.sh`、`git pull --ff-only && bash setup-termux.sh`、または `git pull --ff-only && docker compose up -d --build`）で更新してください。

---

## [0.0.6] - 2026-12-16

### 修正 (Fixed)
- **オンライン／手動更新時の `NODE_ENV=production` 継承による `devDependencies` 削除とロールバック検証漏れを修正 (`update_service.py`, `update_archive.py`, `rollback_update.py`, `sectortail.service`, 各 OS スクリプト)**:
  - 更新・ロールバック・セットアップ時の npm 実行環境から `NODE_ENV`・`NPM_CONFIG_PRODUCTION`・`NPM_CONFIG_OMIT` を明示解除し、`npm ci --include=dev --prefer-offline --no-audit --no-fund`（ロックファイル不在時は `npm install --include=dev`）を強制することで、`systemd` 等の本番環境で `devDependencies` が削除されて `getPostCssPlugins`（`@tailwindcss/postcss` 未検出）で失敗する不具合を解消。
  - `compute_node_manifest_deps_sha256` によりアプリ自身の `"version"` 変更だけを除外して依存変更を判定し、同時に `_find_missing_frontend_build_packages` で必須ビルドパッケージ（`next`, `@tailwindcss/postcss`, `tailwindcss`, `postcss`, `typescript`, `serwist`）の実在を確認して、未変更時はスキップ・欠損時は `--include=dev` で自動修復するよう改善。
  - 自動ロールバックと CLI ロールバック（`scripts/rollback_update.py`）で `sync-app-info.js` および `npm run build` の終了コードを厳格検証（失敗時は明確に `rolled_back=False`）し、依存欠損・変更時は `--include=dev` で修復してから再ビルドするよう強化。さらに `deploy/sectortail.service` および `start-termux-prod.sh` から親プロセス全体の `NODE_ENV=production` を外して `startup_process_ops.py` の Next.js 子プロセス限定付与へ統一し、機密マスク済み詳細ログ出力と原因行優先エラー要約を追加。

### アップグレード時のご注意 (Upgrade Notice)
- **`systemd` / Termux 版 `v0.0.4`〜`v0.0.5` および旧版 `v0.0.1`〜`v0.0.3` からの更新について**:
  - **Ubuntu `systemd`（`/opt/sectortail`）**・**Android Termux（`start-termux-prod.sh`）**・またはグローバル環境変数 **`NODE_ENV=production`** で稼働中の `v0.0.4`〜`v0.0.5` 環境は、旧側アップデータ自体が `NODE_ENV=production` を継承しており Web UI 更新時に `devDependencies` が削除されてしまうため、一度だけ CLI／インストーラ（`sudo bash install-ubuntu-service.sh`、または `git pull --ff-only` 後に `setup-ubuntu.sh` / `setup-termux.sh`）で `v0.0.6` へ更新してください。
  - **`v0.0.1`〜`v0.0.3`** の環境（全 OS 共通）も引き続き初回のみ CLI／インストーラ／Docker での更新が必要です。`v0.0.6` 適用後はすべての対応ネイティブ環境で Web UI `/admin/update` が安全に動作します。

---

## [0.0.5] - 2026-12-15

### 追加 (Added)
- **終了済み通知の削除機能およびダッシュボード要確認の即時解消 (`notifications.py`, `dashboard_triage_service.py`, `TriageWidget.tsx`, `NotificationCenter.tsx`, `notifications/page.tsx`)**: 管理者または本人宛て通知の所有者が終了済み通知（`success`/`failed`/`cancelled`）を個別／一括削除できる `DELETE /api/notifications/{notification_id}` および `DELETE /api/notifications`（実行中タスクは `409` 保護、`security` 通知は隔離）を追加し、通知センターと `/notifications` に削除・**終了済みを削除** 操作を実装。あわせて既読済みおよび再試行済み (`superseded_by_retry`) の失敗通知をダッシュボード「ステータス＆要確認」から除外し、ワンクリック **確認済み** ボタンを追加。
- **未完成サーバーカード上の直接再ダウンロード導線 (`ServerCard.tsx`, `ServerCardModals.tsx`, `useServerCardActions.ts`)**: 導入未完了かつ停止中のサーバーカード（`!jar_ready`）に **ダウンロードを再試行** ボタンを追加し、失敗通知カードでも詳細展開なしで即 **再試行** を押せるよう改善。再試行開始時には境界検証付きで残存 `.part` ファイルを自動掃除し、同一サーバーの過去失敗通知へ `superseded_by_retry` と実行ユーザー既読を付与。

### 修正 (Fixed)
- **非稼働時のサーバー削除・ダウンロード再試行で発生する HTTP 500 の解消 (`task_manager.py`, `servers.py`)**: `TaskManager.has_active_task_for_server` が `task_types` 引数を受け取らず、メモリ上に進行中ダウンロードがない状態で `DELETE /api/servers/{server_id}` や `POST /api/servers/{server_id}/download-jar` を呼ぶと必ず `TypeError` (500) になっていた不具合を修正。さらに `TaskManager.purge_server_tasks` を追加し、`delete_server` が SQLite `PRAGMA foreign_keys=ON` 下でも全依存テーブルを子から親の順で安全整理（削除監査ログも `server_id=None` で記録）するよう堅牢化するとともに、`download-jar` の権限判定を `download/cancel` と統一。

### ドキュメント (Documentation)
- **OS・導入媒体別アンインストール手順ガイド新設および相互リンク (`docs/{en,ja}/uninstalling.md`, `index.md`, `README*`)**: Ubuntu `systemd`（`/opt/sectortail`）・Ubuntu 手動（Git/ZIP）・Windows 10/11・Docker / Docker Compose・Android Termux の 5 系統について「データ保持」と「完全削除」の双方を解説する常設ガイド第 20 番目 `uninstalling.md` を日英対称で新設し、`README`・`index.md`・`getting-started.md`・`deployment.md`・`operations.md`・`updating-and-rollback.md`・`troubleshooting-and-faq.md` から相互リンクを整備。

---

## [0.0.4] - 2026-12-15

### 修正 (Fixed)
- **オンライン更新等の再認証モーダル埋没ハング解消および進捗・再起動監視の堅牢化 (`ReauthModal`, `reauth.ts`, `layout.tsx`, `useSystemUpdateExecution.ts`, `UpdateRestartOverlay.tsx`, `update_service.py`)**: `ReauthModal` を `document.body` の React Portal 経由かつ `z-[10020]` で描画し、`Toaster` も `zIndex: 10050` へ引き上げることで、`UpdateConfirmModal`（`z-[10000]`）やネスト確認モーダル（`z-[60]`）の裏側に再認証ダイアログが隠れて「開始しています…」のまま進行しない不具合を解消。あわせて `Escape`/背景キャンセルと `ReauthCancelledError`（`isReauthCancelled`）による全 `withReauth` 呼び出し元での誤エラートースト抑止、`202 Accepted` 受領後への `setSystemRestarting(true)` 遅延、`verify_checksum`/`auto_rollback` 段階マッピング（`update.progress.auto_rolling_back_notice`）および高速再起動時の `idle` 応答からのヘルス待機遷移、さらにバックエンドの `_starting_job` 同時開始ガードと `202` 応答前での同期 `running` 状態初期化を実装。

### アップグレード時のご注意 (Upgrade Notice)
- **`v0.0.1` / `v0.0.2` / `v0.0.3` からの更新方法**: これらの旧バージョンには本リリースで修正された `ReauthModal` の表示階層不具合が残っているため、旧バージョンの管理画面（`/admin/update` のオンライン更新・手動 ZIP 更新の双方）から直接 `v0.0.4` へ更新することはできません。`v0.0.4` への更新時は一度ホスト側 CLI またはインストーラ（Ubuntu `systemd` 環境は `sudo bash install-ubuntu-service.sh`、Git クローン環境は `git pull --ff-only` 後に各 OS セットアップスクリプト再実行、Docker 環境は `git pull --ff-only && docker compose up -d --build`）で更新してください。`v0.0.4` 以降は Web UI `/admin/update` から通常通り更新できます。

---

## [0.0.3] - 2026-12-15

### 追加 (Added)
- **クロスプラットフォーム管理者緊急回復機能 (`recover-admin.sh`, `recover-admin.bat`, `scripts/recover_admin.py`)**: OS / コンテナホスト権限を信頼境界とする管理者復旧機能を実装。TTY `getpass` 対話パスワード設定（平文 CLI 引数は拒否）、有効期限付き `0600` 一時パスワード発行（`data/admin_recovery_password.txt`, `ADMIN_RECOVERY_TEMP_PASSWORD_TTL_MINUTES=30` / `users.recovery_password_expires_at`）、複数インスタンス誤操作防止（`--db-path` ＞ `--env-file` ＞ `--app-dir` 解決・曖昧な CWD 拒否・事前フィンガープリント表示・`--dry-run` / `--list-admins`）、POSIX `root` 自動降格と DB/WAL `0600` 保護、`--reset-mfa` / `--reset-passkeys` / `--reactivate` / `--create-admin` / `--no-password-reset`、Docker GUI / NAS 向け起動時ワンショットトリガー `<DATA_DIR>/RESET_ADMIN_REQUEST`（`ADMIN_RECOVERY_TRIGGER_ENABLED=true`、DB 更新前に削除）、ログイン画面の静的ヘルプモーダル `LoginRecoveryHelpModal`、既存セッション・Console WebSocket 即時遮断、監査ログ（`admin.emergency_recovery`, `auth.recovery_password.expired`）、および [管理者緊急回復ガイド](docs/ja/admin-recovery.md) を追加。
- **サーバーダウンロードのキャンセル・再試行・起動時孤立ジョブ修復**: `backend/services/server_download_jobs.py` のジョブ管理レジストリと `POST /api/servers/{server_id}/download/cancel`（RBAC・監査ログ `server_download_cancel` 対応）を追加し、`TaskManager` の `cancelling`/`cancelled` 状態管理、二重起動 `409` ガード、サーバー削除時の自動中断、`ServerCard` と通知カード（`type='server'`）の即時キャンセルボタン、失敗・キャンセル済みサーバー通知での `retry_endpoint` ワンクリック再試行、および起動時の `_reconcile_orphaned_job_notifications` 修復（`server`/`backup`/`restore`）を実装。
- **サーバーダウンロード用 3 段階タイムアウト設定 (`.env` / `config.py`)**: `SERVER_DOWNLOAD_CONNECT_TIMEOUT_SECONDS=30`、`SERVER_DOWNLOAD_STALL_TIMEOUT_SECONDS=60`、`SERVER_DOWNLOAD_TOTAL_TIMEOUT_SECONDS=900` を正の整数バリデーション付きで追加。

### 修正 (Fixed)
- **複数インスタンス環境における `.env` の `APP_PORT` 未反映および Next.js `/api/*` 誤転送の解消**: 開発・本番の全起動スクリプト（`start-{ubuntu,termux,windows}-{dev,prod}*`）、`deploy/sectortail.service`、`install-ubuntu-service.sh`、`scripts/startup_supervisor.py`、`frontend/next.config.js`、および `frontend/src/lib/api.ts` のポート解決順を `明示 HOST/PORT` ＞ `.env` `APP_HOST/APP_PORT` ＞ `0.0.0.0/11443` に統一し、同居インスタンス間でのポート `11443` 競合や WebUI ログインの別インスタンス誤転送を防止。
- **Bedrock 等のサーバーダウンロード停滞および `running` 通知残留の解消**: 64KB チャンクごとの過剰な SQLite 通知更新を `ThrottledSetupNotifier` でスロットル化し、Bedrock ダウンロード時のサイズ上限参照を `IMPORT_MAX_EXTRACT_BYTES` フォールバック付きで安全化、さらに HTTP/2 優先＋自動 IPv4・HTTP/1.1 フォールバック（`stream_url_to_file_with_resilience`）と無進捗／全体タイムアウトを全 16 サーバー種別へ適用。さらに `create_server` 時の二重タスク生成を解消し、ZIP 破損・タイムアウト・キャンセル・想定外例外のいずれでも一時ファイルとインストーラサブプロセスを確実に掃除して通知・タスク状態を終了状態へ遷移させるよう修正。

### セキュリティ (Security)
- **Docker Node.js ベースイメージ刷新 (`Dockerfile`)**: フロントエンドビルドおよびコンテナランタイムへコピーされる Node.js 基盤を EOL 済みの `node:20-bookworm-slim` から `node:22-bookworm-slim`（Node.js 22 LTS `22.24.0+`、2026 年 12 月公開の `CVE-2026-143941`〜`CVE-2026-143948` を含む脆弱性対策）へ移行。

---

## [0.0.2] - 2026-12-10

### 追加 (Added)
- **Ubuntu 最小権限 `systemd` インストーラ (`install-ubuntu-service.sh`)**: ログインシェルを持たない専用システムユーザー `sectortail` 配下に `/opt/sectortail` を構築する冪等スクリプトを新設。`/var/cache/sectortail` (`0750`) の事前作成、`ProtectHome=yes` 境界とユーザーホーム内ツールチェーン（`nvm` / `pyenv` 等）および `1024` 未満特権ポートの事前検証、拡張子なしバイナリの `+x` を維持する `--fix-permissions`、旧プロセス停止確認と WAL 整合コピーを伴う `--migrate-from`、および `--uninstall` / `--remove-user` に対応。
- **単一ハードニング済み `systemd` ユニット (`deploy/sectortail.service`)**: `User=sectortail`、`Group=sectortail`、`UMask=0027`、`KillMode=mixed`、`TimeoutStopSec=120`、`LimitNOFILE=65536`、`ProtectSystem=strict`、`ProtectHome=yes`、`PrivateTmp=yes`、`NoNewPrivileges=yes`、空 `CapabilityBoundingSet=`、`CacheDirectory=sectortail`、および `EnvironmentFile=` より前に配置した `Environment=` 既定値を定義。

### 変更 (Changed)
- **Ubuntu 起動／ロールバックおよび SQLite ファイル権限保護の強化**: 旧 `sectortail-backend.service` と `sectortail-frontend.service` を `deploy/sectortail.service` へ統合し、`start-ubuntu-prod.sh --install-systemd` はホーム配下実行時に `/opt/sectortail` 導入へ安全委譲するよう改善。`rollback.sh` へ `systemd` 稼働中ガードと無限再帰防止付き権限降格を追加し、`backend/database.py` で POSIX 環境の SQLite DB/WAL/SHM ファイル（`sector_tail.db*`）を `0600` に制限、`startup_supervisor.py` の非コンテナ停止待機上限を `45s` に拡大、`update_archive.py` / `rollback_update.py` のクリーン同期に `deploy/*.service` を追加。

---

## [0.0.1] - 2026-11-27

### 追加・新規公開 (Added)
- **マルチエディション Minecraft サーバー管理**: 6 カテゴリ **16 種類のサーバーソフトウェア**（`vanilla`, `bedrock`, `forge`, `neoforge`, `fabric`, `paper`, `purpur`, `folia`, `velocity`, `bungeecord`, `waterdogpe`, `viaproxy`, `geyser_standalone`, `bedrock_connect`, `mc_xbox_broadcast`, `youer`）の作成・起動・停止・再起動・複製・削除を統合提供。
- **リアルタイムコンソール・共有イベントバス・ファイル・データパック・プレイヤー管理**: ワンタイムチケット式 WebSocket コンソールに加え、アプリ全体の通知・タスク/状態遷移・ダッシュボード/アラート・指標を配信する共有イベント WebSocket（`WS /api/events/ws`、HTTP ポーリング自動フォールバック付）、`server.properties` エディタ、`resolve_within` 境界付きファイルマネージャー、アーカイブ圧縮（`zip` / `tar.gz`）＆展開（`zip` / `tar.gz` / `tgz` / `7z` / `rar`）、ワールド初期化と ZIP 入出力、専用 **データパック** 管理 UI（`world/datapacks/` 導入・Modrinth 導入・`.disabled` 切替・オンライン `/reload`）、プレイヤー／権限管理、**Modrinth・CurseForge・Hangar・SpigotMC** 連携検索・導入・更新確認、インベントリ 3D アイソメトリックアイテム描画。
- **自動ポート開放および 3 方式トンネリング連携**: UPnP IGD / NAT-PMP / PCP によるルーター自動ポートマッピング＆リース自動更新・ゲートウェイ診断、および `playit.gg`・Cloudflare (`cloudflared`)・FRP (`frpc`) 外部トンネル統合管理（SHA-256 検証済みバイナリの保護ディレクトリ `data/tunnels/` 導入対応）。
- **バックアップおよびサーバーインポート基盤**: 10 種類の保存先（`local`, `google_drive`, `s3`, `onedrive`, `dropbox`, `ftp`, `ftps`, `sftp`, `smb`, `webdav`）、暗号化バックアップ・プレビュー・復元、および 4 モードのサーバーインポート（`archive`, `folder`, `directory`, `orphan`）。
- **自動化・テレメトリ・アラート・通知**: 次回実行評価と確認ゲート付き多段 Cron スケジューラ、リアルタイム指標配信と日次ロールアップ、アラートルール（Dry-run シミュレータ付）およびインシデント承認管理、PDF レポート出力、Discord Bot / Webhook、SMTP メール送信。
- **セキュリティ・Passkeys・OIDC SSO・RBAC・内蔵 SFTP**: `argon2-cffi` ハッシュ、`joserfc` JWT、`HttpOnly` 認証 Cookie ＋ CSRF 検証（`X-CSRF-Token`）、初回ランダム管理者パスワードの生成と強制変更フロー（`/security`）、**Passkeys / WebAuthn**（パスワードレス認証・MFA 検証・再認証を `cbor_minimal` ＋ `cryptography` で実装）、**ユーザーログイン用 OIDC/OAuth2 SSO**（PKCE S256・HKDF 署名 state・バックアップ OAuth との分離・JIT 既定 OFF）、TOTP MFA＋ワンタイムリカバリーコード、再認証（`X-Reauth-Token`）、サーバースコープ付 RBAC・権限委任、構造化監査ログ、およびループバック既定の統合 SFTP（既定 OFF）。
- **クロスプラットフォーム・Docker・安全更新基盤**: Ubuntu（`setup-ubuntu.sh`, `start-ubuntu-prod.sh --install-systemd`）、Windows（`setup-windows.ps1`）、Docker / Docker Compose（`Dockerfile`, `docker-compose.yml`, 非 root `deploy/docker-entrypoint.sh`）、Android Termux 実験的対応（`setup-termux.sh`）、SHA-256 検証付き更新、CycloneDX 1.6 SBOM 生成、およびオフライン CLI ロールバック（`rollback.sh` / `rollback.bat`）。
- **ゆめかわ調パステル UI・日英対応・文書体系**: Tailwind CSS v4 ライト／ダーク UI、Next.js 16 `@serwist/next` PWA、`en_US` / `ja_JP` 翻訳とカスタム言語パック保護、`GPL-3.0-or-later` ライセンス整備（`LICENSE`, `NOTICE`, サードパーティ帰属 JSON）、および完全な日英ドキュメント体系（`docs/en/`, `docs/ja/`）。
