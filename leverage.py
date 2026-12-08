"""
빚투(레버리지 투자) 진단 대시보드 백엔드 모듈
- FinanceDataReader(FDR) 기반 KOSPI 거시 추이 및 종목별 1년 변동성/MDD/베타 산출
- collector.py(네이버 증권 / 야후 파이낸스) 실시간 시세·재무 연동
- Gemini API 기반 자유 질문 Q&A + 규칙 기반 폴백 및 레버리지 위험도 진단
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


def _get_gemini_api_key() -> str:
    key = (os.environ.get("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY") or "").strip().strip('"').strip("'")
    if not key or key == "your_gemini_api_key_here":
        return ""
    return key


def _ask_gemini_qa(question: str, context_text: str) -> tuple[str | None, str | None]:
    """Vercel 환경변수 GEMINI_API_KEY로 답변을 생성하고, 실패 시 (None, 오류사유)를 반환합니다."""
    api_key = _get_gemini_api_key()
    if not api_key:
        return None, "GEMINI_API_KEY가 서버 환경 변수에 없습니다."

    prompt = (
        "너는 초보 개인투자자를 돕는 친절하고 명확한 금융·레버리지 투자 Q&A 도우미야.\n"
        "아래 [현재 참고 데이터]를 바탕으로 사용자의 질문에 핵심 결론부터 한 줄로 먼저 답하고, "
        "이유와 주의점을 알기 쉽게 불릿 포인트로 설명해 줘. 질문과 무관한 딴소리는 하지 마.\n\n"
        f"[현재 참고 데이터]\n{context_text}\n\n"
        f"[사용자 질문]\n{question}"
    )

    last_error = "알 수 없는 Gemini API 오류"
    for model_name in ("gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash-lite"):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
        try:
            res = requests.post(
                url,
                json={"contents": [{"parts": [{"text": prompt}]}]},
                timeout=12,
            )
            if res.status_code == 200:
                data = res.json()
                candidates = data.get("candidates") or []
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts") or []
                    text = "".join(p.get("text", "") for p in parts).strip()
                    if text:
                        return text, None
                last_error = f"{model_name}: 빈 응답 반환"
            else:
                err_msg = ""
                try:
                    err_msg = res.json().get("error", {}).get("message", "")
                except Exception:
                    err_msg = res.text[:150]
                last_error = f"{model_name} HTTP {res.status_code}: {err_msg}"
        except Exception as e:
            last_error = f"{model_name} 연결 오류: {str(e)}"
            logger.warning(f"[GEMINI_QA] {last_error}")
    return None, last_error


def _build_rule_based_qa(question: str, category: str, subtype: str, guide: dict, latest: dict, sim_summary: str) -> str:
    """Gemini 호출이 제한/실패했을 때 질문 의도에 맞춰 바로 답하는 기본 응답을 생성합니다."""
    q_lower = question.replace(" ", "").lower()
    is_rate_stock_vs_bond = ("금리" in q_lower) and ("주식" in q_lower) and ("채권" in q_lower)
    base_r = latest.get("base_rate", 3.25)
    dep_r = latest.get("deposit_rate", 3.60)
    loan_r = latest.get("loan_rate", 5.45)
    sim_line = f"- **내 시뮬레이션 기준**: {sim_summary}" if sim_summary else ""

    if any(k in q_lower for k in ["내상황", "추천", "어떻게할까", "맞는투자", "직장인", "학생", "월급", "원금잃기싫", "모아둔", "시드"]):
        is_safe_pref = any(k in q_lower for k in ["잃기싫", "안잃", "안전", "초보", "원금보존", "무서", "부담"])
        is_aggressive = any(k in q_lower for k in ["고수익", "단기", "대박", "빠르게", "공격"])
        is_house = any(k in q_lower for k in ["집", "아파트", "주담대", "전세", "내집"])

        if is_house:
            rec = f"실거주 목적이라면 **주담대**를 활용하되, 월 원리금이 **월 소득의 30%를 넘지 않는 선**에서만 빌리는 것이 안전합니다. (단, 금리 연 {loan_r}% 수준 대비 여윳돈이 없으면 갭투자는 피하세요.)"
        elif is_safe_pref:
            rec = f"원금 손실이 부담되신다면 **빚을 내는 투자는 비추천**합니다. 현재 **정기예금(연 {dep_r}%)**이나 대출 없는 **소액 적립식 현물(미국 S&P500·금 등)**부터 시작하시는 게 가장 잘 맞습니다."
        elif is_aggressive:
            rec = "단기 고수익을 원하시더라도 **코인 선물(5배 이상)이나 고배율 신용융자는 강제 청산 위험**이 큽니다. 꼭 레버리지를 쓴다면 **반대매매 없는 소액 범위**에서 손절 기준을 먼저 정하고 접근하세요."
        else:
            rec = f"현재 가계대출 평균 금리가 **연 {loan_r}%**, 정기예금이 **연 {dep_r}%**이므로, 대출 이자 이상의 수익을 확신할 수 없다면 **내 돈(현물) 100% 투자 + 비상금 예치** 조합이 가장 무난합니다."

        lines = [
            "### 🧭 내 상황에 맞는 투자 방식 추천",
            rec,
            "",
            "- **다음으로 알려주시면 더 정확해져요**: ① 투자 가능한 내 돈(원금), ② 매달 감당할 수 있는 이자, ③ 버틸 수 있는 최대 하락폭(-10% / -20% 등)을 말씀해 주시면 딱 맞춰 다시 계산해 드릴게요!",
            sim_line,
        ]
    elif any(k in q_lower for k in ["정기예금", "예금에두는", "예금과얼마나"]):
        lines = [
            "### 💬 지금 조건으로 빚투 vs 그냥 정기예금 비교",
            f"**결론: 현재 정기예금(연 {dep_r}%)에 1,000만 원을 두면 1년 뒤 원금 손실 없이 확정 이자 +{dep_r * 10:.0f}만 원이 쌓입니다.**",
            "",
            f"- **반면 빚투 시**: 대출 이자(연 {loan_r}% 수준)를 먼저 내야 하므로, 최소 예금 이자 + 대출 이자 이상을 벌어야 비로소 예금보다 이득입니다.",
            "- **하락장 차이**: 예금은 원금이 100% 지켜지지만, 레버리지를 쓰면 하락 시 손실이 배수로 커집니다.",
            sim_line,
        ]
    elif any(k in q_lower for k in ["안전한대출한도", "얼마정도", "감당할수있는"]):
        lines = [
            "### 💬 내가 감당할 수 있는 안전한 대출 한도는?",
            "**결론: 초보자라면 '내 돈의 30~50% 이하'만 빌리거나, 월 이자가 내 월 여유자금의 20%를 넘지 않는 선이 안전합니다.**",
            "",
            "- **주식(신용융자)**: 대출 비중이 내 돈의 50% 이하(1.5배 이하)여야 주가가 -30% 빠져도 반대매매를 피할 여력이 생깁니다.",
            "- **부동산(주담대)**: 월 원리금 상환액이 월급의 30%를 넘지 않아야 금리가 올라도 버틸 수 있습니다.",
            sim_line,
        ]
    elif any(k in q_lower for k in ["레버리지비율", "레버리지뜻", "레버리지란", "배수뜻", "레버리지"]):
        lines = [
            "### 💬 레버리지 비율이란 쉽게 무슨 뜻일까?",
            "**결론: 내 돈(자기자본) 대비 '총 얼마를 굴리고 있는지' 또는 '빚을 몇 배로 끌어다 썼는지'를 나타내는 비율입니다.**",
            "",
            "- **쉬운 예시**: 내 돈 `1,000만 원`에 `1,000만 원`을 빌려 총 `2,000만 원`을 투자하면 **레버리지 2배(200%)**입니다.",
            "- **주의점**: 수익 폭이 커지는 만큼 하락 시 손실과 이자 부담도 함께 커집니다.",
            sim_line,
        ]
    elif any(k in q_lower for k in ["담보유지비율", "유지비율"]):
        lines = [
            "### 💬 담보유지비율이란 무슨 뜻일까?",
            "**결론: 빌린 돈 대비 내 계좌 잔고가 최소한 유지해야 하는 기준 비율(통상 140% 안팎)입니다.**",
            "",
            "- **주의점**: 기준선 아래로 떨어지면 추가 담보를 넣거나 **반대매매** 위험이 생깁니다.",
            sim_line,
        ]
    elif is_rate_stock_vs_bond:
        lines = [
            "### 💬 금리 상승기, 주식 vs 채권 레버리지 어디가 더 불리할까?",
            f"**결론: 금리 상승의 직접적인 가격 하락 압박 측면에서는 '채권(특히 장기채) 레버리지'가 불리하기 쉽고, 차입 이자(연 {loan_r}% 수준)까지 합치면 둘 다 손실이 커질 수 있습니다.**",
            "",
            "- **채권 레버리지**: 금리가 오르면 기존 채권 가격이 떨어지며, 만기가 길수록 가격 하락 폭이 커져 레버리지 손실이 확대됩니다.",
            f"- **주식 레버리지**: 할인율 상승·차입 비용 부담과 함께, 수익률이 대출 이자(연 {loan_r}% 안팎)를 밑돌면 역마진이 날 수 있습니다.",
            sim_line,
        ]
    elif any(k in q_lower for k in ["신용대출", "마통", "마이너스통장"]):
        lines = [
            "### 💬 신용대출·마이너스통장 투자, 괜찮을까?",
            f"**결론: 강제 반대매매는 없지만, 매달 이자(평균 연 {loan_r}% 수준)와 원금 상환 부담이 남으므로 신중해야 합니다.**",
            "",
            f"- **참고 금리**: 정기예금 연 `{dep_r}%`, 가계대출 평균 연 `{loan_r}%` 수준입니다.",
            sim_line,
        ]
    elif any(k in q_lower for k in ["레버리지etf", "음의복리", "오래들고", "2배", "3배"]):
        lines = [
            "### 💬 레버리지 ETF, 오래 들고 있어도 될까?",
            "**결론: 일간 등락률의 2배·3배를 추종하므로 횡보장에서 '음의 복리(변동성 끌림)'로 원금이 깎일 수 있어 장기 보유는 신중해야 합니다.**",
            sim_line,
        ]
    elif any(k in q_lower for k in ["반대매매", "담보", "신용융자"]):
        lines = [
            "### 💬 신용융자와 반대매매, 언제 일어나나요?",
            "**결론: 계좌 담보가치가 유지 기준(보통 140%) 아래로 내려가면 증권사가 주식을 강제로 처분해 대출금을 회수합니다.**",
            sim_line,
        ]
    elif any(k in q_lower for k in ["역전세", "갭투자"]):
        lines = [
            "### 💬 갭투자에서 역전세가 나면 어떻게 되나요?",
            "**결론: 만기 시 전세 시세가 하락하면 집주인이 차액만큼 현금을 마련해 세입자에게 돌려줘야 하므로 유동성 부담이 커집니다.**",
            sim_line,
        ]
    elif any(k in q_lower for k in ["ltv", "dsr"]):
        lines = [
            "### 💬 LTV·DSR은 쉽게 무슨 뜻인가요?",
            "**결론: LTV는 집값 대비 대출 가능 비율, DSR은 연 소득 대비 전체 대출 원리금 상환 비율입니다.**",
            sim_line,
        ]
    elif any(k in q_lower for k in ["주담대", "금리", "월이자"]):
        lines = [
            "### 💬 금리 상승과 이자 부담, 무엇을 봐야 할까?",
            f"**결론: 기준금리({base_r}%)와 대출 금리가 오를수록 대출 원금이 클수록 매달 나가는 이자 부담이 커집니다.**",
            sim_line,
        ]
    elif any(k in q_lower for k in ["청산", "코인", "선물", "마진"]):
        lines = [
            "### 💬 코인 레버리지·강제 청산, 무엇을 조심해야 할까?",
            "**결론: 레버리지 배율이 높을수록 반대 방향 가격 변동이 조금만 나와도 증거금이 줄어 강제 청산 위험이 커집니다.**",
            sim_line,
        ]
    else:
        lines = [
            f"### 💬 {guide['title']} ({subtype}) 핵심 요약",
            f"**결론: 빌린 돈으로 투자할 때는 대출 이자(평균 연 {loan_r}%)를 넘어설 수 있는지와 하락장(MDD) 손실을 버틸 수 있는지가 핵심입니다.**",
            "",
            f"- **구조**: {guide['summary']}",
            f"- **핵심 위험**: {guide['risks']}",
            sim_line,
        ]
    return "\n".join([line for line in lines if line is not None])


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

CREDIT_BALANCE_FALLBACK = [
    25.1, 26.4, 27.8, 29.5, 31.2, 33.4, 35.1, 36.7, 33.9, 30.8, 31.5, 29.2, 24.99
]


def _classify_risk(volatility_pct: float | None, mdd_pct: float | None, credit_ratio: float | None) -> tuple[str, str]:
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
    codes = list(FEATURED_CREDIT_META.keys())
    with ThreadPoolExecutor(max_workers=6) as executor:
        results = list(executor.map(analyze_stock_leverage, codes))
    return results


def answer_leverage_qa(raw_query: str, question: str, sim_params: dict | None = None, conversation_id: str = "") -> dict:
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
    context_text = "\n".join(context_lines)

    gemini_ans, gemini_err = _ask_gemini_qa(question, context_text)
    if gemini_ans:
        return {
            "stock": stock,
            "answer": gemini_ans,
            "answer_markdown": gemini_ans,
            "conversation_id": conversation_id,
            "ai_used": True,
            "ai_error": None,
        }

    dify_res = send_chat_leverage(question, context_text=context_text, conversation_id=conversation_id)
    if not dify_res.get("error") and dify_res.get("answer"):
        return {
            "stock": stock,
            "answer": dify_res["answer"],
            "answer_markdown": dify_res["answer"],
            "conversation_id": dify_res.get("conversation_id", ""),
            "ai_used": True,
            "ai_error": None,
        }

    fallback_lines = [
        f"### 📊 {stock['name']} ({stock['code']}) 실시간 빚투 진단",
        f"- **현재가**: {price_str} ({'+' if stock['change_pct'] >= 0 else ''}{stock['change_pct']:.2f}%) | **위험등급**: **{stock['risk_level']}**",
        f"- **1년 실측 리스크**: 변동성 **{stock.get('volatility_pct')}%** · MDD **{stock.get('mdd_pct')}%** · 베타 **{stock.get('beta')}**",
        f"- **반대매매 시뮬레이션**: 현재가 대비 **{drop_margin:.1f}%** 하락한 **{liq_str}** 도달 시 반대매매 발동 (연간 이자 약 **{annual_interest:.1f}만 원**, 본전 **+{breakeven_pct:.2f}%**)",
    ]
    fallback_md = "\n".join(fallback_lines)
    return {
        "stock": stock,
        "answer": fallback_md,
        "answer_markdown": fallback_md,
        "conversation_id": conversation_id,
        "ai_used": False,
        "ai_error": gemini_err or dify_res.get("error"),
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
        f"- 금리 조건: 대출금리 연 {loan_rate:.1f}%, 비교 정기예금 금리 연 {dep_rate:.1f}%",
        f"- 계산 결과 1 (예금 유지): 1년 확정 수익 +{dep_profit:.1f}만 원",
        f"- 계산 결과 2 (레버리지 평균 수익 시): 이자 {interest_cost:.1f}만 원 차감 후 순손익 {net_profit:+.1f}만 원 ({net_roi:+.1f}%)",
        f"- 계산 결과 3 (최대낙폭 발생 시): 원금 대비 {mdd_roi:.1f}% ({mdd_loss:,.1f}만 원) 손실 위험",
        f"- 손익분기 수익률: 연 +{breakeven_ret:.2f}%",
    ]
    context_text = "\n".join(context_lines)

    metrics = {
        "breakeven_ret": round(breakeven_ret, 2),
        "dep_profit": round(dep_profit, 1),
        "net_profit": round(net_profit, 1),
        "mdd_loss": round(mdd_loss, 1),
        "mdd_roi": round(mdd_roi, 1),
    }

    gemini_ans, gemini_err = _ask_gemini_qa(question, context_text)
    if gemini_ans:
        return {
            "answer": gemini_ans,
            "conversation_id": conversation_id,
            "ai_used": True,
            "ai_error": None,
            "metrics": metrics,
        }

    dify_res = send_chat_leverage(question, context_text=context_text, conversation_id=conversation_id)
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
    ]

    return {
        "answer": "\n".join(fallback_lines),
        "conversation_id": conversation_id,
        "ai_used": False,
        "ai_error": gemini_err or dify_res.get("error"),
        "metrics": metrics,
    }


def _fetch_ecos_chunks(stat_code: str, item_code: str, chunks: list[tuple[str, str]]) -> dict[str, float]:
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
    with ThreadPoolExecutor(max_workers=7) as ex:
        items = list(ex.map(_fetch_single_asset_5y, ASSET_BENCHMARKS))
    return {"assets": items}


CATEGORY_GUIDE_CONTEXT = {
    "stock": {
        "title": "주식 투자 (빚투)",
        "summary": "증권사 신용융자, 은행 신용대출·마이너스통장, 레버리지 ETF(2배·3배)를 통해 자기자본 이상으로 주식에 투자하는 방식입니다.",
        "risks": "주가 하락 시 신용융자는 담보유지비율(통상 140%) 미달로 강제 반대매매 위험이 있고, 마이너스통장은 반대매매는 없지만 매달 이자가 누적됩니다. 레버리지 ETF는 횡보장에서 일간 변동성 끌림(음의 복리)으로 원금이 깎일 수 있습니다.",
    },
    "real_estate": {
        "title": "부동산 투자 (주담대·갭투자)",
        "summary": "주택담보대출(주담대)·전세퇴거자금 대출 또는 세입자 전세보증금을 레버리지(갭투자)로 활용해 아파트를 매수하는 방식입니다.",
        "risks": "금리가 오르면 월 원리금 상환 부담(DSR)이 급증하고, 집값이나 전세가가 하락(역전세)하거나 세입자를 못 구하면 보증금 반환 자금 압박과 경매 위험이 생깁니다.",
    },
    "coin": {
        "title": "코인(가상자산) 투자 (마진·선물 레버리지)",
        "summary": "거래소에 증거금을 맡기고 2배~20배 이상의 레버리지로 가격 상승(롱) 또는 하락(숏)에 베팅하는 방식입니다.",
        "risks": "가상자산은 24시간 거래되며 변동성이 매우 커서, 10배 레버리지 기준 약 9~10%만 반대로 움직여도 증거금 전액이 강제 청산(Liquidation)될 수 있습니다.",
    },
    "other": {
        "title": "기타 자산 투자 (금·원자재·해외주식·채권·리츠)",
        "summary": "금, 원자재, 해외주식, 펀드 등에 대출이나 레버리지 상품으로 투자하는 방식입니다.",
        "risks": "금·채권 등 비교적 변동성이 낮은 자산이라도 차입 비율이 커지면 환율 변동·대출 금리 역마진·최대낙폭(MDD) 확대로 원금 손실이 커집니다.",
    },
}


def get_project_analytics_summary() -> dict:
    bok = get_bok_interest_rates()
    latest = bok.get("latest", {})
    base_rate = float(latest.get("base_rate", 3.25))
    dep_rate = float(latest.get("deposit_rate", 3.60))
    loan_rate = float(latest.get("loan_rate", 5.45))

    rate_spread_pp = round(loan_rate - dep_rate, 2)
    hurdle_2x_bank = round((dep_rate + loan_rate) / 2.0, 2)
    credit_rate = 9.2
    hurdle_2x_credit = round((dep_rate + credit_rate) / 2.0, 2)

    records = bok.get("records", [])
    avg_loan_2y = round(sum(r["loan_rate"] for r in records) / len(records), 2) if records else loan_rate
    avg_dep_2y = round(sum(r["deposit_rate"] for r in records) / len(records), 2) if records else dep_rate

    return {
        "problem_statement": (
            "[초보·개인 투자자]가 [금리·변동성이 높은 상황에서 은행 대출이나 레버리지로 "
            "주식·부동산·코인·기타 자산 중 어디에 얼마나 빌려 투자할지] 결정하기 어렵다. "
            "우리 앱은 [한국은행 ECOS 금리 원자료와 FinanceDataReader 5년 실측 데이터]로 "
            "[4대 빚투 유형별 수익·손실·청산·이자 부담]을 비교해 그 결정을 돕는다."
        ),
        "raw_sources": [
            {
                "name": "한국은행 ECOS 금리 원자료 (722Y001·121Y002·121Y006) + bok_interest_rates.csv",
                "period": "2025.01 ~ 2026.11 (월별 23개 시점)",
                "unit": "월별 연율 (%)",
                "denominator": "예금은행 신규취급액 가중평균 금리",
                "missing_handling": "ECOS Open API 미응답·지연 월은 로컬 CSV 스냅샷으로 보완",
            },
            {
                "name": "FinanceDataReader 7대 자산 시세 (KS11·SPY·VNQ·329200·GLD·148070·BTC-USD)",
                "period": "최근 5년 일별 거래일 기준",
                "unit": "일별 수정종가 (KRW / USD)",
                "denominator": "시작일 종가 대비 연평균 복리수익률(CAGR) 및 전고점 대비 최대낙폭(MDD)",
                "missing_handling": "휴장일·결측 행은 .dropna()로 제거 후 실제 거래일 경과연수로 연환산",
            },
        ],
        "stats": {
            "base_rate": base_rate,
            "deposit_rate": dep_rate,
            "loan_rate": loan_rate,
            "rate_spread_pp": rate_spread_pp,
            "hurdle_2x_bank": hurdle_2x_bank,
            "hurdle_2x_credit": hurdle_2x_credit,
            "avg_loan_2y": avg_loan_2y,
            "avg_dep_2y": avg_dep_2y,
            "raw_verification": (
                f"data/bok_interest_rates.csv ({latest.get('date', '2026-11')}) 원자료 대조: "
                f"기준금리 {base_rate:.2f}%, 정기예금 {dep_rate:.2f}%, 가계대출 {loan_rate:.2f}%"
            ),
            "finding": (
                f"최근 기준금리 {base_rate:.2f}%·가계대출 {loan_rate:.2f}% 환경에서 2배 레버리지(자본 1:대출 1)를 쓰면 "
                f"정기예금({dep_rate:.2f}%)과 이자를 동시에 넘기기 위해 자산이 연 +{hurdle_2x_bank:.2f}%(신용융자 9.2% 기준 +{hurdle_2x_credit:.2f}%) 이상 올라야 본전입니다."
            ),
            "limitation": (
                "과거 5년 일별 종가 기반 CAGR·MDD는 거래 수수료·세금, 부동산 전세보증금 반환(역전세) 유동성 위험, "
                "레버리지 ETF의 일간 복리 끌림(변동성 손실)을 완전히 반영하지 못하므로 시뮬레이터에서 별도 확인해야 합니다."
            ),
        },
        "bok_live": bok.get("ecos_live", False),
    }


CATEGORY_LABELS = {
    "stock": "01 · 주식 투자",
    "real_estate": "02 · 부동산 투자",
    "coin": "03 · 코인 투자",
    "other": "04 · 기타 자산 투자",
}


def _detect_category_mismatch(question: str, current_category: str) -> str | None:
    """질문이 현재 선택된 투자 종류가 아닌 다른 카테고리에 명확히 해당하면 해당 카테고리 키를 반환합니다."""
    q = question.replace(" ", "").lower()
    scores = {"stock": 0, "real_estate": 0, "coin": 0, "other": 0}

    for kw in ["주식", "신용융자", "마통", "마이너스통장", "레버리지etf", "반대매매", "주가"]:
        if kw in q:
            scores["stock"] += 2
    if "신용대출" in q and not any(k in q for k in ["집", "부동산", "아파트", "전세", "주담대"]):
        scores["stock"] += 1

    for kw in ["부동산", "주담대", "주택담보", "갭투자", "역전세", "집값", "아파트", "전세", "ltv", "dsr", "영끌", "깡통주택"]:
        if kw in q:
            scores["real_estate"] += 2

    for kw in ["코인", "비트코인", "가상자산", "선물레버리지", "강제청산", "마진거래"]:
        if kw in q:
            scores["coin"] += 2

    for kw in ["금etf", "s&p", "미국주식", "해외주식", "국고채", "리츠"]:
        if kw in q:
            scores["other"] += 2

    best_cat = max(scores, key=lambda k: scores[k])
    if scores[best_cat] >= 2 and best_cat != current_category and scores.get(current_category, 0) == 0:
        return best_cat
    return None


def _build_follow_ups(question: str, category: str, subtype: str) -> list[str]:
    """질문 내용과 카테고리에 맞춰 대화를 이어갈 추천 후속 질문 2~3개를 생성합니다."""
    q_lower = question.replace(" ", "").lower()
    if any(k in q_lower for k in ["내상황", "추천", "직장인", "월급", "시드", "안전"]):
        return [
            "지금 조건으로 그냥 정기예금에 두는 것과 얼마나 차이 나나요?",
            "내가 감당할 수 있는 안전한 대출 한도는 얼마 정도인가요?",
        ]
    if category == "stock":
        if any(k in q_lower for k in ["신용대출", "신용융자"]):
            return [
                "그럼 주가가 -20% 빠지면 이자 포함 실제로 얼마 손해인가요?",
                "내 상황(시드·성향)을 말하고 맞는 투자 추천받기",
            ]
        return [
            "신용대출로 주식 투자하는 것과 신용융자 중에 뭐가 더 위험한가요?",
            "내 상황(시드·성향)을 말하고 맞는 투자 추천받기",
        ]
    if category == "real_estate":
        return [
            "금리가 1%p 더 오르면 매달 이자가 얼마나 늘어나나요?",
            "갭투자에서 역전세가 나면 현금을 얼마나 준비해야 하나요?",
        ]
    if category == "coin":
        return [
            "2배 저배율도 위험한 이유가 뭔가요?",
            "내 상황(시드·성향)을 말하고 맞는 투자 추천받기",
        ]
    return [
        "대출 금리(연 5.45%)보다 수익이 낮은 자산은 왜 피해야 하나요?",
        "내 상황(시드·성향)을 말하고 맞는 투자 추천받기",
    ]


def answer_category_qa(
    question: str,
    category: str = "stock",
    subtype: str = "신용융자",
    sim_summary: str = "",
    conversation_id: str = "",
) -> dict:
    """
    4대 빚투 유형(주식·부동산·코인·기타 자산)별 자유 질문 Q&A 응답을 생성합니다.
    """
    guide = CATEGORY_GUIDE_CONTEXT.get(category, CATEGORY_GUIDE_CONTEXT["stock"])

    suggested_cat = _detect_category_mismatch(question, category)
    if suggested_cat:
        curr_label = CATEGORY_LABELS.get(category, category)
        target_label = CATEGORY_LABELS.get(suggested_cat, suggested_cat)
        return {
            "answer": (
                f"### ⚠️ 투자 종류 확인 안내\n"
                f"현재 선택된 투자 종류는 **{curr_label}**인데, 질문하신 내용은 **{target_label}**에 관한 것입니다.\n\n"
                f"초보자가 헷갈리지 않도록 **[{target_label}]**로 이동해서 답변을 확인해 주세요!"
            ),
            "conversation_id": conversation_id,
            "ai_used": False,
            "ai_error": None,
            "chart_type": None,
            "category_mismatch": True,
            "suggested_category": suggested_cat,
            "suggested_label": target_label,
        }

    bok = get_bok_interest_rates()
    latest = bok.get("latest", {})

    context_lines = [
        f"- 투자 유형: {guide['title']} (세부 방식: {subtype})",
        f"- 구조 요약: {guide['summary']}",
        f"- 핵심 위험: {guide['risks']}",
        f"- 현재 금리 기준: 기준금리 {latest.get('base_rate', 3.25)}%, 예금 {latest.get('deposit_rate', 3.60)}%, 가계대출 {latest.get('loan_rate', 5.45)}%",
    ]
    if sim_summary:
        context_lines.append(f"- 사용자 시뮬레이터 현재 설정: {sim_summary}")
    context_text = "\n".join(context_lines)

    q_lower = question.replace(" ", "").lower()
    chart_type = None
    has_credit_loan = any(k in q_lower for k in ["신용대출", "마통", "마이너스통장"])
    has_margin_loan = any(k in q_lower for k in ["신용융자", "증권사"])
    is_rate_stock_vs_bond = ("금리" in q_lower) and ("주식" in q_lower) and ("채권" in q_lower)

    if has_credit_loan and has_margin_loan:
        chart_type = "credit_vs_margin"
    elif any(k in q_lower for k in ["레버리지etf", "음의복리", "변동성끌림", "오래들고"]):
        chart_type = "lev_etf_drag"
    elif any(k in q_lower for k in ["역전세", "보증금부족"]) or ("갭투자" in q_lower and any(k in q_lower for k in ["하락", "빠지", "위험", "얼마"])):
        chart_type = "re_gap_shortfall"
    elif (not is_rate_stock_vs_bond) and (
        any(k in q_lower for k in ["월이자", "이자부담"])
        or ("금리" in q_lower and any(k in q_lower for k in ["주담대", "올라", "오르", "상승"]))
    ):
        chart_type = "re_rate_interest"
    elif any(k in q_lower for k in ["청산", "강제청산"]) and any(k in q_lower for k in ["배율", "배", "몇%", "코인", "선물", "마진"]):
        chart_type = "coin_liq"
    elif category == "other" and any(k in q_lower for k in ["mdd", "예금", "수익률"]) and any(k in q_lower for k in ["금", "s&p", "미국", "국고채", "리츠", "비교", "안전"]):
        chart_type = "other_assets"
    elif category == "stock" and any(k in q_lower for k in ["손실", "반대매매", "증폭", "현금", "몇%"]) and not has_credit_loan:
        chart_type = "stock_compare"

    follow_ups = _build_follow_ups(question, category, subtype)

    gemini_ans, gemini_err = _ask_gemini_qa(question, context_text)
    if gemini_ans:
        return {
            "answer": gemini_ans,
            "conversation_id": conversation_id,
            "ai_used": True,
            "ai_error": None,
            "chart_type": chart_type,
            "follow_ups": follow_ups,
        }

    dify_res = send_chat_leverage(question, context_text=context_text, conversation_id=conversation_id)
    if not dify_res.get("error") and dify_res.get("answer"):
        return {
            "answer": dify_res["answer"],
            "conversation_id": dify_res.get("conversation_id", ""),
            "ai_used": True,
            "ai_error": None,
            "chart_type": chart_type,
            "follow_ups": follow_ups,
        }

    fallback_ans = _build_rule_based_qa(question, category, subtype, guide, latest, sim_summary)
    return {
        "answer": fallback_ans,
        "conversation_id": conversation_id,
        "ai_used": False,
        "ai_error": gemini_err or dify_res.get("error"),
        "chart_type": chart_type,
        "follow_ups": follow_ups,
    }
