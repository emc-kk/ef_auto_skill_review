"""
市場価値算出エンジン
5軸スコアリングで年収・単価レンジを算出する
"""
import os
import boto3
from decimal import Decimal
from typing import Optional

dynamodb = boto3.resource("dynamodb")
rates_table = dynamodb.Table(os.environ.get("MARKET_RATES_TABLE", "se-market-value-rates-dev"))
taxonomy_table = dynamodb.Table(os.environ.get("SKILL_TAXONOMY_TABLE", "se-market-value-taxonomy-dev"))


# ============================================
# スコアリング重み
# ============================================
AXIS_WEIGHTS = {
    "technical":  0.30,  # 技術力
    "experience": 0.25,  # 経験値
    "management": 0.15,  # マネジメント
    "certification": 0.10,  # 資格
    "scarcity":   0.20,  # 希少性
}

# 経験年数 → 倍率（MarketRatesに個別設定がない場合のデフォルト）
DEFAULT_EXP_MULTIPLIER = {
    "0-1":  0.5,
    "1-3":  0.7,
    "3-5":  1.0,
    "5-10": 1.2,
    "10+":  1.4,
}

# 資格の基本加算値（万円/年）
CERT_BASE_VALUE = {
    "aws": 30,
    "azure": 25,
    "gcp": 25,
    "oracle": 15,
    "cisco": 20,
    "security": 30,
    "pm": 25,
    "japanese_national": 10,  # 基本情報など
    "other": 5,
}


def assess_market_value(parsed_profile: dict) -> dict:
    """
    解析済みプロファイルから市場価値を算出

    Args:
        parsed_profile: skill_parser で抽出した構造化データ

    Returns:
        dict: 算出結果
        {
            "scores": { "technical": 78, "experience": 65, ... },
            "total_score": 72,
            "estimated_annual": { "low": 550, "mid": 650, "high": 780 },
            "estimated_rate": { "low": 55, "mid": 65, "high": 78 },
            "confidence": 75,
            "breakdown": [...],
            "top_skills": [...],
            "recommendations": [...]
        }
    """
    # 市場レートデータ取得
    market_rates = _fetch_market_rates()

    # 各軸スコア算出
    technical_score, tech_breakdown = _calc_technical_score(parsed_profile, market_rates)
    experience_score, exp_breakdown = _calc_experience_score(parsed_profile)
    management_score, mgmt_breakdown = _calc_management_score(parsed_profile)
    cert_score, cert_breakdown = _calc_certification_score(parsed_profile)
    scarcity_score, scarcity_breakdown = _calc_scarcity_score(parsed_profile, market_rates)

    scores = {
        "technical": round(technical_score),
        "experience": round(experience_score),
        "management": round(management_score),
        "certification": round(cert_score),
        "scarcity": round(scarcity_score),
    }

    # 加重平均
    total_score = sum(scores[k] * AXIS_WEIGHTS[k] for k in AXIS_WEIGHTS)

    # 市場価値算出
    base_annual = _calc_base_annual(parsed_profile, market_rates)
    score_modifier = 0.6 + (total_score / 100) * 0.8  # 0.6〜1.4の範囲

    mid_annual = round(base_annual * score_modifier)
    low_annual = round(mid_annual * 0.85)
    high_annual = round(mid_annual * 1.2)

    # 単価（月額）= 年収 / 12 × 1.2（フリーランス係数）
    freelance_factor = 1.2
    mid_rate = round(mid_annual / 12 * freelance_factor)
    low_rate = round(low_annual / 12 * freelance_factor)
    high_rate = round(high_annual / 12 * freelance_factor)

    # 信頼度（情報の充実度で判定）
    confidence = _calc_confidence(parsed_profile)

    # トップスキル抽出
    top_skills = _extract_top_skills(parsed_profile, market_rates)

    # レコメンデーション
    recommendations = _generate_recommendations(parsed_profile, scores, market_rates)

    breakdown = tech_breakdown + exp_breakdown + mgmt_breakdown + cert_breakdown + scarcity_breakdown

    return {
        "scores": scores,
        "total_score": round(total_score),
        "estimated_annual": {"low": low_annual, "mid": mid_annual, "high": high_annual},
        "estimated_rate": {"low": low_rate, "mid": mid_rate, "high": high_rate},
        "confidence": confidence,
        "breakdown": breakdown,
        "top_skills": top_skills,
        "recommendations": recommendations,
    }


# ============================================
# 各軸スコア算出
# ============================================

def _calc_technical_score(profile: dict, market_rates: dict) -> tuple[float, list]:
    """技術力スコア (0-100)"""
    skills = profile.get("skills", [])
    if not skills:
        return 0, [{"axis": "technical", "detail": "スキル情報なし", "impact": 0}]

    breakdown = []
    weighted_sum = 0
    total_weight = 0

    for skill in skills:
        name = skill.get("name", "").lower()
        years = skill.get("years", 0) or 0
        level = skill.get("level", "intermediate")

        # 市場レートから需要度取得
        rate_info = market_rates.get(name, {})
        demand = rate_info.get("demand_level", 3)

        # レベル → 基本スコア
        level_score = {"beginner": 30, "intermediate": 55, "advanced": 75, "expert": 95}.get(level, 55)

        # 経験年数補正
        exp_mult = _get_exp_multiplier(years, rate_info)
        skill_score = min(100, level_score * exp_mult)

        weight = demand  # 需要度を重みにする
        weighted_sum += skill_score * weight
        total_weight += weight

        breakdown.append({
            "axis": "technical",
            "detail": f"{skill['name']}: Lv={level}, {years}年, 需要={demand}",
            "impact": round(skill_score * weight, 1),
        })

    score = weighted_sum / max(total_weight, 1)

    # スキル数ボーナス（幅広い技術力）
    skill_count_bonus = min(15, len(skills) * 1.5)
    score = min(100, score + skill_count_bonus)

    return score, breakdown


def _calc_experience_score(profile: dict) -> tuple[float, list]:
    """経験値スコア (0-100)"""
    years = profile.get("years_experience", 0) or 0
    projects = profile.get("projects", [])
    industries = profile.get("industries", [])

    breakdown = []

    # 経験年数スコア (max 40)
    year_score = min(40, years * 4)
    breakdown.append({"axis": "experience", "detail": f"経験年数: {years}年", "impact": year_score})

    # プロジェクト数スコア (max 30)
    proj_score = min(30, len(projects) * 3)
    breakdown.append({"axis": "experience", "detail": f"プロジェクト数: {len(projects)}件", "impact": proj_score})

    # 業界多様性スコア (max 30)
    industry_score = min(30, len(set(industries)) * 10)
    breakdown.append({"axis": "experience", "detail": f"業界数: {len(set(industries))}種", "impact": industry_score})

    score = min(100, year_score + proj_score + industry_score)
    return score, breakdown


def _calc_management_score(profile: dict) -> tuple[float, list]:
    """マネジメントスコア (0-100)"""
    mgmt = profile.get("management_experience", {})
    has_exp = mgmt.get("has_experience", False)
    max_team = mgmt.get("max_team_size", 0) or 0
    roles = mgmt.get("roles", [])

    breakdown = []

    if not has_exp:
        return 20, [{"axis": "management", "detail": "マネジメント経験なし（基礎点20）", "impact": 20}]

    # チーム規模スコア (max 40)
    team_score = min(40, max_team * 4)
    breakdown.append({"axis": "management", "detail": f"最大チーム規模: {max_team}人", "impact": team_score})

    # 役割スコア (max 40)
    role_values = {"PM": 20, "PL": 15, "テックリード": 15, "アーキテクト": 15, "CTO": 25}
    role_score = min(40, sum(role_values.get(r, 5) for r in roles))
    breakdown.append({"axis": "management", "detail": f"役割: {', '.join(roles)}", "impact": role_score})

    # 基礎点
    base = 20
    score = min(100, base + team_score + role_score)
    return score, breakdown


def _calc_certification_score(profile: dict) -> tuple[float, list]:
    """資格スコア (0-100)"""
    certs = profile.get("certifications", [])
    if not certs:
        return 10, [{"axis": "certification", "detail": "資格なし（基礎点10）", "impact": 10}]

    breakdown = []
    total = 10  # 基礎点

    for cert in certs:
        cat = cert.get("category", "other")
        value = CERT_BASE_VALUE.get(cat, 5)
        # 1資格あたり最大15ポイント
        points = min(15, value * 0.5)
        total += points
        breakdown.append({
            "axis": "certification",
            "detail": f"{cert['name']} ({cat})",
            "impact": round(points, 1),
        })

    return min(100, total), breakdown


def _calc_scarcity_score(profile: dict, market_rates: dict) -> tuple[float, list]:
    """希少性スコア (0-100): スキルの組み合わせの市場希少度"""
    skills = profile.get("skills", [])
    breakdown = []

    if not skills:
        return 30, [{"axis": "scarcity", "detail": "スキル情報不足", "impact": 30}]

    # カテゴリの多様性
    categories = set(s.get("category", "other") for s in skills)
    diversity_score = min(30, len(categories) * 8)
    breakdown.append({"axis": "scarcity", "detail": f"カテゴリ多様性: {len(categories)}種", "impact": diversity_score})

    # 高需要スキル保有率
    high_demand_count = 0
    for skill in skills:
        name = skill.get("name", "").lower()
        rate_info = market_rates.get(name, {})
        if rate_info.get("demand_level", 3) >= 4:
            high_demand_count += 1

    demand_score = min(35, high_demand_count * 7)
    breakdown.append({"axis": "scarcity", "detail": f"高需要スキル: {high_demand_count}個", "impact": demand_score})

    # フルスタック度（FE + BE + Infra の組み合わせ）
    has_fe = any(s.get("category") == "frontend" for s in skills)
    has_be = any(s.get("category") == "backend" for s in skills)
    has_infra = any(s.get("category") in ("infrastructure", "devops") for s in skills)
    fullstack_score = (has_fe + has_be + has_infra) * 12
    breakdown.append({"axis": "scarcity", "detail": f"フルスタック度: FE={has_fe}, BE={has_be}, Infra={has_infra}", "impact": fullstack_score})

    score = min(100, diversity_score + demand_score + fullstack_score)
    return score, breakdown


# ============================================
# ヘルパー関数
# ============================================

def _fetch_market_rates() -> dict:
    """DynamoDBから市場レートデータを取得してスキル名→レート情報のdictに変換"""
    try:
        response = rates_table.scan()
        items = response.get("Items", [])
        rates = {}
        for item in items:
            sk = item.get("SK", "")
            if sk.startswith("SKILL#"):
                skill_name = sk.replace("SKILL#", "").lower()
                rates[skill_name] = {
                    "demand_level": int(item.get("demand_level", 3)),
                    "base_rate_low": float(item.get("base_rate_low", 40)),
                    "base_rate_high": float(item.get("base_rate_high", 80)),
                    "annual_low": float(item.get("annual_low", 400)),
                    "annual_high": float(item.get("annual_high", 900)),
                    "experience_multiplier": item.get("experience_multiplier", {}),
                }
        return rates
    except Exception as e:
        print(f"市場レート取得エラー: {e}")
        return _get_default_rates()


def _get_default_rates() -> dict:
    """DynamoDBにデータがない場合のフォールバック"""
    return {
        "python":      {"demand_level": 5, "annual_low": 450, "annual_high": 1000},
        "java":        {"demand_level": 4, "annual_low": 400, "annual_high": 900},
        "javascript":  {"demand_level": 5, "annual_low": 400, "annual_high": 950},
        "typescript":  {"demand_level": 5, "annual_low": 450, "annual_high": 1000},
        "go":          {"demand_level": 5, "annual_low": 500, "annual_high": 1100},
        "rust":        {"demand_level": 4, "annual_low": 550, "annual_high": 1200},
        "ruby":        {"demand_level": 3, "annual_low": 400, "annual_high": 850},
        "php":         {"demand_level": 3, "annual_low": 350, "annual_high": 750},
        "c#":          {"demand_level": 4, "annual_low": 400, "annual_high": 900},
        "swift":       {"demand_level": 4, "annual_low": 450, "annual_high": 950},
        "kotlin":      {"demand_level": 4, "annual_low": 450, "annual_high": 950},
        "react":       {"demand_level": 5, "annual_low": 450, "annual_high": 1000},
        "vue":         {"demand_level": 4, "annual_low": 400, "annual_high": 900},
        "angular":     {"demand_level": 3, "annual_low": 400, "annual_high": 850},
        "next.js":     {"demand_level": 5, "annual_low": 500, "annual_high": 1050},
        "aws":         {"demand_level": 5, "annual_low": 500, "annual_high": 1100},
        "gcp":         {"demand_level": 4, "annual_low": 500, "annual_high": 1050},
        "azure":       {"demand_level": 4, "annual_low": 480, "annual_high": 1000},
        "docker":      {"demand_level": 5, "annual_low": 450, "annual_high": 950},
        "kubernetes":  {"demand_level": 5, "annual_low": 550, "annual_high": 1150},
        "terraform":   {"demand_level": 5, "annual_low": 550, "annual_high": 1100},
        "postgresql":  {"demand_level": 4, "annual_low": 400, "annual_high": 900},
        "mysql":       {"demand_level": 3, "annual_low": 380, "annual_high": 800},
        "mongodb":     {"demand_level": 3, "annual_low": 400, "annual_high": 850},
        "redis":       {"demand_level": 4, "annual_low": 420, "annual_high": 900},
        "rails":       {"demand_level": 3, "annual_low": 400, "annual_high": 850},
        "django":      {"demand_level": 4, "annual_low": 420, "annual_high": 900},
        "spring":      {"demand_level": 4, "annual_low": 420, "annual_high": 900},
        "machine learning": {"demand_level": 5, "annual_low": 600, "annual_high": 1300},
        "deep learning":    {"demand_level": 5, "annual_low": 650, "annual_high": 1400},
        "llm":              {"demand_level": 5, "annual_low": 700, "annual_high": 1500},
    }


def _get_exp_multiplier(years: float, rate_info: dict) -> float:
    """経験年数から倍率を取得"""
    custom = rate_info.get("experience_multiplier", {})
    if custom:
        for bracket, mult in custom.items():
            low, high = _parse_bracket(bracket)
            if low <= years < high:
                return float(mult)

    for bracket, mult in DEFAULT_EXP_MULTIPLIER.items():
        low, high = _parse_bracket(bracket)
        if low <= years < high:
            return mult

    return 1.4  # 10年超


def _parse_bracket(bracket: str) -> tuple[float, float]:
    """'3-5' → (3, 5), '10+' → (10, 999)"""
    if "+" in bracket:
        return float(bracket.replace("+", "")), 999
    parts = bracket.split("-")
    return float(parts[0]), float(parts[1])


def _calc_base_annual(profile: dict, market_rates: dict) -> float:
    """スキルと市場レートからベース年収を算出（万円）"""
    skills = profile.get("skills", [])
    if not skills:
        return 400  # デフォルト

    # 上位5スキルの市場レート中央値をベースにする
    skill_values = []
    for skill in skills:
        name = skill.get("name", "").lower()
        years = skill.get("years", 0) or 0
        rate_info = market_rates.get(name, {"annual_low": 400, "annual_high": 800})
        low = rate_info.get("annual_low", 400)
        high = rate_info.get("annual_high", 800)
        mid = (low + high) / 2
        exp_mult = _get_exp_multiplier(years, rate_info)
        skill_values.append(mid * exp_mult)

    # 上位5つの加重平均（メインスキルほど影響大）
    skill_values.sort(reverse=True)
    top = skill_values[:5]
    weights = [1.0, 0.7, 0.5, 0.3, 0.2]
    weighted = sum(v * w for v, w in zip(top, weights))
    total_w = sum(weights[:len(top)])

    return weighted / total_w


def _calc_confidence(profile: dict) -> int:
    """データ充実度から算出信頼度を計算 (0-100)"""
    score = 0
    if profile.get("years_experience"):
        score += 15
    if len(profile.get("skills", [])) >= 3:
        score += 20
    if len(profile.get("skills", [])) >= 6:
        score += 10
    if profile.get("projects"):
        score += 20
    if len(profile.get("projects", [])) >= 3:
        score += 10
    if profile.get("certifications"):
        score += 10
    if profile.get("management_experience", {}).get("has_experience"):
        score += 5
    if profile.get("industries"):
        score += 5
    if profile.get("name"):
        score += 5
    return min(100, score)


def _extract_top_skills(profile: dict, market_rates: dict) -> list:
    """市場価値への貢献度が高い上位スキルを抽出"""
    skills = profile.get("skills", [])
    scored = []
    for skill in skills:
        name = skill.get("name", "")
        rate_info = market_rates.get(name.lower(), {})
        demand = rate_info.get("demand_level", 3)
        years = skill.get("years", 0) or 0
        impact = demand * _get_exp_multiplier(years, rate_info)
        scored.append({"name": name, "impact": round(impact, 2), "demand": demand, "years": years})

    scored.sort(key=lambda x: x["impact"], reverse=True)
    return scored[:5]


def _generate_recommendations(profile: dict, scores: dict, market_rates: dict) -> list:
    """市場価値向上のためのレコメンデーション"""
    recs = []

    # 技術力が低い場合
    if scores.get("technical", 0) < 50:
        high_demand = [k for k, v in market_rates.items() if v.get("demand_level", 0) >= 5][:3]
        if high_demand:
            recs.append(f"高需要スキル（{', '.join(high_demand)}）の習得で市場価値UP")

    # マネジメント経験がない場合
    if scores.get("management", 0) < 30:
        recs.append("PL/PMロールの経験を積むことで年収レンジが大幅に上昇")

    # 資格が少ない場合
    if scores.get("certification", 0) < 30:
        recs.append("AWS SAA/SAP等のクラウド資格取得で客観的な技術証明が可能")

    # フルスタック度が低い
    skills = profile.get("skills", [])
    categories = set(s.get("category") for s in skills)
    if "infrastructure" not in categories and "devops" not in categories:
        recs.append("インフラ/DevOpsスキルの追加でフルスタック人材として希少性UP")

    if not recs:
        recs.append("現在のスキルセットは市場での競争力が高い水準です")

    return recs
