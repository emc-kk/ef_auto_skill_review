"""
市場レートデータ投入スクリプト
加藤さん側でCSV/JSONで市場データを準備 → このスクリプトで一括投入

Usage:
  python seed_rates.py                    # デフォルトデータ投入
  python seed_rates.py --file rates.json  # JSONファイルから投入
  python seed_rates.py --file rates.csv   # CSVファイルから投入
"""
import argparse
import json
import csv
import boto3
from decimal import Decimal
from datetime import datetime

TABLE_NAME = "se-market-value-rates-dev"
dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(TABLE_NAME)


# ============================================
# デフォルト市場レートデータ（2026年版）
# 加藤さん側で実データに差し替え可能
# ============================================
DEFAULT_RATES = [
    # Backend Languages
    {"category": "backend", "skill_name": "Python",      "demand_level": 5, "base_rate_low": 55, "base_rate_high": 100, "annual_low": 500, "annual_high": 1100},
    {"category": "backend", "skill_name": "Java",        "demand_level": 4, "base_rate_low": 50, "base_rate_high": 95,  "annual_low": 450, "annual_high": 1000},
    {"category": "backend", "skill_name": "Go",          "demand_level": 5, "base_rate_low": 60, "base_rate_high": 110, "annual_low": 550, "annual_high": 1200},
    {"category": "backend", "skill_name": "Rust",        "demand_level": 4, "base_rate_low": 65, "base_rate_high": 120, "annual_low": 600, "annual_high": 1300},
    {"category": "backend", "skill_name": "Ruby",        "demand_level": 3, "base_rate_low": 50, "base_rate_high": 90,  "annual_low": 450, "annual_high": 900},
    {"category": "backend", "skill_name": "PHP",         "demand_level": 3, "base_rate_low": 40, "base_rate_high": 80,  "annual_low": 380, "annual_high": 800},
    {"category": "backend", "skill_name": "C#",          "demand_level": 4, "base_rate_low": 50, "base_rate_high": 90,  "annual_low": 450, "annual_high": 950},
    {"category": "backend", "skill_name": "Scala",       "demand_level": 3, "base_rate_low": 60, "base_rate_high": 110, "annual_low": 550, "annual_high": 1100},
    {"category": "backend", "skill_name": "TypeScript",  "demand_level": 5, "base_rate_low": 55, "base_rate_high": 105, "annual_low": 500, "annual_high": 1100},

    # Frontend
    {"category": "frontend", "skill_name": "React",      "demand_level": 5, "base_rate_low": 55, "base_rate_high": 100, "annual_low": 480, "annual_high": 1050},
    {"category": "frontend", "skill_name": "Vue",        "demand_level": 4, "base_rate_low": 50, "base_rate_high": 90,  "annual_low": 430, "annual_high": 900},
    {"category": "frontend", "skill_name": "Angular",    "demand_level": 3, "base_rate_low": 50, "base_rate_high": 85,  "annual_low": 420, "annual_high": 850},
    {"category": "frontend", "skill_name": "Next.js",    "demand_level": 5, "base_rate_low": 60, "base_rate_high": 105, "annual_low": 520, "annual_high": 1100},
    {"category": "frontend", "skill_name": "Svelte",     "demand_level": 3, "base_rate_low": 55, "base_rate_high": 95,  "annual_low": 480, "annual_high": 950},

    # Infrastructure / DevOps
    {"category": "infrastructure", "skill_name": "AWS",         "demand_level": 5, "base_rate_low": 60, "base_rate_high": 110, "annual_low": 520, "annual_high": 1150},
    {"category": "infrastructure", "skill_name": "GCP",         "demand_level": 4, "base_rate_low": 60, "base_rate_high": 105, "annual_low": 500, "annual_high": 1100},
    {"category": "infrastructure", "skill_name": "Azure",       "demand_level": 4, "base_rate_low": 55, "base_rate_high": 100, "annual_low": 480, "annual_high": 1050},
    {"category": "infrastructure", "skill_name": "Kubernetes",  "demand_level": 5, "base_rate_low": 65, "base_rate_high": 115, "annual_low": 580, "annual_high": 1200},
    {"category": "infrastructure", "skill_name": "Docker",      "demand_level": 5, "base_rate_low": 55, "base_rate_high": 95,  "annual_low": 480, "annual_high": 1000},
    {"category": "infrastructure", "skill_name": "Terraform",   "demand_level": 5, "base_rate_low": 60, "base_rate_high": 110, "annual_low": 550, "annual_high": 1150},

    # Database
    {"category": "database", "skill_name": "PostgreSQL",  "demand_level": 4, "base_rate_low": 50, "base_rate_high": 90,  "annual_low": 430, "annual_high": 950},
    {"category": "database", "skill_name": "MySQL",       "demand_level": 3, "base_rate_low": 45, "base_rate_high": 80,  "annual_low": 400, "annual_high": 850},
    {"category": "database", "skill_name": "MongoDB",     "demand_level": 3, "base_rate_low": 50, "base_rate_high": 85,  "annual_low": 420, "annual_high": 880},
    {"category": "database", "skill_name": "Redis",       "demand_level": 4, "base_rate_low": 50, "base_rate_high": 90,  "annual_low": 430, "annual_high": 920},
    {"category": "database", "skill_name": "DynamoDB",    "demand_level": 4, "base_rate_low": 55, "base_rate_high": 95,  "annual_low": 470, "annual_high": 1000},

    # AI/ML
    {"category": "ai_ml", "skill_name": "Machine Learning",  "demand_level": 5, "base_rate_low": 70, "base_rate_high": 130, "annual_low": 650, "annual_high": 1400},
    {"category": "ai_ml", "skill_name": "Deep Learning",     "demand_level": 5, "base_rate_low": 75, "base_rate_high": 140, "annual_low": 700, "annual_high": 1500},
    {"category": "ai_ml", "skill_name": "LLM",               "demand_level": 5, "base_rate_low": 80, "base_rate_high": 150, "annual_low": 750, "annual_high": 1600},
    {"category": "ai_ml", "skill_name": "MLOps",             "demand_level": 5, "base_rate_low": 70, "base_rate_high": 120, "annual_low": 620, "annual_high": 1300},
    {"category": "ai_ml", "skill_name": "Data Engineering",  "demand_level": 5, "base_rate_low": 65, "base_rate_high": 115, "annual_low": 580, "annual_high": 1200},

    # Mobile
    {"category": "mobile", "skill_name": "Swift",       "demand_level": 4, "base_rate_low": 55, "base_rate_high": 100, "annual_low": 480, "annual_high": 1000},
    {"category": "mobile", "skill_name": "Kotlin",      "demand_level": 4, "base_rate_low": 55, "base_rate_high": 100, "annual_low": 480, "annual_high": 1000},
    {"category": "mobile", "skill_name": "Flutter",     "demand_level": 4, "base_rate_low": 55, "base_rate_high": 95,  "annual_low": 470, "annual_high": 980},
    {"category": "mobile", "skill_name": "React Native","demand_level": 4, "base_rate_low": 50, "base_rate_high": 90,  "annual_low": 450, "annual_high": 950},

    # Security
    {"category": "security", "skill_name": "Security Engineering", "demand_level": 5, "base_rate_low": 70, "base_rate_high": 130, "annual_low": 650, "annual_high": 1400},
    {"category": "security", "skill_name": "Penetration Testing",  "demand_level": 4, "base_rate_low": 65, "base_rate_high": 120, "annual_low": 600, "annual_high": 1250},

    # PM
    {"category": "pm", "skill_name": "Project Management",  "demand_level": 4, "base_rate_low": 55, "base_rate_high": 110, "annual_low": 500, "annual_high": 1100},
    {"category": "pm", "skill_name": "Scrum Master",        "demand_level": 3, "base_rate_low": 50, "base_rate_high": 95,  "annual_low": 450, "annual_high": 950},
    {"category": "pm", "skill_name": "Product Management",  "demand_level": 5, "base_rate_low": 60, "base_rate_high": 120, "annual_low": 550, "annual_high": 1200},
]


def seed_default():
    """デフォルトデータ投入"""
    print(f"Seeding {len(DEFAULT_RATES)} rates to {TABLE_NAME}...")
    with table.batch_writer() as batch:
        for rate in DEFAULT_RATES:
            item = {
                "PK": f"CATEGORY#{rate['category']}",
                "SK": f"SKILL#{rate['skill_name']}",
                "updated_at": datetime.utcnow().isoformat(),
            }
            for k, v in rate.items():
                if isinstance(v, float):
                    item[k] = Decimal(str(v))
                elif isinstance(v, int):
                    item[k] = v
                else:
                    item[k] = v
            batch.put_item(Item=item)
    print("Done!")


def seed_from_json(filepath: str):
    """JSONファイルから投入"""
    with open(filepath) as f:
        rates = json.load(f)
    print(f"Seeding {len(rates)} rates from {filepath}...")
    with table.batch_writer() as batch:
        for rate in rates:
            item = {
                "PK": f"CATEGORY#{rate['category']}",
                "SK": f"SKILL#{rate['skill_name']}",
                "updated_at": datetime.utcnow().isoformat(),
            }
            for k, v in rate.items():
                if isinstance(v, (float, int)):
                    item[k] = Decimal(str(v))
                else:
                    item[k] = v
            batch.put_item(Item=item)
    print("Done!")


def seed_from_csv(filepath: str):
    """CSVファイルから投入
    CSV形式: category,skill_name,demand_level,base_rate_low,base_rate_high,annual_low,annual_high
    """
    with open(filepath, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rates = list(reader)
    print(f"Seeding {len(rates)} rates from {filepath}...")
    with table.batch_writer() as batch:
        for rate in rates:
            item = {
                "PK": f"CATEGORY#{rate['category']}",
                "SK": f"SKILL#{rate['skill_name']}",
                "updated_at": datetime.utcnow().isoformat(),
                "category": rate["category"],
                "skill_name": rate["skill_name"],
                "demand_level": int(rate["demand_level"]),
                "base_rate_low": Decimal(rate["base_rate_low"]),
                "base_rate_high": Decimal(rate["base_rate_high"]),
                "annual_low": Decimal(rate["annual_low"]),
                "annual_high": Decimal(rate["annual_high"]),
            }
            batch.put_item(Item=item)
    print("Done!")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="市場レートデータ投入")
    parser.add_argument("--file", "-f", help="データファイルパス（JSON or CSV）")
    parser.add_argument("--table", "-t", help="テーブル名", default=TABLE_NAME)
    args = parser.parse_args()

    if args.table:
        TABLE_NAME = args.table
        table = dynamodb.Table(TABLE_NAME)

    if args.file:
        if args.file.endswith(".json"):
            seed_from_json(args.file)
        elif args.file.endswith(".csv"):
            seed_from_csv(args.file)
        else:
            print("Unsupported file format. Use .json or .csv")
    else:
        seed_default()
