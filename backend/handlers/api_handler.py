"""
API Gateway Lambda Handler
REST APIエンドポイントの処理
"""
import json
import os
import uuid
import boto3
from datetime import datetime
from decimal import Decimal

dynamodb = boto3.resource("dynamodb")
s3 = boto3.client("s3")

ASSESSMENTS_TABLE = os.environ.get("ASSESSMENTS_TABLE", "se-market-value-assessments-dev")
MARKET_RATES_TABLE = os.environ.get("MARKET_RATES_TABLE", "se-market-value-rates-dev")
UPLOAD_BUCKET = os.environ.get("UPLOAD_BUCKET", "")


class DecimalEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super().default(obj)


def lambda_handler(event, context):
    """メインハンドラ"""
    path = event.get("path", "")
    method = event.get("httpMethod", "")

    # CORS preflight
    if method == "OPTIONS":
        return _cors_response(200, "")

    try:
        if path == "/upload" and method == "POST":
            return _handle_upload(event)
        elif path == "/assess" and method == "POST":
            return _handle_assess(event)
        elif path.startswith("/assess/") and method == "GET":
            assess_id = path.split("/assess/")[1]
            return _handle_get_assessment(assess_id)
        elif path == "/assessments" and method == "GET":
            return _handle_list_assessments(event)
        elif path == "/rates" and method == "GET":
            return _handle_get_rates()
        elif path == "/rates" and method == "PUT":
            return _handle_put_rates(event)
        else:
            return _cors_response(404, {"error": "Not Found"})
    except Exception as e:
        print(f"Error: {e}")
        return _cors_response(500, {"error": str(e)})


def _handle_upload(event):
    """S3 presigned URL発行"""
    body = json.loads(event.get("body", "{}"))
    file_name = body.get("file_name", "skill_sheet.pdf")
    content_type = body.get("content_type", "application/pdf")

    assess_id = str(uuid.uuid4())
    s3_key = f"uploads/{assess_id}/{file_name}"

    presigned_url = s3.generate_presigned_url(
        "put_object",
        Params={
            "Bucket": UPLOAD_BUCKET,
            "Key": s3_key,
            "ContentType": content_type,
        },
        ExpiresIn=300,
    )

    return _cors_response(200, {
        "upload_url": presigned_url,
        "assess_id": assess_id,
        "s3_key": s3_key,
    })


def _handle_assess(event):
    """即時算出（テキスト入力 or 小さいファイル向け）"""
    body = json.loads(event.get("body", "{}"))

    # 既にパース済みのプロファイルが渡された場合
    if "parsed_profile" in body:
        from lib.market_assessor import assess_market_value
        result = assess_market_value(body["parsed_profile"])

        # DynamoDB保存
        assess_id = str(uuid.uuid4())
        table = dynamodb.Table(ASSESSMENTS_TABLE)
        table.put_item(Item=_to_dynamo({
            "PK": f"ASSESS#{assess_id}",
            "SK": "META",
            "created_at": datetime.utcnow().isoformat(),
            "parsed_profile": body["parsed_profile"],
            **result,
        }))

        result["assess_id"] = assess_id
        return _cors_response(200, result)

    return _cors_response(400, {"error": "parsed_profile is required"})


def _handle_get_assessment(assess_id):
    """算出結果取得"""
    table = dynamodb.Table(ASSESSMENTS_TABLE)
    response = table.get_item(Key={"PK": f"ASSESS#{assess_id}", "SK": "META"})
    item = response.get("Item")
    if not item:
        return _cors_response(404, {"error": "Assessment not found"})
    return _cors_response(200, item)


def _handle_list_assessments(event):
    """算出結果一覧取得"""
    table = dynamodb.Table(ASSESSMENTS_TABLE)
    params = event.get("queryStringParameters") or {}
    limit = int(params.get("limit", "20"))

    response = table.scan(Limit=limit)
    items = response.get("Items", [])

    # META レコードのみ抽出して日付降順ソート
    assessments = [i for i in items if i.get("SK") == "META"]
    assessments.sort(key=lambda x: x.get("created_at", ""), reverse=True)

    return _cors_response(200, {"assessments": assessments})


def _handle_get_rates():
    """市場レートデータ取得"""
    table = dynamodb.Table(MARKET_RATES_TABLE)
    response = table.scan()
    items = response.get("Items", [])
    return _cors_response(200, {"rates": items})


def _handle_put_rates(event):
    """市場レートデータ更新（バッチ）"""
    body = json.loads(event.get("body", "{}"))
    rates = body.get("rates", [])

    table = dynamodb.Table(MARKET_RATES_TABLE)

    with table.batch_writer() as batch:
        for rate in rates:
            item = _to_dynamo({
                "PK": f"CATEGORY#{rate['category']}",
                "SK": f"SKILL#{rate['skill_name']}",
                "updated_at": datetime.utcnow().isoformat(),
                **rate,
            })
            batch.put_item(Item=item)

    return _cors_response(200, {"message": f"{len(rates)} rates updated"})


def _to_dynamo(data: dict) -> dict:
    """Python dict → DynamoDB互換型に変換"""
    result = {}
    for k, v in data.items():
        if isinstance(v, float):
            result[k] = Decimal(str(v))
        elif isinstance(v, dict):
            result[k] = _to_dynamo(v)
        elif isinstance(v, list):
            result[k] = [_to_dynamo(i) if isinstance(i, dict) else (Decimal(str(i)) if isinstance(i, float) else i) for i in v]
        else:
            result[k] = v
    return result


def _cors_response(status_code, body):
    """CORS付きレスポンス"""
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET,POST,PUT,OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type,Authorization",
        },
        "body": json.dumps(body, cls=DecimalEncoder, ensure_ascii=False),
    }
