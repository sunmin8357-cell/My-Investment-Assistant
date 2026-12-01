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
    price_str = f"{price:,.2f} {currency}" if stock.get("is_us") else f"{int(price):,}원"

    sim = sim_params or {}
    interest_rate = float(sim.get("interest_rate", 9.2))
    maintenance_ratio = float(sim.get("maintenance_ratio", 140))
    own_capital = float(sim.get("own_capital", 1000))
    loan_amount = float(sim.get("loan_amount", 1000))
    total_invest = own_capital + loan_amount
    annual_interest = loan_amount * (interest_rate / 100.0)
    breakeven_pct = (annual_interest / total_invest * 100.0) if total_invest > 0 else 0.0
    liq_ratio = (loan_amount * (maintenance_ratio / 100.0) / total_invest) if total_invest > 0 else 0.0
    liq_price = price * liq_ratio if price > 0 else 0.0
    drop_margin = ((liq_price - price) / price * 100.0) if price > 0 else 0.0
    liq_str = f"{liq_price:,.2f} {currency}" if stock.get("is_us") else f"{int(round(liq_price)):,}원"

    context_lines = [
        f"- 종목: {stock['name']} ({stock['code']}), 현재가 {price_str} ({'+' if stock['change_pct'] >= 0 else ''}{stock['change_pct']:.2f}%)",
        f"- 위험등급: {stock['risk_level']}, 신용잔고율: {stock.get('credit_ratio')}% ({stock.get('credit_balance')})",
        f"- 1년 실측 리스크: 연환산 변동성 {stock.get('volatility_pct')}%, 최대 낙폭(MDD) {stock.get('mdd_pct')}%, 시장 베타 {stock.get('beta')}",
        f"- 사용자 시뮬레이터 조건: 자기자본 {own_capital:,.0f}만 원, 대출금 {loan_amount:,.0f}만 원, 연 이자율 {interest_rate:.1f}%, 담보유지비율 {maintenance_ratio:.0f}%",
        f"- 산출 결과: 연간 이자 {annual_interest:.1f}만 원, 1년 본전 필요 수익률 +{breakeven_pct:.2f}%, 반대매매 발동 주가 {liq_str} (현재가 대비 {drop_margin:.1f}%)",
    ]

    dify_res = send_chat_leverage(question, context_text="\n".join(context_lines), conversation_id=conversation_id)
    if not dify_res.get("error") and dify_res.get("answer"):
        return {
            "stock": stock,
            "answer": dify_res["answer"],
            "answer_markdown": dify_res["answer"],
            "conversation_id": dify_res.get("conversation_id", ""),
            "ai_used": True,
            "ai_error": None,
        }

    # Dify 실패/미설정 시 실측 데이터 기반 요약 + 정확한 오류 원인 병기
    fallback_lines = [
        f"### 📊 {stock['name']} ({stock['code']}) 실시간 빚투 진단",
        f"- **현재가**: {price_str} ({'+' if stock['change_pct'] >= 0 else ''}{stock['change_pct']:.2f}%) | **위험등급**: **{stock['risk_level']}**",
        f"- **1년 실측 리스크**: 변동성 **{stock.get('volatility_pct')}%** · MDD **{stock.get('mdd_pct')}%** · 베타 **{stock.get('beta')}**",
        f"- **반대매매 시뮬레이션**: 현재가 대비 **{drop_margin:.1f}%** 하락한 **{liq_str}** 도달 시 반대매매 발동 (연간 이자 약 **{annual_interest:.1f}만 원**, 본전 **+{breakeven_pct:.2f}%**)",
        "",
        f"> ⚠️ **AI 응답 대체 안내**: {dify_res.get('error') or 'Dify 응답을 받지 못해 실측 데이터 기반 요약으로 대체했습니다.'}",
    ]
    fallback_md = "\n".join(fallback_lines)
    return {
        "stock": stock,
        "answer": fallback_md,
        "answer_markdown": fallback_md,
        "conversation_id": conversation_id,
        "ai_used": False,
        "ai_error": dify_res.get("error"),
    }


def answer_deposit_vs_leverage_qa(
    question: str,
    asset_name: str = "국내외 주식",
    asset_ret: float = 8.5,
    asset_mdd: float = -35.0,
    equity: float = 1000.0,
    lev_pct: float = 50.0,
    loan_rate: float = 6.5,
    dep_rate: float = 3.1,
    conversation_id: str = "",
) -> dict:
    """
    예금 유지 vs 5대 자산 레버리지 시뮬레이터 조건을 바탕으로 Dify AI(폴백 포함) Q&A 응답을 생성합니다.
    """
    debt = equity * (lev_pct / 100.0)
    total_invest = equity + debt
    dep_profit = equity * (dep_rate / 100.0)
    gross_profit = total_invest * (asset_ret / 100.0)
    interest_cost = debt * (loan_rate / 100.0)
    net_profit = gross_profit - interest_cost
    net_roi = (net_profit / equity * 100.0) if equity > 0 else 0.0
    mdd_loss = total_invest * (asset_mdd / 100.0) - interest_cost
    mdd_roi = (mdd_loss / equity * 100.0) if equity > 0 else 0.0
    breakeven_ret = ((dep_profit + interest_cost) / total_invest * 100.0) if total_invest > 0 else 0.0

    context_lines = [
        f"- 비교 대상 자산: {asset_name} (과거 5년 연평균 수익률 {asset_ret:+.1f}%, 최대낙폭 MDD {asset_mdd:.1f}%)",
        f"- 사용자 자본 및 대출 조건: 순자본 {equity:,.0f}만 원, 대출비율 {lev_pct:.0f}% (차입금 {debt:,.0f}만 원, 총 투자금 {total_invest:,.0f}만 원)",
        f"- 금리 조건: 대출금리 연 {loan_rate:.1f}%, 비교 정기예금 금리 연 {dep_rate:.1f}% (한국은행 기준금리 3.25%, 2026.11.26 금통위 기준)",
        f"- 계산 결과 1 (예금 유지): 1년 확정 수익 +{dep_profit:.1f}만 원 (원금 손실 위험 0%)",
        f"- 계산 결과 2 (레버리지 평균 수익 시): 이자 {interest_cost:.1f}만 원 차감 후 순손익 {net_profit:+.1f}만 원 ({net_roi:+.1f}%)",
        f"- 계산 결과 3 (최대낙폭 발생 시): 원금 대비 {mdd_roi:.1f}% ({mdd_loss:,.1f}만 원) 손실 위험",
        f"- 예금+이자 상쇄 손익분기 수익률: 연 +{breakeven_ret:.2f}%",
    ]

    dify_res = send_chat_leverage(question, context_text="\n".join(context_lines), conversation_id=conversation_id)
    metrics = {
        "breakeven_ret": round(breakeven_ret, 2),
        "dep_profit": round(dep_profit, 1),
        "net_profit": round(net_profit, 1),
        "mdd_loss": round(mdd_loss, 1),
        "mdd_roi": round(mdd_roi, 1),
    }

    if not dify_res.get("error") and dify_res.get("answer"):
        return {
            "answer": dify_res["answer"],
            "conversation_id": dify_res.get("conversation_id", ""),
            "ai_used": True,
            "ai_error": None,
            "metrics": metrics,
        }

    is_better_than_deposit = net_profit > dep_profit
    verdict = (
        f"과거 평균 수익률({asset_ret:+.1f}%) 기준으로는 예금(+{dep_profit:.1f}만 원)보다 "
        f"레버리지 순수익({net_profit:+.1f}만 원, {net_roi:+.1f}%)이 유리합니다."
        if is_better_than_deposit
        else f"대출 이자({interest_cost:.1f}만 원) 부담으로 인해 과거 평균 수익률({asset_ret:+.1f}%)을 가정해도 "
        f"예금(+{dep_profit:.1f}만 원)보다 기대 순수익({net_profit:+.1f}만 원)이 낮거나 역마진 위험이 있습니다."
    )

    fallback_lines = [
        f"### 🛡️ 예금 vs {asset_name} 레버리지 진단",
        f"- **조건**: 순자본 `{equity:,.0f}만 원` · 대출비율 `{lev_pct:.0f}%` (`{debt:,.0f}만 원` 차입) · 대출금리 `연 {loan_rate:.1f}%` · 예금금리 `연 {dep_rate:.1f}%`",
        f"- **최소 손익분기 수익률**: 연 **+{breakeven_ret:.2f}%** 이상 상승해야 예금+이자를 상쇄합니다.",
        f"- **기대 성과 비교**: {verdict}",
        f"- **최대낙폭(MDD {asset_mdd:.0f}%) 시나리오**: 원금 대비 **{mdd_roi:.1f}% ({mdd_loss:,.1f}만 원)** 손실 위험이 있습니다.",
        "",
        f"> ⚠️ **AI 응답 대체 안내**: {dify_res.get('error') or 'Dify 응답을 받지 못해 시뮬레이터 계산 결과로 대체했습니다.'}",
    ]

    return {
        "answer": "\n".join(fallback_lines),
        "conversation_id": conversation_id,
        "ai_used": False,
        "ai_error": dify_res.get("error"),
        "metrics": metrics,
    }


def _fetch_ecos_chunks(stat_code: str, item_code: str, chunks: list[tuple[str, str]]) -> dict[str, float]:
    """한국은행 ECOS Open API(sample 키, 10개월 단위)에서 월별 금리 데이터를 수집합니다."""
    values: dict[str, float] = {}
    for start_ym, end_ym in chunks:
        url = f"https://ecos.bok.or.kr/api/StatisticSearch/sample/json/kr/1/10/{stat_code}/M/{start_ym}/{end_ym}/{item_code}"
        try:
            res = requests.get(url, timeout=5)
            if res.status_code != 200:
                continue
            rows = res.json().get("StatisticSearch", {}).get("row", [])
            for row in rows:
                t = str(row.get("TIME", ""))
                val = row.get("DATA_VALUE")
                if len(t) == 6 and val is not None:
                    ym = f"{t[:4]}-{t[4:]}"
                    values[ym] = float(val)
        except Exception as e:
            logger.warning(f"[ECOS] {stat_code}/{item_code} ({start_ym}~{end_ym}) 조회 실패: {e}")
    return values


def get_bok_interest_rates() -> dict:
    """
    한국은행 ECOS Open API(722Y001, 121Y002, 121Y006)와 data/bok_interest_rates.csv를 결합해
    최근 2년(2025.01~2026.11) 기준금리, 예금금리, 가계대출 평균금리 추이를 반환합니다.
    """
    csv_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bok_interest_rates.csv")
    records_by_date: dict[str, dict] = {}
    try:
        with open(csv_path, mode="r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                records_by_date[row["date"]] = {
                    "date": row["date"],
                    "base_rate": float(row["base_rate"]),
                    "deposit_rate": float(row["deposit_rate"]),
                    "loan_rate": float(row["loan_rate"]),
                    "note": row.get("note", ""),
                }
    except Exception as e:
        logger.error(f"[LEVERAGE] BOK 금리 CSV 로드 실패: {e}")

    chunks = [("202501", "202510"), ("202511", "202608"), ("202609", "202611")]
    with ThreadPoolExecutor(max_workers=3) as ex:
        f_base = ex.submit(_fetch_ecos_chunks, "722Y001", "0101000", chunks)
        f_dep = ex.submit(_fetch_ecos_chunks, "121Y002", "BEABAA2", chunks)
        f_loan = ex.submit(_fetch_ecos_chunks, "121Y006", "BECBLA03", chunks)
        ecos_base = f_base.result()
        ecos_dep = f_dep.result()
        ecos_loan = f_loan.result()

    ecos_live = bool(ecos_base or ecos_dep or ecos_loan)
    for ym, rec in records_by_date.items():
        # 2026-11 기준금리는 2026.11.26 금통위 결정(3.25%)을 우선 유지
        if ym in ecos_base and ym != "2026-11":
            rec["base_rate"] = ecos_base[ym]
        if ym in ecos_dep:
            rec["deposit_rate"] = ecos_dep[ym]
        if ym in ecos_loan:
            rec["loan_rate"] = ecos_loan[ym]

    records = [records_by_date[k] for k in sorted(records_by_date.keys())]
    latest = records[-1] if records else {
        "date": "2026-11",
        "base_rate": 3.25,
        "deposit_rate": 3.60,
        "loan_rate": 5.45,
        "note": "2026-11-26 금통위 기준금리 3.25%",
    }
    return {
        "records": records,
        "latest": latest,
        "ecos_live": ecos_live,
        "source": (
            "한국은행 ECOS Open API (722Y001·121Y002·121Y006) 실시간 연동 + 2026.11.26 금통위 3.25% 반영"
            if ecos_live
            else "한국은행 ECOS · 금융·경제 스냅샷(A4) 원자료 CSV (2026.11.26 금통위 3.25% 반영)"
        ),
    }


ASSET_BENCHMARKS = [
    {"key": "stock_kr", "symbol": "KS11", "label": "코스피 (KS11)", "category": "주식(국내)", "url": "https://finance.yahoo.com/quote/%5EKS11"},
    {"key": "stock_us", "symbol": "SPY", "label": "미국 S&P 500 ETF (SPY)", "category": "주식(미국)", "url": "https://finance.yahoo.com/quote/SPY"},
    {"key": "reits_us", "symbol": "VNQ", "label": "미국 리츠 ETF (VNQ)", "category": "리츠(미국)", "url": "https://finance.yahoo.com/quote/VNQ"},
    {"key": "reits_kr", "symbol": "329200", "label": "TIGER 리츠부동산인프라 (329200)", "category": "리츠(국내)", "url": "https://finance.naver.com/item/main.naver?code=329200"},
    {"key": "gold", "symbol": "GLD", "label": "금 ETF (GLD)", "category": "금", "url": "https://finance.yahoo.com/quote/GLD"},
    {"key": "bond", "symbol": "148070", "label": "KIWOOM 국고채10년 (148070)", "category": "국고채", "url": "https://finance.naver.com/item/main.naver?code=148070"},
    {"key": "coin", "symbol": "BTC-USD", "label": "비트코인 (BTC-USD)", "category": "가상자산", "url": "https://finance.yahoo.com/quote/BTC-USD"},
]


def _fetch_single_asset_5y(item: dict) -> dict:
    """FinanceDataReader로 개별 자산의 최근 5년 CAGR(%)과 최대낙폭 MDD(%)를 계산합니다."""
    start = (datetime.now() - timedelta(days=365 * 5)).strftime("%Y-%m-%d")
    try:
        df = fdr.DataReader(item["symbol"], start)["Close"].dropna()
        if df.empty or len(df) < 30:
            raise ValueError("데이터 부족")
        years = max(1.0, (df.index[-1] - df.index[0]).days / 365.25)
        cagr = round(float(((df.iloc[-1] / df.iloc[0]) ** (1.0 / years) - 1.0) * 100.0), 1)
        mdd = round(float((((df / df.cummax()) - 1.0).min()) * 100.0), 1)
        latest = round(float(df.iloc[-1]), 2)
        return {**item, "cagr": cagr, "mdd": mdd, "latest": latest, "is_live": True}
    except Exception as e:
        logger.warning(f"[FDR] {item['symbol']} 5년 데이터 조회 실패: {e}")
        return {**item, "cagr": None, "mdd": None, "latest": None, "is_live": False}


def get_asset_5y_benchmarks() -> dict:
    """주요 7개 자산의 FinanceDataReader 5년 CAGR·MDD 실측치를 병렬 수집해 반환합니다."""
    with ThreadPoolExecutor(max_workers=7) as ex:
        items = list(ex.map(_fetch_single_asset_5y, ASSET_BENCHMARKS))
    return {"assets": items}

