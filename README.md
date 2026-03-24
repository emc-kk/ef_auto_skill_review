# SE Market Value - 市場価値自動算出システム

SEのスキルシート（PDF/Excel/CSV）をアップロードすると、Claude API（Haiku）がスキル情報を構造化抽出し、市場レートDBと照合して推定年収・単価レンジを5軸評価で自動算出するサーバーレスシステム。

## アーキテクチャ

- **Frontend**: React (Vite) SPA
- **API**: API Gateway + Lambda (Python 3.12) × 2本
- **AI解析**: Claude API (Haiku) でスキルシート → 構造化JSON
- **DB**: DynamoDB × 3テーブル（オンデマンド課金）
- **Storage**: S3（アップロード用、7日自動削除）
- **IaC**: AWS SAM
- **月額コスト**: ~$4（100件/月想定）

## ディレクトリ構成

```
├── template.yaml              # AWS SAM テンプレート
├── backend/
│   ├── handlers/
│   │   ├── api_handler.py     # REST APIエンドポイント
│   │   └── parse_handler.py   # S3トリガー（スキルシート解析）
│   ├── lib/
│   │   ├── skill_parser.py    # Claude APIでスキルシート解析
│   │   └── market_assessor.py # 市場価値算出エンジン（5軸評価）
│   └── requirements.txt
├── frontend/                  # React SPA (Vite)
├── scripts/
│   └── seed_rates.py          # 市場レートデータ投入
└── docs/
    └── ARCHITECTURE.md        # 設計書
```

## API

| Method | Path | 説明 |
|--------|------|------|
| POST | /upload | S3 presigned URL発行 |
| POST | /assess | 即時算出（パース済みプロファイル投入） |
| GET | /assess/{id} | 算出結果取得 |
| GET | /assessments | 算出結果一覧 |
| GET | /rates | 市場レートデータ取得 |
| PUT | /rates | 市場レートデータ更新（管理者用） |

## 5軸評価

| 軸 | 重み | 主な要素 |
|----|------|---------|
| 技術力 | 30% | スキル × 需要度 × 経験年数倍率 |
| 経験値 | 25% | 総経験年数 × プロジェクト数 × 業界多様性 |
| 希少性 | 20% | スキル組み合わせの市場希少度 |
| マネジメント | 15% | チーム規模 × PM/PL経験 |
| 資格 | 10% | 資格の市場付加価値 |

## セットアップ

### 事前準備

```bash
# Anthropic API KeyをSSMに保存
aws ssm put-parameter \
  --name "/se-market-value/anthropic-api-key" \
  --type "SecureString" \
  --value "sk-ant-xxxxxx"
```

### デプロイ

```bash
sam build
sam deploy --guided
```

### 市場レートデータ投入

```bash
python scripts/seed_rates.py              # デフォルトデータ
python scripts/seed_rates.py -f rates.csv  # CSVから投入
```

### フロントエンド開発

```bash
cd frontend
npm install
npm run dev
```
