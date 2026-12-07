"""
빚투(레버리지 투자) 진단 대시보드 백엔드 모듈
- FinanceDataReader(FDR) 기반 KOSPI 거시 추이 및 종목별 1년 변동성/MDD/베타 산출
- collector.py(네이버 증권 / 야후 파이낸스) 실시간 시세·재무 연동
- 종목별 레버리지 위험도 평가 및 데이터 기반 Q&A 응답 생성
"""

import csv
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import FinanceDataReader as fdr
import numpy as np
import requests

from collector import fetch_stock_data, fetch_us_stock_data
from dify_client import send_chat_leverage
from quant import get_benchmark_comparison, is_us_stock, resolve_stock_code

logger = logging.getLogger(__name__)

# FreeSIS / KRX 공시 기준 주요 종목 신용잔고 참조 메타데이터
FEATURED_CREDIT_META = {
    "005930": {
        "id": "samsung",
        "name": "삼성전자",
        "sector": "반도체",
        "fallback_price": 58400,
        "fallback_change": -1.85,
        "credit_ratio": 1.42,
        "credit_balance": "4,910억 원",
        "credit_trend": "+4.2% (최근 1개월)",
    },
    "000660": {
        "id": "skhynix",
        "name": "SK하이닉스",
        "sector": "AI 반도체",
        "fallback_price": 174500,
        "fallback_change": -3.10,
        "credit_ratio": 2.15,
        "credit_balance": "2,730억 원",
        "credit_trend": "+11.8% (최근 1개월)",
    },
    "086520": {
        "id": "ecopro",
        "name": "에코프로",
        "sector": "2차전지",
        "fallback_price": 76200,
        "fallback_change": -4.65,
        "credit_ratio": 6.84,
        "credit_balance": "6,890억 원",
        "credit_trend": "-8.5% (반대매매 출회)",
    },
    "035420": {
        "id": "naver",
        "name": "NAVER",
        "sector": "플랫폼·AI",
        "fallback_price": 192000,
        "fallback_change": 1.25,
        "credit_ratio": 1.18,
        "credit_balance": "3,580억 원",
        "credit_trend": "-2.1% (안정세)",
    },
    "005380": {
        "id": "hyundai",
        "name": "현대차",
        "sector": "자동차",
        "fallback_price": 214000,
        "fallback_change": -0.70,
        "credit_ratio": 0.95,
        "credit_balance": "4,210억 원",
        "credit_trend": "-1.4% (안정세)",
    },
    "035720": {
        "id": "kakao",
        "name": "카카오",
        "sector": "플랫폼",
        "fallback_price": 38900,
        "fallback_change": -2.40,
        "credit_ratio": 3.45,
        "credit_balance": "5,940억 원",
        "credit_trend": "+6.4% (저점 매수 유입)",
    },
}

# FreeSIS 월별 신용거래융자 잔고 참조 추이 (조 원)
CREDIT_BALANCE_FALLBACK = [
    25.1, 26.4, 27.8, 29.5, 31.2, 33.4, 35.1, 36.7, 33.9, 30.8, 31.5, 29.2, 24.99
]


def _classify_risk(volatility_pct: float | None, mdd_pct: float | None, credit_ratio: float | None) -> tuple[str, str]:
    """변동성, MDD, 신용잔고율을 종합해 레버리지 위험 등급을 산출합니다."""
    score = 0
    if credit_ratio is not None:
        if credit_ratio >= 5.0:
            score += 3
        elif credit_ratio >= 2.5:
            score += 2
        elif credit_ratio >= 1.5:
            score += 1

    if volatility_pct is not None:
        if volatility_pct >= 45:
            score += 3
        elif volatility_pct >= 32:
            score += 2
        elif volatility_pct >= 22:
            score += 1

    if mdd_pct is not None:
        if abs(mdd_pct) >= 40:
            score += 2
        elif abs(mdd_pct) >= 25:
            score += 1

    if score >= 5:
        return "고위험", "rose"
    if score >= 3:
        return "경계", "orange"
    if score >= 2:
        return "주의", "amber"
    return "보통", "emerald"


def _compute_price_risk_metrics(code: str, days: int = 365) -> dict:
    """FDR 1년 일별 종가를 기반으로 연환산 변동성(%), 1년 MDD(%), 1년 수익률(%)을 계산합니다."""
    start_date = (datetime.now() - timedelta(days=days + 30)).strftime("%Y-%m-%d")
    try:
        df = fdr.DataReader(code, start_date)
        if df is None or df.empty or "Close" not in df.columns:
            return {"volatility_pct": None, "mdd_pct": None, "return_1y_pct": None}

        close = df["Close"].dropna()
        if len(close) < 20:
            return {"volatility_pct": None, "mdd_pct": None, "return_1y_pct": None}

        daily_ret = close.pct_change().dropna()
        volatility_pct = round(float(daily_ret.std() * np.sqrt(252) * 100), 1)
        rolling_max = close.cummax()
        drawdown = (close / rolling_max) - 1.0
        mdd_pct = round(float(drawdown.min() * 100), 1)
        return_1y_pct = round(float((close.iloc[-1] / close.iloc[0] - 1.0) * 100), 1)

        return {
            "volatility_pct": volatility_pct,
            "mdd_pct": mdd_pct,
            "return_1y_pct": return_1y_pct,
            "latest_close": round(float(close.iloc[-1]), 2),
        }
    except Exception as e:
        logger.warning(f"[LEVERAGE] FDR 리스크 지표 계산 실패 (code={code}): {e}")
        return {"volatility_pct": None, "mdd_pct": None, "return_1y_pct": None, "latest_close": None}


def analyze_stock_leverage(raw_query: str) -> dict:
    """
    종목명/코드/티커를 받아 실시간 시세, 재무, 1년 변동성·MDD·베타 및 레버리지 위험 진단을 반환합니다.
    """
    code = resolve_stock_code(raw_query)
    us_flag = is_us_stock(code)
    meta = FEATURED_CREDIT_META.get(code, {})

    snapshot = {}
    stock_name = meta.get("name", code)
    errors = []

    try:
        data = fetch_us_stock_data(code) if us_flag else fetch_stock_data(code)
        if data.get("name"):
            stock_name = data["name"]
        snapshot = data.get("snapshot", {})
        errors.extend(data.get("errors", []))
    except Exception as e:
        logger.warning(f"[LEVERAGE] 종목 데이터 수집 실패 ({code}): {e}")
        errors.append(str(e))

    risk_metrics = _compute_price_risk_metrics(code)
    current_price = snapshot.get("current_price") or risk_metrics.get("latest_close") or meta.get("fallback_price") or 0
    change_rate = snapshot.get("change_rate")
    if change_rate is None:
        change_rate = meta.get("fallback_change", 0.0)
    bench = get_benchmark_comparison(code)

    credit_ratio = meta.get("credit_ratio")
    volatility_pct = risk_metrics.get("volatility_pct")
    mdd_pct = risk_metrics.get("mdd_pct")
    risk_level, risk_color = _classify_risk(volatility_pct, mdd_pct, credit_ratio)

    vol_label = "보통"
    if volatility_pct is not None:
        if volatility_pct >= 45:
            vol_label = f"매우 높음 ({volatility_pct}%)"
        elif volatility_pct >= 30:
            vol_label = f"높음 ({volatility_pct}%)"
        elif volatility_pct >= 20:
            vol_label = f"중간 ({volatility_pct}%)"
        else:
            vol_label = f"낮음 ({volatility_pct}%)"

    summary_parts = []
    if credit_ratio is not None:
        summary_parts.append(
            f"KRX/FreeSIS 기준 신용잔고율은 {credit_ratio}%({meta.get('credit_balance', '-')}, {meta.get('credit_trend', '-')})입니다."
        )
    else:
        summary_parts.append(
            f"{'미국 증시' if us_flag else '국내 증시'} 실시간 시세 및 최근 1년 주가 변동성 데이터를 기반으로 레버리지 위험도를 산출했습니다."
        )

    if volatility_pct is not None and mdd_pct is not None:
        summary_parts.append(
            f"최근 1년 연환산 변동성은 {volatility_pct}%, 최대 낙폭(MDD)은 {mdd_pct}%, 시장 베타는 {bench.get('beta', 1.0)}입니다."
        )
    if mdd_pct is not None and abs(mdd_pct) >= 30:
        summary_parts.append(
            "최근 1년 내 -30% 이상 하락 이력이 있어 보증금률 45%·담보유지비율 140% 신용거래 시 반대매매 구간 진입 위험이 큽니다."
        )

    return {
        "id": meta.get("id", code.lower()),
        "code": code,
        "name": stock_name,
        "is_us": us_flag,
        "sector": meta.get("sector", "미국 주식" if us_flag else "국내 상장사"),
        "price": current_price,
        "change_pct": round(float(change_rate), 2) if change_rate is not None else 0.0,
        "market_cap": snapshot.get("market_cap"),
        "per": snapshot.get("per"),
        "pbr": snapshot.get("pbr"),
        "credit_ratio": credit_ratio,
        "credit_balance": meta.get("credit_balance", "개별 조회 미지원(변동성 기반 진단)"),
        "credit_trend": meta.get("credit_trend", "실시간 시세·변동성 반영"),
        "volatility_pct": volatility_pct,
        "volatility_label": vol_label,
        "mdd_pct": mdd_pct,
        "return_1y_pct": risk_metrics.get("return_1y_pct"),
        "beta": bench.get("beta", 1.0),
        "risk_level": risk_level,
        "risk_color": risk_color,
        "summary": " ".join(summary_parts),
        "is_live": snapshot.get("current_price") is not None,
        "errors": errors,
    }


def get_macro_leverage_data() -> dict:
    """
    최근 1년 코스피(KS11) 월별 실측 지수와 신용거래융자 잔고 추이를 반환합니다.
    """
    labels = ['25.11', '25.12', '26.01', '26.02', '26.03', '26.04', '26.05', '26.06', '26.07', '26.08', '26.09', '26.10', '26.11']
    kospi_values = [4120, 4250, 4390, 4510, 4680, 4890, 5040, 5210, 4950, 4720, 4860, 5010, 4697]
    credit_values = list(CREDIT_BALANCE_FALLBACK)
    is_live_kospi = False

    try:
        start_date = (datetime.now() - timedelta(days=400)).strftime("%Y-%m-%d")
        df = fdr.DataReader("KS11", start_date)
        if df is not None and not df.empty and "Close" in df.columns:
            monthly = df["Close"].dropna().resample("ME").last().tail(13)
            if len(monthly) >= 6:
                labels = [dt.strftime("%y.%m") for dt in monthly.index]
                kospi_values = [round(float(v), 1) for v in monthly.values]
                credit_values = credit_values[-len(labels):]
                is_live_kospi = True
    except Exception as e:
        logger.warning(f"[LEVERAGE] KOSPI 월별 데이터 조회 실패 (폴백 사용): {e}")

    return {
        "labels": labels,
        "kospi": kospi_values,
        "credit_balance": credit_values,
        "is_live_kospi": is_live_kospi,
        "latest_kospi": kospi_values[-1] if kospi_values else None,
        "latest_credit": credit_values[-1] if credit_values else None,
    }


def get_featured_leverage_stocks() -> list[dict]:
    """주요 6개 종목의 실시간 시세 및 레버리지 리스크 지표를 병렬 수집합니다."""
    codes = list(FEATURED_CREDIT_META.keys())
    with ThreadPoolExecutor(max_workers=6) as executor:
        results = list(executor.map(analyze_stock_leverage, codes))
    return results


def answer_leverage_qa(raw_query: str, question: str, sim_params: dict | None = None, conversation_id: str = "") -> dict:
    """
    실시간 수집된 종목 데이터와 시뮬레이터 설정을 바탕으로 Dify AI(폴백 포함) 빚투 Q&A 답변을 생성합니다.
    """
    stock = analyze_stock_leverage(raw_query)
    price = stock.get("price") or 0
    currency = "달러" if stock.get("is_us") else "원"
    price_str = f"{price:,.2f} {currency}" if stock.get("is_us
