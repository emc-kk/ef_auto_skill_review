"""
スキルシート解析モジュール
Claude APIを使ってスキルシートから構造化データを抽出する
"""
import json
import base64
import os
import httpx
import boto3

_cached_api_key = None


def _get_api_key():
    global _cached_api_key
    if _cached_api_key:
        return _cached_api_key
    ssm_name = os.environ.get("ANTHROPIC_API_KEY_SSM_NAME", "/se-market-value/anthropic-api-key")
    try:
        ssm = boto3.client("ssm")
        resp = ssm.get_parameter(Name=ssm_name, WithDecryption=True)
        _cached_api_key = resp["Parameter"]["Value"]
    except Exception:
        _cached_api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    return _cached_api_key
MODEL = "claude-haiku-4-5-20251001"  # コスト最適化: Haiku使用

PARSE_SYSTEM_PROMPT = """あなたはSEのスキルシートを解析する専門家です。
アップロードされたスキルシート（PDF/Excel/テキスト）から以下の情報を正確に抽出し、
JSON形式のみで返してください。マークダウンやコードブロックは不要です。

出力フォーマット:
{
  "name": "氏名（匿名の場合はnull）",
  "age": 年齢（数値、不明ならnull）,
  "gender": "性別（不明ならnull）",
  "years_experience": 総経験年数（数値）,
  "skills": [
    {
      "name": "スキル名（正規化: 例 React.js → React）",
      "category": "backend|frontend|infrastructure|database|mobile|ai_ml|devops|security|pm|other",
      "years": 経験年数（数値）,
      "level": "beginner|intermediate|advanced|expert",
      "last_used_year": 最終使用年（数値、不明ならnull）
    }
  ],
  "certifications": [
    {
      "name": "資格名",
      "year": 取得年（数値、不明ならnull）,
      "category": "aws|azure|gcp|oracle|cisco|security|pm|japanese_national|other"
    }
  ],
  "industries": ["金融", "製造", ...],
  "roles": [
    {
      "title": "役割名（例: バックエンド開発、PL、PM）",
      "is_management": true/false
    }
  ],
  "projects": [
    {
      "summary": "プロジェクト概要（1行）",
      "duration_months": 期間（月数）,
      "team_size": チーム規模（数値、不明ならnull）,
      "role": "担当役割",
      "technologies": ["使用技術"],
      "industry": "業界"
    }
  ],
  "education": {
    "degree": "最終学歴",
    "field": "専攻",
    "university": "大学名（不明ならnull）"
  },
  "management_experience": {
    "has_experience": true/false,
    "max_team_size": 最大チーム規模（数値）,
    "roles": ["PL", "PM", "テックリード", ...]
  },
  "languages": [
    {"language": "日本語", "level": "native|business|conversational|basic"}
  ],
  "raw_text_summary": "スキルシートの要約（200文字以内）"
}

注意事項:
- スキル名は一般的な表記に正規化（React.js→React, AWS→AWS, Python3→Python）
- 経験年数は記載がなければプロジェクト期間から推算
- レベルは記載がなければ経験年数から推定（1-2年:beginner, 2-4年:intermediate, 4-7年:advanced, 7年+:expert）
- 不明な項目はnullにし、推測で埋めない
"""


async def parse_skill_sheet(file_content: bytes, file_type: str, file_name: str) -> dict:
    """
    スキルシートファイルを解析して構造化データを返す

    Args:
        file_content: ファイルのバイナリデータ
        file_type: MIMEタイプ (application/pdf, application/vnd.openxmlformats-officedocument.spreadsheetml.sheet, text/plain)
        file_name: ファイル名

    Returns:
        dict: 構造化されたスキル情報
    """
    messages = _build_messages(file_content, file_type, file_name)

    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": _get_api_key(),
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": MODEL,
                "max_tokens": 4096,
                "system": PARSE_SYSTEM_PROMPT,
                "messages": messages,
            },
        )
        response.raise_for_status()
        data = response.json()

    raw_text = "".join(
        block["text"] for block in data["content"] if block["type"] == "text"
    )

    # JSON抽出（```json ... ``` でラップされている場合に対応）
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1]
        cleaned = cleaned.rsplit("```", 1)[0]

    return json.loads(cleaned)


def _build_messages(file_content: bytes, file_type: str, file_name: str) -> list:
    """Claude APIリクエスト用のメッセージを構築"""
    b64 = base64.standard_b64encode(file_content).decode("utf-8")

    if file_type == "application/pdf":
        return [
            {
                "role": "user",
                "content": [
                    {
                        "type": "document",
                        "source": {
                            "type": "base64",
                            "media_type": "application/pdf",
                            "data": b64,
                        },
                    },
                    {
                        "type": "text",
                        "text": f"このスキルシート「{file_name}」を解析してください。",
                    },
                ],
            }
        ]
    else:
        # Excel/CSV/テキストの場合はテキスト抽出済みの前提
        # Lambda側でテキスト抽出してからここに渡す
        text_content = file_content.decode("utf-8", errors="replace")
        return [
            {
                "role": "user",
                "content": f"以下のスキルシート「{file_name}」の内容を解析してください。\n\n{text_content}",
            }
        ]


def parse_skill_sheet_sync(file_content: bytes, file_type: str, file_name: str) -> dict:
    """同期版（Lambda用）"""
    import asyncio
    return asyncio.run(parse_skill_sheet(file_content, file_type, file_name))
