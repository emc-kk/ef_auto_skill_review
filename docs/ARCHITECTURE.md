# SE市場価値自動算出システム - アーキテクチャ設計書

## 1. システム概要

システムエンジニアのスキルシート（PDF/Excel）をアップロードすると、
AIがスキル情報を構造化抽出し、市場価値データベースと照合して
推定年収・単価レンジを自動算出するサーバーレスシステム。

## 2. アーキテクチャ

```
┌─────────────┐     ┌──────────────┐     ┌─────────────────┐
│  Frontend    │────▶│ API Gateway  │────▶│ Lambda          │
│  (React SPA) │     │  (REST API)  │     │  api-handler    │
└─────────────┘     └──────────────┘     └────────┬────────┘
                                                   │
                    ┌──────────────┐               │
                    │  S3 Bucket   │◀──────────────┤ (presigned URL)
                    │  (Upload)    │               │
                    └──────┬───────┘               │
                           │ S3 Event              │
                    ┌──────▼───────┐     ┌────────▼────────┐
                    │  Lambda      │     │  DynamoDB        │
                    │  parse-skill │────▶│  ├ Assessments   │
                    │  (Claude API)│     │  ├ MarketRates   │
                    └──────────────┘     │  └ SkillTaxonomy │
                                         └─────────────────┘
```

## 3. テーブル設計

### MarketRates テーブル
市場価値の参照データ（加藤さん側で投入）

```
PK: CATEGORY#<category>     (例: CATEGORY#backend)
SK: SKILL#<skill_name>      (例: SKILL#python)

Attributes:
  - skill_name: String       (Python, Java, AWS, etc.)
  - category: String         (backend, frontend, infra, pm, etc.)
  - demand_level: Number     (1-5, 市場需要度)
  - base_rate_low: Number    (単価下限 万円/月)
  - base_rate_high: Number   (単価上限 万円/月)
  - annual_low: Number       (年収下限 万円)
  - annual_high: Number      (年収上限 万円)
  - experience_multiplier: Map  {"1-3": 0.7, "3-5": 1.0, "5-10": 1.2, "10+": 1.4}
  - updated_at: String
```

### SkillTaxonomy テーブル
スキルの正規化・同義語マッピング

```
PK: ALIAS#<alias>           (例: ALIAS#react.js)
SK: CANONICAL               

Attributes:
  - canonical_name: String   (React)
  - category: String         (frontend)
  - weight: Number           (スコア重み)
```

### Assessments テーブル
算出結果の履歴

```
PK: ASSESS#<uuid>
SK: META

Attributes:
  - created_at: String
  - file_name: String
  - parsed_profile: Map      (抽出されたスキル情報)
  - scores: Map              (各軸のスコア)
  - estimated_annual: Map    {low, mid, high}
  - estimated_rate: Map      {low, mid, high}
  - confidence: Number       (算出信頼度 0-100)
  - breakdown: List          (スコア内訳)
```

## 4. Lambda関数

### 4.1 api-handler
- POST /upload → S3 presigned URL発行
- POST /assess → 即時算出（小さいファイル向け）
- GET  /assess/{id} → 算出結果取得
- GET  /rates → 市場レートデータ取得
- PUT  /rates → 市場レートデータ更新（管理者用）

### 4.2 parse-skill
- S3イベントトリガー
- Claude APIでスキルシート解析
- 構造化データをDynamoDBに保存
- 市場価値算出を実行

## 5. 市場価値算出ロジック

### Step 1: スキルシート解析（Claude API）
```json
{
  "name": "田中太郎",
  "years_experience": 8,
  "skills": [
    {"name": "Python", "years": 5, "level": "上級"},
    {"name": "AWS", "years": 3, "level": "中級"},
    {"name": "React", "years": 2, "level": "初級"}
  ],
  "certifications": ["AWS SAA", "応用情報"],
  "industries": ["金融", "製造"],
  "roles": ["バックエンド開発", "テックリード"],
  "project_count": 12,
  "management_experience": true,
  "team_size_max": 8
}
```

### Step 2: スコアリング（5軸）
1. **技術力スコア** (30%): スキル × 需要度 × 経験年数倍率
2. **経験値スコア** (25%): 総経験年数 × プロジェクト数 × 業界多様性
3. **マネジメントスコア** (15%): チーム規模 × PM経験
4. **資格スコア** (10%): 資格の市場価値加算
5. **希少性スコア** (20%): スキルの組み合わせの希少度

### Step 3: 市場価値算出
```
base_value = Σ(skill_rate × experience_multiplier × demand_level)
total_score = Σ(axis_score × weight)
estimated_annual = base_value × total_score_modifier
estimated_rate = estimated_annual / 12 × rate_factor
```

## 6. コスト試算（月間100件利用想定）

| サービス | 月額概算 |
|---------|---------|
| Lambda | ~$0.50 |
| API Gateway | ~$0.35 |
| DynamoDB (オンデマンド) | ~$1.00 |
| S3 | ~$0.10 |
| Claude API (Haiku) | ~$2.00 |
| **合計** | **~$4.00** |

## 7. Claude Code での実装手順

```bash
# 1. プロジェクト初期化
cd se-market-value
npm init -y

# 2. SAMテンプレートでインフラ定義
sam init

# 3. Lambda関数実装
# Claude Codeに「backend/handlers/の各ファイルを実装して」と指示

# 4. デプロイ
sam build
sam deploy --guided

# 5. フロント（オプション）
# S3 + CloudFront で静的ホスティング
```
