# 🌿 Sector-Tail - Minecraft Server Management Platform

> かわいく・直感的にMinecraftサーバーを管理する統合プラットフォーム

![License](https://img.shields.io/badge/license-MIT-blue)
![Python](https://img.shields.io/badge/Python-3.11+-yellow)
![Next.js](https://img.shields.io/badge/Next.js-14-black)

---

## 📋 機能一覧

- ✅ **複数サーバー統合管理** - 複数のMinecraftサーバーを一画面で管理
- ✅ **リアルタイムコンソール** - WebSocketによるリアルタイムログ表示
- ✅ **Java自動管理** - MCバージョンに合わせてJavaを自動取得・切り替え
- ✅ **バックアップ/リストア** - ワンクリックバックアップ、スケジュール実行
- ✅ **ファイルマネージャー** - Web UIでサーバーファイルを管理
- ✅ **SFTP内蔵** - FileZilla等での高速転送
- ✅ **プレイヤー管理** - OP/BAN/Whitelist操作
- ✅ **Discord連携** - 通知・双方向チャット同期
- ✅ **タスクスケジューラ** - cron形式でタスク自動実行
- ✅ **メトリクス分析** - CPU/メモリ/プレイヤー数のグラフ表示
- ✅ **権限管理(RBAC)** - 管理者/一般ユーザーの権限制御
- ✅ **監査ログ** - 操作履歴の記録・表示
- ✅ **PWA対応** - スマホのホーム画面に追加可能
- ✅ **サーバー間ファイル転送** - UI上でサーバー間のファイルコピー/移動
- ✅ **ゆめかわダークモード** - ネオン調パステルカラーのダークUI

---

## 🚀 セットアップ手順

### 必要環境

| ツール | バージョン |
|--------|-----------|
| Python | 3.11以上 |
| Node.js | 18以上 |
| npm     | 9以上 |

---

### 🪟 Windows セットアップ

#### 1. Python インストール
```
https://www.python.org/downloads/ から Python 3.11以上をダウンロード
インストール時に「Add Python to PATH」にチェックを入れる
```

#### 2. Node.js インストール
```
https://nodejs.org/ から LTS版をダウンロード・インストール
```

#### 3. リポジトリをクローン
```cmd
git clone https://github.com/yourname/sector-tail.git
cd sector-tail
```

#### 4. バックエンドのセットアップ
```cmd
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

#### 5. .env ファイルの作成
```cmd
copy ..\\.env.example ..\\.env
```
`.env` を開き、`SECRET_KEY` を安全な文字列に変更してください。

#### 6. フロントエンドのセットアップ
```cmd
cd ..\frontend
npm install
```

#### 7. 起動
バックエンド（コマンドプロンプト1）:
```cmd
cd backend
venv\Scripts\activate
python main.py
```

フロントエンド（コマンドプロンプト2）:
```cmd
cd frontend
npm run dev
```

ブラウザで `http://localhost:3000` にアクセス。
初期ログイン: **admin / admin**

---

### 🐧 Ubuntu セットアップ

#### 1. 必要ツールのインストール
```bash
sudo apt update
sudo apt install -y python3.11 python3.11-venv python3-pip git

# Node.js 18+ インストール
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt install -y nodejs
```

#### 2. リポジトリをクローン
```bash
git clone https://github.com/yourname/sector-tail.git
cd sector-tail
```

#### 3. バックエンドのセットアップ
```bash
cd backend
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

#### 4. .env ファイルの作成
```bash
cp .env.example .env
nano .env  # SECRET_KEY を変更
```

#### 5. フロントエンドのセットアップ
```bash
cd ../frontend
npm install
npm run build  # 本番ビルド
```

#### 6. 起動

バックエンド:
```bash
cd backend
source venv/bin/activate
python main.py
```

フロントエンド（開発）:
```bash
cd frontend
npm run dev
```

フロントエンド（本番）:
```bash
cd frontend
npm start
```

---

### 🔧 自動起動設定 (Ubuntu systemd)

**バックエンド** `/etc/systemd/system/sector-tail-backend.service`:
```ini
[Unit]
Description=Sector-Tail Backend
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/opt/sector-tail/backend
ExecStart=/opt/sector-tail/backend/venv/bin/python main.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

**フロントエンド** `/etc/systemd/system/sector-tail-frontend.service`:
```ini
[Unit]
Description=Sector-Tail Frontend
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/opt/sector-tail/frontend
ExecStart=/usr/bin/npm start
Restart=always
RestartSec=5
Environment=PORT=3000

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable sector-tail-backend sector-tail-frontend
sudo systemctl start sector-tail-backend sector-tail-frontend
```

---

## 📁 ディレクトリ構成

```
sector-tail/
├── README.md
├── .gitignore
├── .env.example
├── backend/                # FastAPI バックエンド
│   ├── main.py             # エントリーポイント
│   ├── models.py           # SQLAlchemy モデル
│   ├── schemas.py          # Pydantic スキーマ
│   ├── database.py         # DB接続
│   ├── requirements.txt
│   ├── core/               # 設定・セキュリティ
│   ├── routers/            # APIルーター
│   └── services/           # ビジネスロジック
├── frontend/               # Next.js フロントエンド
│   ├── src/app/            # App Router ページ
│   ├── src/components/     # Reactコンポーネント
│   ├── src/lib/            # API クライアント
│   └── public/             # 静的ファイル
└── data/                   # データ (gitignore対象)
    ├── lang/               # 多言語JSONファイル
    └── sector_tail.db      # SQLiteデータベース
```

---

## 🎨 デザインについて

### アイコン画像生成プロンプト
以下のプロンプトを使用してアイコンを生成し、`/frontend/public/images/` に配置してください:

```
"A high-quality 3D puffy icon of [item], soft clay style, pastel colors, glossy finish, isometric, isolated on white background"
```

| ファイル名 | プロンプト内 [item] |
|-----------|---------------------|
| `logo.png` | cute green grass block from Minecraft |
| `vanilla.png` | Minecraft grass block |
| `paper.png` | white paper scroll |
| `forge.png` | metal cogwheel gear |
| `fabric.png` | colorful fabric spool |
| `bedrock.png` | grey bedrock stone |
| `icon-192.png` | cute Minecraft creeper face |
| `icon-512.png` | cute Minecraft creeper face |

---

## 🌐 デフォルトURL・ポート

| サービス | URL |
|---------|-----|
| フロントエンド | http://localhost:3000 |
| バックエンドAPI | http://localhost:11443 |
| API ドキュメント | http://localhost:11443/api/docs |
| SFTP | localhost:2222 |

---

## 🔒 セキュリティ

- 初回起動後は必ず **admin パスワードを変更**してください
- `.env` の `SECRET_KEY` を必ず変更してください
- 外部公開する場合はリバースプロキシ(nginx等)経由でHTTPS化を推奨

---

## 📝 ライセンス

MIT License

---

© 2026 Shimarisu All Rights Reserved.
