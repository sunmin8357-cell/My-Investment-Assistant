import logging
import re
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
import FinanceDataReader as fdr

logger = logging.getLogger(__name__)

# KRX 상장종목 캐시 및 주요 종목 별칭
_krx_stock_df = None

# 미국 대표 종목 및 한국 대표 종목 별칭 사전 (한글명/티커 자동 변환)
_COMMON_ALIASES = {
    # 한국 주식
    "네이버": "035420",
    "NAVER": "035420",
    "삼성전자": "005930",
    "삼전": "005930",
    "SK하이닉스": "000660",
    "하이닉스": "000660",
    "하닉": "000660",
    "현대차": "005380",
    "현대자동차": "005380",
    "카카오": "035720",
    "LG엔솔": "373220",
    "LG에너지솔루션": "373220",
    "셀트리온": "068270",
    "에코프로": "086520",
    "에코프로비엠": "247540",
    "포스코홀딩스": "005490",
    "POSCO홀딩스": "005490",
    "기아": "000270",
    "삼성바이오로직스": "207940",
    "삼바": "207940",
    "알테오젠": "196170",
    "크래프톤": "259960",

    # 미국 대표 주식 (한글명 ➜ US Ticker 매핑)
    "엔비디아": "NVDA",
    "NVIDIA": "NVDA",
    "테슬라": "TSLA",
    "TESLA": "TSLA",
    "애플": "AAPL",
    "APPLE": "AAPL",
    "마이크로소프트": "MSFT",
    "마소": "MSFT",
    "MICROSOFT": "MSFT",
    "구글": "GOOGL",
    "알파벳": "GOOGL",
    "GOOGLE": "GOOGL",
    "아마존": "AMZN",
    "AMAZON": "AMZN",
    "메타": "META",
    "페이스북": "META",
    "팔란티어": "PLTR",
    "AMD": "AMD",
    "넷플릭스": "NFLX",
    "인텔": "INTC",
    "브로드컴": "AVGO",
    "TSMC": "TSM",
    "마이크론": "MU",
    "퀄컴": "QCOM",
    "스노우플레이크": "SNOW",
    "쿠팡": "CPNG",
    "SPY": "SPY",
    "QQQ": "QQQ",
    "SOXX": "SOXX"
}

# 미국 주요 주식 상세 메타데이터
_US_STOCK_INFO = {
    "NVDA": {"name": "엔비디아 (NVIDIA)", "market": "NASDAQ", "sector": "반도체/AI 가속기"},
    "TSLA": {"name": "테슬라 (Tesla)", "market": "NASDAQ", "sector": "전기차/자율주행/로보틱스"},
    "AAPL": {"name": "애플 (Apple)", "market": "NASDAQ", "sector": "빅테크 디바이스/서비스"},
    "MSFT": {"name": "마이크로소프트 (Microsoft)", "market": "NASDAQ", "sector": "엔터프라이즈 AI/클라우드"},
    "GOOGL": {"name": "알파벳 A (Alphabet/Google)", "market": "NASDAQ", "sector": "검색/AI/클라우드"},
    "AMZN": {"name": "아마존 (Amazon)", "market": "NASDAQ", "sector": "이커머스/AWS 클라우드"},
    "META": {"name": "메타 (Meta Platforms)", "market": "NASDAQ", "sector": "SNS/메타버스/생성형AI"},
    "PLTR": {"name": "팔란티어 (Palantir)", "market": "NYSE", "sector": "엔터프라이즈 AI/빅데이터 분석"},
    "AMD": {"name": "AMD (Advanced Micro Devices)", "market": "NASDAQ", "sector": "CPU/GPU 반도체"},
    "NFLX": {"name": "넷플릭스 (Netflix)", "market": "NASDAQ", "sector": "글로벌 OTT 스트리밍"},
    "INTC": {"name": "인텔 (Intel)", "market": "NASDAQ", "sector": "CPU 반도체/파운드리"},
    "AVGO": {"name": "브로드컴 (Broadcom)", "market": "NASDAQ", "sector": "통신/AI 주문형반도체(ASIC)"},
    "TSM": {"name": "TSMC (Taiwan Semiconductor)", "market": "NYSE", "sector": "글로벌 1위 반도체 파운드리"},
    "MU": {"name": "마이크론 (Micron)", "market": "NASDAQ", "sector": "메모리 반도체(HBM/DRAM)"},
    "QCOM": {"name": "퀄컴 (Qualcomm)", "market": "NASDAQ", "sector": "스마트폰 AP/무선통신칩"},
    "CPNG": {"name": "쿠팡 (Coupang)", "market": "NYSE", "sector": "한국 이커머스/물류"},
    "SPY": {"name": "SPDR S&P 500 ETF (SPY)", "market": "NYSE Arca", "sector": "미국 시장 대표 벤치마크 ETF"},
    "QQQ": {"name": "Invesco QQQ Trust (QQQ)", "market": "NASDAQ", "sector": "나스닥 100 대표 기술주 ETF"},
    "SOXX": {"name": "iShares Semiconductor ETF (SOXX)", "market": "NASDAQ", "sector": "필라델피아 반도체 지수 ETF"}
}

def is_us_stock(code_or_ticker: str) -> bool:
    """
    주어진 종목코드나 티커가 미국 주식(1~5자리 영문자)인지 판별합니다.
    (예: NVDA, TSLA, AAPL, SPY ➜ True / 005930 ➜ False)
    """
    if not code_or_ticker:
        return False
    c = str(code_or_ticker).strip().upper()
    return bool(re.match(r'^[A-Z]{1,5}$', c))

def resolve_stock_code(query: str) -> str:
    """
    사용자가 한글 종목명(예: '삼성전자', '엔비디아', '테슬라')을 입력하든
    미국 티커('NVDA', 'TSLA') 또는 6자리 한국 종목코드('005930')를 입력하든,
    유효한 식별자(미국 티커 또는 6자리 종목코드)로 자동 변환합니다.
    """
    if not query:
        return ""
    q = str(query).strip()

    # 1. 이미 6자리 숫자 한국 코드인 경우
    if q.isdigit() and len(q) == 6:
        return q

    # 대소문자 및 공백 정규화
    q_norm = q.upper().replace(" ", "")

    # 2. 대표 별칭 매핑 우선 확인 (미국 주식 및 한국 주식 즉시 반환)
    if q in _COMMON_ALIASES:
        return _COMMON_ALIASES[q]
    if q_norm in _COMMON_ALIASES:
        return _COMMON_ALIASES[q_norm]

    # 3. 1~5자리 영문자 티커인 경우 (미국 주식 티커로 바로 인식)
    if is_us_stock(q_norm):
        return q_norm

    # 4. FDR KRX 상장종목 전체 테이블 검색 (한국 종목명 캐시)
    global _krx_stock_df
    try:
        if _krx_stock_df is None or _krx_stock_df.empty:
            logger.info("[QUANT] KRX 상장종목 목록 로드 중 (종목명 검색 캐시 구축)...")
            df = fdr.StockListing("KRX")
            if "Marcap" in df.columns:
                df = df.sort_values(by="Marcap", ascending=False)
            _krx_stock_df = df

        # 4-1. 정확 일치 검색
        for _, row in _krx_stock_df.iterrows():
            name_clean = str(row["Name"]).upper().replace(" ", "")
            if name_clean == q_norm:
                code_val = str(row["Code"]).zfill(6)
                logger.info(f"[QUANT] 종목명 '{query}' ➜ 한국 종목코드 '{code_val}' 정확 매칭 완료")
                return code_val

        # 4-2. 부분 일치 검색 (시가총액 상위 종목 우선)
        for _, row in _krx_stock_df.iterrows():
            name_clean = str(row["Name"]).upper().replace(" ", "")
            if q_norm in name_clean:
                code_val = str(row["Code"]).zfill(6)
                logger.info(f"[QUANT] 종목명 '{query}' ➜ 한국 종목코드 '{code_val}' ({row['Name']}) 부분 매칭 완료")
                return code_val

    except Exception as e:
        logger.warning(f"[QUANT] KRX 종목명 검색 중 예외 발생: {str(e)}")

    # 변환 실패 시 입력값 그대로 반환
    return q

def get_benchmark_comparison(code: str, days: int = 400) -> dict:
    """
    한국 주식은 KOSPI(KS11), 미국 주식은 S&P 500(SPY) 벤치마크 지수를 자동 매칭 수집하여
    1년 수익률 비교, 초과수익률(알파), 시장 민감도(베타), 상관계수를 객관적으로 산출합니다.
    """
    is_us = is_us_stock(code)
    clean_code = code.upper().strip() if is_us else str(code).strip().zfill(6)
    bench_symbol = "SPY" if is_us else "KS11"
    bench_name = "S&P 500 (SPY)" if is_us else "KOSPI"

    start_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    default_res = {
        "beta": 1.0,
        "correlation": 0.0,
        "stock_1y_return": 0.0,
        "benchmark_1y_return": 0.0,
        "kospi_1y_return": 0.0,
        "excess_return": 0.0,
        "outperforming": True,
        "benchmark_name": bench_name,
        "is_us": is_us,
        "diagnosis": f"{bench_name} 벤치마크 데이터 부족"
    }

    try:
        s_df = fdr.DataReader(clean_code, start_date)["Close"].dropna()
        b_df = fdr.DataReader(bench_symbol, start_date)["Close"].dropna()

        if s_df.empty or b_df.empty or len(s_df) < 30:
            return default_res

        merged = pd.concat([s_df, b_df], axis=1, join="inner").dropna()
        merged.columns = ["Stock", "Benchmark"]

        if len(merged) < 20:
            return default_res

        ret = merged.pct_change().dropna()
        cov = ret.cov().iloc[0, 1]
        var_m = ret["Benchmark"].var()
        beta = round(float(cov / var_m), 2) if var_m > 0 else 1.0
        corr = round(float(ret.corr().iloc[0, 1]), 2)

        n = min(250, len(merged))
        sub = merged.iloc[-n:]
        s_ret = round(float((sub["Stock"].iloc[-1] / sub["Stock"].iloc[0] - 1) * 100), 1)
        b_ret = round(float((sub["Benchmark"].iloc[-1] / sub["Benchmark"].iloc[0] - 1) * 100), 1)
        alpha = round(s_ret - b_ret, 1)

        outperforming = alpha > 0
        if beta > 1.2:
            beta_desc = "시장보다 탄력적인 공격형 고베타(High-Beta) 주도주"
        elif beta < 0.8:
            beta_desc = "시장 변동에 둔감한 방어형 저베타(Low-Beta) 안정주"
        else:
            beta_desc = "시장 평균 수준의 흐름을 보이는 중립형 종목"

        diag = (
            f"최근 1년 {bench_name} 대비 {abs(alpha)}%p {'아웃퍼폼(초과 달성)' if outperforming else '언더퍼폼(하회)'} "
            f"| 베타 {beta} ({beta_desc})"
        )

        return {
            "beta": beta,
            "correlation": corr,
            "stock_1y_return": s_ret,
            "benchmark_1y_return": b_ret,
            "kospi_1y_return": b_ret,  # 하위 호환
            "excess_return": alpha,
            "outperforming": outperforming,
            "benchmark_name": bench_name,
            "is_us": is_us,
            "diagnosis": diag
        }

    except Exception as e:
        logger.warning(f"[QUANT] 벤치마크 계산 중 예외 발생 (code={code}, bench={bench_symbol}): {str(e)}")
        return default_res


def get_related_stocks(query: str, code: str, name: str) -> dict:
    """
    사용자가 종목을 검색했을 때 (예: 삼성전자, NVDA), 그룹/계열사 또는 같은 섹터 종목 목록을 반환합니다.
    미국 주식의 경우 같은 섹터 US 종목 목록을 반환합니다.
    """
    # ── 미국 주식 섹터별 연관 종목 ──────────────────────────────────────
    _US_SECTOR_GROUPS = {
        "반도체": ["NVDA", "AMD", "INTC", "AVGO", "QCOM", "MU", "TSM", "SOXX"],
        "빅테크": ["AAPL", "MSFT", "GOOGL", "AMZN", "META", "NFLX"],
        "AI": ["NVDA", "MSFT", "GOOGL", "META", "PLTR", "AMD"],
        "전기차": ["TSLA"],
        "이커머스": ["AMZN", "CPNG"],
    }

    if is_us_stock(code):
        ticker = code.upper()
        info = _US_STOCK_INFO.get(ticker, {})
        sector = info.get("sector", "")

        # 섹터 키워드 매칭
        related_tickers = []
        for sector_key, tickers in _US_SECTOR_GROUPS.items():
            if sector_key in sector or ticker in tickers:
                related_tickers = tickers[:8]
                group_label = f"{sector_key} 미국 섹터 종목"
                break
        else:
            # 섹터 매치 없는 경우 기본 빅테크 목록
            related_tickers = ["NVDA", "AAPL", "MSFT", "GOOGL", "AMZN", "META", "TSLA", "AMD"]
            group_label = "미국 주요 종목"

        items = []
        for t in related_tickers:
            t_info = _US_STOCK_INFO.get(t, {})
            items.append({
                "code": t,
                "name": t_info.get("name", t),
                "market": t_info.get("market", "NASDAQ"),
                "is_current": (t == ticker),
                "is_us": True
            })
        return {"group_label": group_label, "items": items}

    # ── 한국 주식 그룹/계열사 종목 ───────────────────────────────────────
    global _krx_stock_df
    try:
        if _krx_stock_df is None or _krx_stock_df.empty:
            df = fdr.StockListing("KRX")
            if "Marcap" in df.columns:
                df = df.sort_values(by="Marcap", ascending=False)
            _krx_stock_df = df

        groups = [
            "삼성", "현대", "SK", "LG", "카카오", "에코프로", "포스코", "POSCO",
            "한화", "셀트리온", "두산", "롯데", "CJ", "신한", "KB", "하나",
            "우리", "KT", "하이브", "크래프톤", "네이버", "NAVER", "엔씨"
        ]
        target_group = None
        for g in groups:
            if g.upper() in name.upper() or g.upper() in query.upper():
                target_group = g
                break

        if target_group:
            matched = _krx_stock_df[_krx_stock_df["Name"].str.upper().str.contains(target_group.upper(), na=False)].copy()
            group_label = f"{target_group} 그룹 및 관련 분야"
        else:
            clean_q = query.strip()
            matched = _krx_stock_df[_krx_stock_df["Name"].str.contains(clean_q, na=False)].copy()
            group_label = f"'{query}' 연관 종목"

        if "Marcap" in matched.columns:
            matched = matched.sort_values(by="Marcap", ascending=False)

        items = []
        for _, row in matched.head(8).iterrows():
            c = str(row["Code"]).zfill(6)
            items.append({
                "code": c,
                "name": str(row["Name"]),
                "market": str(row.get("Market", "KRX")),
                "is_current": (c == str(code).zfill(6)),
                "is_us": False
            })

        return {"group_label": group_label, "items": items}

    except Exception as e:
        logger.warning(f"[QUANT] 연관 종목 추출 중 오류: {str(e)}")
        return {"group_label": "", "items": []}


def fetch_technical_indicators(code: str, days: int = 1100) -> dict:
    """
    한국 종목코드(6자리) 또는 미국 티커(NVDA, TSLA 등)으로 FDR 주가를 수집하고
    이동평균(MA 20/60/120), RSI(14), MACD(12,26,9), 볼린저밴드(20,2),
    52주 최고/최저가 괴리율, 일간 등락률 및 주요 이벤트를 계산합니다.
    """
    is_us = is_us_stock(code)
    if is_us:
        clean_code = code.upper().strip()
    else:
        clean_code = str(code).strip().zfill(6)
    start_date = (datetime.now() - timedelta(days=days + 150)).strftime("%Y-%m-%d")

    logger.info(f"[QUANT] FDR 시세 수집 시작 (code={clean_code}, start={start_date})")

    result = {
        "code": clean_code,
        "name": "",
        "latest": {},
        "chart_data": {
            "dates": [],
            "close": [],
            "change_pct": [],
            "change_val": [],
            "events": [],
            "ma20": [],
            "ma60": [],
            "ma120": [],
            "rsi14": [],
            "macd": [],
            "macd_signal": [],
            "macd_hist": [],
            "bb_upper": [],
            "bb_mid": [],
            "bb_lower": []
        },
        "errors": []
    }

    try:
        df = fdr.DataReader(clean_code, start_date)
        if df.empty or len(df) < 30:
            msg = f"해당 종목({clean_code})의 주가 데이터가 부족하거나 조회되지 않습니다."
            logger.warning(f"[WARNING] {msg}")
            result["errors"].append(msg)
            return result

        df["MA20"] = df["Close"].rolling(window=20).mean()
        df["MA60"] = df["Close"].rolling(window=60).mean()
        df["MA120"] = df["Close"].rolling(window=120).mean()

        delta = df["Close"].diff()
        gain = delta.where(delta > 0, 0.0)
        loss = -delta.where(delta < 0, 0.0)
        avg_gain = gain.rolling(window=14).mean()
        avg_loss = loss.rolling(window=14).mean()
        rs = avg_gain / avg_loss.replace(0, np.nan)
        df["RSI14"] = 100 - (100 / (1 + rs))
        df["RSI14"] = df["RSI14"].fillna(50)

        exp12 = df["Close"].ewm(span=12, adjust=False).mean()
        exp26 = df["Close"].ewm(span=26, adjust=False).mean()
        df["MACD"] = exp12 - exp26
        df["MACD_Signal"] = df["MACD"].ewm(span=9, adjust=False).mean()
        df["MACD_Hist"] = df["MACD"] - df["MACD_Signal"]

        df["BB_Mid"] = df["Close"].rolling(window=20).mean()
        std20 = df["Close"].rolling(window=20).std()
        df["BB_Upper"] = df["BB_Mid"] + (std20 * 2)
        df["BB_Lower"] = df["BB_Mid"] - (std20 * 2)

        df["Change_Pct"] = (df["Close"].pct_change() * 100).round(2)
        df["Change_Val"] = df["Close"].diff().round(0)

        # 주요 이벤트 / 시그널 자동 주석 태깅
        events = []
        for i in range(len(df)):
            ev = []
            c_pct = df["Change_Pct"].iloc[i]
            rsi = df["RSI14"].iloc[i]
            close = df["Close"].iloc[i]
            bb_u = df["BB_Upper"].iloc[i]
            bb_l = df["BB_Lower"].iloc[i]

            if pd.notnull(c_pct):
                if c_pct >= 4.0:
                    ev.append(f"🔥 일간 급등 (+{c_pct:.1f}%)")
                elif c_pct <= -4.0:
                    ev.append(f"⚠️ 일간 급락 ({c_pct:.1f}%)")

            if pd.notnull(rsi):
                if rsi >= 70:
                    ev.append(f"⚡ RSI 과매수 ({rsi:.1f})")
                elif rsi <= 30:
                    ev.append(f"💡 RSI 과매도 ({rsi:.1f})")

            if pd.notnull(bb_u) and close > bb_u:
                ev.append("🚀 볼린저 상단 돌파")
            elif pd.notnull(bb_l) and close < bb_l:
                ev.append("🛡️ 볼린저 하단 이탈")

            events.append(" | ".join(ev) if ev else "")

        latest_row = df.iloc[-1]

        # 52주(약 252영업일) 최고가 / 최저가 계산
        lookback_1y = df.tail(252)
        w52_high = round(float(lookback_1y["Close"].max()), 2)
        w52_low = round(float(lookback_1y["Close"].min()), 2)
        latest_close_val = float(latest_row["Close"]) if pd.notnull(latest_row["Close"]) else None
        gap_from_high = round((latest_close_val / w52_high - 1) * 100, 1) if latest_close_val and w52_high else None
        gap_from_low = round((latest_close_val / w52_low - 1) * 100, 1) if latest_close_val and w52_low else None

        result["latest"] = {
            "latest_close": round(float(latest_row["Close"]), 4) if pd.notnull(latest_row["Close"]) else None,
            "is_us": is_us,
            "52w_high": w52_high,
            "52w_low": w52_low,
            "52w_gap_from_high": gap_from_high,
            "52w_gap_from_low": gap_from_low,
            "ma20": round(float(latest_row["MA20"]), 4) if pd.notnull(latest_row["MA20"]) else None,
            "ma60": round(float(latest_row["MA60"]), 4) if pd.notnull(latest_row["MA60"]) else None,
            "ma120": round(float(latest_row["MA120"]), 4) if pd.notnull(latest_row["MA120"]) else None,
            "rsi14": round(float(latest_row["RSI14"]), 2) if pd.notnull(latest_row["RSI14"]) else None,
            "macd": round(float(latest_row["MACD"]), 4) if pd.notnull(latest_row["MACD"]) else None,
            "macd_signal": round(float(latest_row["MACD_Signal"]), 4) if pd.notnull(latest_row["MACD_Signal"]) else None,
            "macd_hist": round(float(latest_row["MACD_Hist"]), 4) if pd.notnull(latest_row["MACD_Hist"]) else None,
            "bb_upper": round(float(latest_row["BB_Upper"]), 4) if pd.notnull(latest_row["BB_Upper"]) else None,
            "bb_mid": round(float(latest_row["BB_Mid"]), 4) if pd.notnull(latest_row["BB_Mid"]) else None,
            "bb_lower": round(float(latest_row["BB_Lower"]), 4) if pd.notnull(latest_row["BB_Lower"]) else None,
            "volume": int(latest_row["Volume"]) if "Volume" in df.columns and pd.notnull(latest_row.get("Volume")) else None,
        }

        dates = [d.strftime("%Y-%m-%d") for d in df.index]
        def clean_series(series):
            return [round(float(v), 4) if pd.notnull(v) else None for v in series]

        result["is_us"] = is_us
        result["chart_data"] = {
            "dates": dates,
            "close": clean_series(df["Close"]),
            "change_pct": clean_series(df["Change_Pct"]),
            "change_val": clean_series(df["Change_Val"]),
            "events": events,
            "ma20": clean_series(df["MA20"]),
            "ma60": clean_series(df["MA60"]),
            "ma120": clean_series(df["MA120"]),
            "rsi14": clean_series(df["RSI14"]),
            "macd": clean_series(df["MACD"]),
            "macd_signal": clean_series(df["MACD_Signal"]),
            "macd_hist": clean_series(df["MACD_Hist"]),
            "bb_upper": clean_series(df["BB_Upper"]),
            "bb_mid": clean_series(df["BB_Mid"]),
            "bb_lower": clean_series(df["BB_Lower"])
        }

        logger.info(
            f"[QUANT] 기술지표 계산 완료: code={clean_code}, is_us={is_us}, "
            f"종가={result['latest']['latest_close']}, RSI14={result['latest']['rsi14']}, "
            f"52W High={w52_high}, 52W Low={w52_low}, 전체 영업일수={len(dates)}"
        )

    except Exception as e:
        msg = f"기술지표 계산 중 오류 발생: {str(e)}"
        logger.error(f"[ERROR] {msg}", exc_info=True)
        result["errors"].append(msg)

    return result


def calculate_portfolio_rebalance(codes: list, total_investment: float = 10000000.0, num_simulations: int = 2500) -> dict:
    """
    탭 2: 보유 종목/ETF 목록과 총 투자금을 받아 최근 1년 시세를 바탕으로
    몬테카를로 시뮬레이션 및 효율적 프론티어(Max Sharpe / Min Volatility) 최적 비중을 계산합니다.
    """
    # 중복 제거 및 6자리 포맷팅
    clean_codes = list(dict.fromkeys([str(c).strip().zfill(6) for c in codes if str(c).strip()]))
    
    result = {
        "codes": clean_codes,
        "total_investment": total_investment,
        "max_sharpe": {},
        "min_variance": {},
        "frontier_points": [],
        "errors": []
    }

    if len(clean_codes) < 2:
        msg = "포트폴리오 리밸런싱을 위해서는 최소 2개 이상의 종목코드가 필요합니다."
        logger.warning(f"[WARNING] {msg}")
        result["errors"].append(msg)
        return result

    start_date = (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
    logger.info(f"[QUANT] 리밸런싱 몬테카를로 연산 시작: 종목={clean_codes}, 투자금={total_investment:,.0f}원")

    try:
        # 1. 각 종목의 일별 종가 수집
        price_dict = {}
        for c in clean_codes:
            try:
                df = fdr.DataReader(c, start_date)
                if not df.empty and "Close" in df.columns:
                    price_dict[c] = df["Close"]
            except Exception as e:
                logger.warning(f"[WARNING] 종목 {c} 시세 수집 실패: {e}")

        if len(price_dict) < 2:
            msg = "정상적으로 시세가 조회된 종목이 2개 미만입니다. 종목코드를 다시 확인해주세요."
            result["errors"].append(msg)
            return result

        price_df = pd.DataFrame(price_dict).dropna()
        if len(price_df) < 50:
            msg = "종목 간 공통 거래일 데이터가 부족하여 분석을 진행할 수 없습니다."
            result["errors"].append(msg)
            return result

        valid_codes = list(price_df.columns)
        n_assets = len(valid_codes)

        # 2. 일별 수익률 및 연간 기대수익률 / 공분산 행렬 계산
        daily_returns = price_df.pct_change().dropna()
        mean_returns = daily_returns.mean() * 250
        cov_matrix = daily_returns.cov() * 250
        rf_rate = 0.035  # 무위험 수익률 3.5%

        # 3. 몬테카를로 시뮬레이션
        weights_record = []
        returns_record = []
        volatility_record = []
        sharpe_record = []

        np.random.seed(42)  # 재현 가능한 연산
        for _ in range(num_simulations):
            w = np.random.random(n_assets)
            w /= np.sum(w)

            ret = np.sum(mean_returns * w)
            vol = np.sqrt(np.dot(w.T, np.dot(cov_matrix, w)))
            sharpe = (ret - rf_rate) / vol if vol > 0 else 0

            weights_record.append(w)
            returns_record.append(ret)
            volatility_record.append(vol)
            sharpe_record.append(sharpe)

        returns_record = np.array(returns_record)
        volatility_record = np.array(volatility_record)
        sharpe_record = np.array(sharpe_record)

        # 4. 최대 샤프 지수 (Max Sharpe) 포트폴리오
        max_sharpe_idx = np.argmax(sharpe_record)
        best_weights = weights_record[max_sharpe_idx]

        # 5. 최소 변동성 (Min Volatility) 포트폴리오
        min_vol_idx = np.argmin(volatility_record)
        min_weights = weights_record[min_vol_idx]

        # 결과 포맷팅 헬퍼 함수
        def build_portfolio_detail(weights, ret, vol, sharpe):
            items = []
            for code, w in zip(valid_codes, weights):
                ratio_pct = round(float(w) * 100, 2)
                allocated_amount = int(total_investment * float(w))
                items.append({
                    "code": code,
                    "weight_pct": ratio_pct,
                    "allocated_amount": allocated_amount
                })
            return {
                "expected_annual_return_pct": round(float(ret) * 100, 2),
                "annual_volatility_pct": round(float(vol) * 100, 2),
                "sharpe_ratio": round(float(sharpe), 2),
                "allocations": items
            }

        result["max_sharpe"] = build_portfolio_detail(
            best_weights, returns_record[max_sharpe_idx],
            volatility_record[max_sharpe_idx], sharpe_record[max_sharpe_idx]
        )

        result["min_variance"] = build_portfolio_detail(
            min_weights, returns_record[min_vol_idx],
            volatility_record[min_vol_idx], sharpe_record[min_vol_idx]
        )

        # 6. 효율적 프론티어 산포도 시각화용 샘플링 (150개 점)
        sample_indices = np.random.choice(num_simulations, size=min(150, num_simulations), replace=False)
        frontier_points = [
            {
                "volatility": round(float(volatility_record[i]) * 100, 2),
                "return": round(float(returns_record[i]) * 100, 2)
            }
            for i in sample_indices
        ]
        result["frontier_points"] = frontier_points

        logger.info(
            f"[QUANT] 리밸런싱 최적화 완료: MaxSharpe 기대수익={result['max_sharpe']['expected_annual_return_pct']}%, "
            f"변동성={result['max_sharpe']['annual_volatility_pct']}%, Sharpe={result['max_sharpe']['sharpe_ratio']}"
        )

    except Exception as e:
        msg = f"포트폴리오 리밸런싱 연산 중 오류: {str(e)}"
        logger.error(f"[ERROR] {msg}", exc_info=True)
        result["errors"].append(msg)

    return result


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    print("=== 포트폴리오 몬테카를로 리밸런싱 테스트 ===")
    test_codes = ["005930", "000660", "069500"]  # 삼성전자, SK하이닉스, KODEX 200
    res = calculate_portfolio_rebalance(test_codes, total_investment=10000000.0)
    print("\n[최대 샤프지수 최적 비중]:")
    print("기대 연수익률:", res["max_sharpe"].get("expected_annual_return_pct"), "%")
    print("연간 변동성:", res["max_sharpe"].get("annual_volatility_pct"), "%")
    print("샤프 지수:", res["max_sharpe"].get("sharpe_ratio"))
    for item in res["max_sharpe"].get("allocations", []):
        print(f"  - 종목 {item['code']}: {item['weight_pct']}% ({item['allocated_amount']:,}원)")
    print("\n에러 목록:", res.get("errors"))
