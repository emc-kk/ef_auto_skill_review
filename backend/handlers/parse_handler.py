"""
S3トリガー Lambda Handler
スキルシートアップロード → Claude API解析 → 市場価値算出 → DynamoDB保存
"""
import json
import os
import urllib.parse
import boto3
from datetime import datetime

s3 = boto3.client("s3")
dynamodb = boto3.resource("dynamodb")

ASSESSMENTS_TABLE = os.environ.get("ASSESSMENTS_TABLE", "se-market-value-assessments-dev")


def lambda_handler(event, context):
    """S3 ObjectCreated イベントハンドラ"""
    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key = urllib.parse.unquote_plus(record["s3"]["object"]["key"])

        print(f"Processing: s3://{bucket}/{key}")

        # assess_id をS3キーから抽出 (uploads/{assess_id}/{filename})
        parts = key.split("/")
        if len(parts) < 3:
            print(f"Unexpected key format: {key}")
            continue

        assess_id = parts[1]
        file_name = parts[2]

        try:
            # S3からファイル取得
            response = s3.get_object(Bucket=bucket, Key=key)
            file_content = response["Body"].read()
            content_type = response.get("ContentType", "application/octet-stream")

            # ファイルタイプ判定
            file_type = _detect_file_type(file_name, content_type)

            # Excel/CSVの場合はテキスト抽出
            if file_type in ("xlsx", "csv"):
                file_content = _extract_text_from_tabular(file_content, file_type)
                content_type = "text/plain"

            # Claude APIでスキルシート解析
            from lib.skill_parser import parse_skill_sheet_sync
            parsed_profile = parse_skill_sheet_sync(file_content, content_type, file_name)
            print(f"Parsed profile: {json.dumps(parsed_profile, ensure_ascii=False)[:500]}")

            # 市場価値算出
            from lib.market_assessor import assess_market_value
            assessment = assess_market_value(parsed_profile)
            print(f"Assessment scores: {assessment['scores']}")

            # DynamoDB保存
            table = dynamodb.Table(ASSESSMENTS_TABLE)
            from handlers.api_handler import _to_dynamo
            table.put_item(Item=_to_dynamo({
                "PK": f"ASSESS#{assess_id}",
                "SK": "META",
                "created_at": datetime.utcnow().isoformat(),
                "file_name": file_name,
                "s3_key": key,
                "status": "completed",
                "parsed_profile": parsed_profile,
                **assessment,
            }))

            print(f"Assessment {assess_id} saved successfully")

        except Exception as e:
            print(f"Error processing {key}: {e}")
            # エラー状態をDynamoDBに保存
            table = dynamodb.Table(ASSESSMENTS_TABLE)
            table.put_item(Item={
                "PK": f"ASSESS#{assess_id}",
                "SK": "META",
                "created_at": datetime.utcnow().isoformat(),
                "file_name": file_name,
                "status": "error",
                "error_message": str(e),
            })
            raise


def _detect_file_type(file_name: str, content_type: str) -> str:
    """ファイルタイプ判定"""
    name_lower = file_name.lower()
    if name_lower.endswith(".pdf"):
        return "pdf"
    elif name_lower.endswith(".xlsx") or name_lower.endswith(".xls"):
        return "xlsx"
    elif name_lower.endswith(".csv"):
        return "csv"
    elif name_lower.endswith(".txt") or name_lower.endswith(".md"):
        return "text"
    elif "pdf" in content_type:
        return "pdf"
    elif "spreadsheet" in content_type or "excel" in content_type:
        return "xlsx"
    return "text"


def _extract_text_from_tabular(file_content: bytes, file_type: str) -> bytes:
    """Excel/CSVからテキスト抽出"""
    if file_type == "csv":
        return file_content  # CSVはそのままテキスト

    # Excelはopenpyxlで読み取り
    try:
        import openpyxl
        from io import BytesIO

        wb = openpyxl.load_workbook(BytesIO(file_content), data_only=True)
        text_parts = []

        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            text_parts.append(f"=== シート: {sheet_name} ===")
            for row in ws.iter_rows(values_only=True):
                cells = [str(cell) if cell is not None else "" for cell in row]
                if any(cells):
                    text_parts.append("\t".join(cells))

        return "\n".join(text_parts).encode("utf-8")

    except ImportError:
        # openpyxlがない場合はバイナリをそのまま返す（Claude APIがPDFとして処理）
        return file_content
