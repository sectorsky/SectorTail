# 🌿 Sector-Tail - Minecraft Server Management Platform

> かわいく・直感的にMinecraftサーバーを管理する統合プラットフォーム

![License](https://img.shields.io/badge/license-MIT-blue)
![Python](https://img.shields.io/badge/Python-3.11+-yellow)
![Next.js](https://img.shields.io/badge/Next.js-16-black)
![React](https://img.shields.io/badge/React-19-61DAFB)
![Tailwind](https://img.shields.io/badge/Tailwind_CSS-v4-38B2AC)

専門知識不要で、誰でも簡単にMinecraftサーバーを構築・運用できるWebパネルです。
「ゆめかわ（Yumekawa）」をテーマにした、ぷっくりとした3D風のモダンでかわいらしいUIを採用しています。

---

## 📋 機能一覧

- ✅ **複数サーバー統合管理** - Vanilla, Paper, Forge, Fabric, Bedrock を一画面で管理
- ✅ **リアルタイムコンソール** - WebSocketによる遅延のないログ表示とコマンド送信
- ✅ **Java自動管理** - MCバージョンに合わせて最適なJava(JDK)を自動取得・切り替え
- ✅ **バックアップ/リストア** - ワンクリックでのZIPバックアップと復元
- ✅ **高機能ファイルマネージャー** - Web UI上での編集、ZIP圧縮/解凍、複数選択操作
- ✅ **SFTPサーバー内蔵** - FileZilla等を用いた高速なファイル転送（ポート2222）
- ✅ **プレイヤー管理** - OP権限付与、BAN、ホワイトリストのUI操作
- ✅ **Discord連携** - サーバー起動/停止の通知、双方向チャット同期（Webhook対応）
- ✅ **タスクスケジューラ** - cron形式でのバックアップや再起動の自動化
- ✅ **メトリクス分析** - CPU、メモリ、プレイヤー数の推移をグラフ表示
- ✅ **権限管理(RBAC)** - 管理者と一般ユーザーの権限制御
- ✅ **監査ログ** - 誰がいつ何をしたかの操作履歴を記録
- ✅ **PWA対応 (Serwist)** - スマホやPCのホーム画面にネイティブアプリとしてインストール可能
- ✅ **サーバー間ファイル転送** - 複数サーバー間でワールドやプラグインを直接コピー/移動
- ✅ **ゆめかわダークモード** - 目に優しいトワイライトネイビーとネオンパステルのUI

---

## 🛠️ テクノロジースタック

**Frontend:**
- Next.js 16 (App Router)
- React 19
- Tailwind CSS v4
- Framer Motion (滑らかなアニメーション)
- Serwist (モダンなPWA実装)
- Monaco Editor (高機能コードエディタ)

**Backend:**
- FastAPI (Python 3.11+)
- Pydantic v2 (厳格なデータバリデーション)
- SQLAlchemy 2.0 + aiosqlite (非同期DB操作)
- joserfc (セキュアなJWT認証)
- argon2-cffi (強力なパスワードハッシュ)
- asyncssh (内蔵SFTPサーバー)

---

## 🚀 セットアップ手順

### 必要環境

| ツール | 推奨バージョン |
|--------|-----------|
| Python | 3.11 以上 |
| Node.js | 20.x 以上 (React 19 / Next 16 に最適化) |
| npm     | 10.x 以上 |

---

### 🪟 Windows / 🐧 Ubuntu 共通セットアップ

#### 1. リポジトリをクローン
```bash
git clone https://github.com/yourname/sector-tail.git
cd sector-tail
```

#### 2. 環境変数（.env）の作成
プロジェクトの**ルートディレクトリ**にある `.env.example` をコピーして `.env` を作成します。
```bash
cp .env.example .env
```
`.env` をテキストエディタで開き、以下の項目を設定してください。
- `FRONTEND_PORT`: フロントエンドの起動ポート（デフォルト: 3000）
- `NEXT_ALLOWED_ORIGINS`: 開発中に別端末（スマホ等）からアクセスを許可するIP（例: `192.168.2.2,localhost`）
- `SECRET_KEY`: セキュリティのため、必ずランダムな長い文字列に変更してください。

#### 3. バックエンドのセットアップ
```bash
cd backend
python -m venv venv

# Windowsの場合:
venv\Scripts\activate
# Ubuntu/macOSの場合:
source venv/bin/activate

pip install -r requirements.txt
cd ..
```

#### 4. フロントエンドのセットアップ
```bash
cd frontend
npm install
cd ..
```

---

### 🎮 起動方法

Sector-Tailはバックエンドとフロントエンドの両方を起動する必要があります。
ターミナル（コマンドプロンプト）を2つ開いて実行してください。

**ターミナル1（バックエンド）:**
```bash
cd backend
# Windows: venv\Scripts\activate
# Ubuntu: source venv/bin/activate
python main.py
```

**ターミナル2（フロントエンド）:**
```bash
cd frontend
npm run dev
```
※ `npm run dev` を実行すると、自動的にルートディレクトリの `.env` を読み込み、指定されたポート（デフォルト `3000`）で起動します。

ブラウザで `http://localhost:3000` （または設定したIP:ポート）にアクセスしてください。
* 初期ログインユーザー: **admin**
* 初期パスワード: **admin**
*(※初回ログイン後、必ずパスワードを変更してください)*

---

### 🔧 本番環境での運用 (Ubuntu systemd)

本番環境向けにビルド・自動起動を設定する場合の手順です。

**フロントエンドのビルド:**
```bash
cd frontend
npm run build
```

**バックエンド自動起動 (`/etc/systemd/system/sector-tail-backend.service`):**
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

**フロントエンド自動起動 (`/etc/systemd/system/sector-tail-frontend.service`):**
```ini
[Unit]
Description=Sector-Tail Frontend
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/opt/sector-tail/frontend
ExecStart=/usr/bin/npm run start
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable sector-tail-backend sector-tail-frontend
sudo systemctl start sector-tail-backend sector-tail-frontend
```

---

## 📁 ディレクトリ構成

```text
sector-tail/
├── .env                 # 統合環境変数ファイル (ポート, IP, 認証キー等)
├── backend/             # FastAPI バックエンド
│   ├── main.py          # エントリーポイント
│   ├── models.py        # SQLAlchemy モデル
│   ├── schemas.py       # Pydantic v2 スキーマ
│   ├── core/            # 設定・セキュリティ (joserfc, argon2)
│   ├── routers/         # APIルーター
│   └── services/        # ビジネスロジック (Minecraftプロセス, SFTP等)
├── frontend/            # Next.js 16 フロントエンド
│   ├── next.config.js   # Next.js & Serwist(PWA) 設定
│   ├── src/app/         # App Router ページ & sw.ts (Service Worker)
│   ├── src/components/  # React 19 コンポーネント
│   └── src/hooks/       # カスタムフック
└── data/                # データ保存先 (gitignore対象)
    ├── lang/            # 多言語JSONファイル (i18n)
    └── sector_tail.db   # SQLiteデータベース
```

---

## 🎨 デザインについて (Yumekawa Style)

本プロジェクトは「ゆめかわ」をテーマにしたクレイモーフ（ぷっくりとした3D風）デザインを採用しています。
UIの拡張を行う際は、`frontend/src/app/globals.css` に定義されているカスタムプロパティ（`--color-pastel-blue` や `--shadow-puffy` 等）を活用してください。

### アイコン画像生成プロンプト
プレースホルダーのSVGアイコンをAI生成画像に差し替える場合は、以下のプロンプトを参考にしてください。

```text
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

---

## 🔒 セキュリティに関する注意事項

1. **デフォルトパスワードの変更**: 初回起動後、速やかに `admin` ユーザーのパスワードを変更してください。
2. **SECRET_KEYの変更**: `.env` 内の `SECRET_KEY` は、推測不可能な32文字以上のランダムな文字列に変更してください。
3. **リバースプロキシの利用**: インターネットに公開する場合は、NginxやCloudflare Tunnels等を利用し、HTTPS化することを強く推奨します。

---

## 📝 ライセンス

MIT License

---

© 2026 Shimarisu All Rights Reserved.
