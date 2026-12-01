import os
import re
import logging
import requests
from datetime import datetime, timedelta
from dotenv import load_dotenv

try:
    import FinanceDataReader as fdr
    _FDR_AVAILABLE = True
except ImportError:
    _FDR_AVAILABLE = False

# .env 환경변수 로드
load_dotenv()

# 로깅 설정 (print 대신 logging 모듈 사용)
logger = logging.getLogger(__name__)

# 네이버 서버 문전박대 방지를 위한 매너 명찰 (User-Agent 헤더)
HEADERS = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/124.0.0.0 Safari/537.36'
    )
}

def clean_number(value):
    """
    텍스트 지표에서 콤마(,) 및 단위(원, 배, % 등)를 제거하고
    순수 정수(int) 또는 실수(float)로 변환하는 정제 함수.
    값이 없거나 변환 불가능한 경우 None 반환.
    """
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return value

    val_str = str(value).strip()
    if not val_str or val_str in ('-', 'N/A', 'null'):
        return None

    # 쉼표(,) 제거
    val_str = val_str.replace(',', '')

    # 숫자와 소수점, 마이너스 부호만 남기기
    cleaned = re.sub(r'[^0-9.\-]', '', val_str)
    if not cleaned or cleaned in ('-', '.'):
        return None

    try:
        if '.' in cleaned:
            return float(cleaned)
        return int(cleaned)
    except ValueError:
        return None


def parse_korean_money(val_str: str):
    """
    '782조 4,266억', '1,234억' 등의 한글 금액 단위를
    원 단위 순수 정수(int)로 변환합니다.
    """
    if not val_str:
        return None

    s = str(val_str).replace(',', '').strip()
    total = 0
    matched = False

    # '조' 단위 파싱
    jo_match = re.search(r'(\d+)\s*조', s)
    if jo_match:
        total += int(jo_match.group(1)) * (10 ** 12)
        matched = True

    # '억' 단위 파싱
    eok_match = re.search(r'(\d+)\s*억', s)
    if eok_match:
        total += int(eok_match.group(1)) * (10 ** 8)
        matched = True

    # '만' 단위 파싱
    man_match = re.search(r'(\d+)\s*만', s)
    if man_match:
        total += int(man_match.group(1)) * (10 ** 4)
        matched = True

    if matched:
        return total

    # 조/억/만 단위가 없는 단순 숫자인 경우
    return clean_number(s)


def fetch_serper_news(stock_name: str) -> tuple[list, list]:
    """
    정식 종목명으로 Serper News API를 호출하여 최신 관련 뉴스를 5개 수집합니다.
    API 키 미설정 또는 호출 오류 시 빈 리스트와 에러 메시지를 반환합니다.
    """
    news_items = []
    errors = []

    serper_api_key = os.getenv('SERPER_API_KEY')
    if not serper_api_key or serper_api_key == 'your_serper_api_key_here':
        msg = "Serper API Key가 설정되지 않았습니다 (.env 파일의 SERPER_API_KEY를 입력해주세요)"
        logger.warning(f"[WARNING] {msg}")
        errors.append(msg)
        return news_items, errors


def fetch_us_stock_data(ticker: str) -> dict:
    """
    미국 주식 티커(NVDA, TSLA, AAPL 등)로 FDR을 통해 주가 시세와 Serper 뉴스를 수집합니다.
    네이버 증권 대신 FDR(FinanceDataReader)로 현재가·52주 고/저가·거래량을 취합합니다.
    """
    from quant import _US_STOCK_INFO

    ticker = ticker.upper().strip()
    info = _US_STOCK_INFO.get(ticker, {})
    display_name = info.get("name", ticker)
    market = info.get("market", "US")
    sector = info.get("sector", "")

    result = {
        "code": ticker,
        "name": display_name,
        "market": market,
        "sector": sector,
        "is_us": True,
        "snapshot": {
            "current_price": None,
            "change_rate": None,
            "market_cap": None,
            "per": None,
            "pbr": None,
            "currency": "USD",
            "52w_high": None,
            "52w_low": None,
            "volume": None,
            "gap_from_52w_high": None,
        },
        "financials": [],
        "news": [],
        "errors": []
    }

    if not _FDR_AVAILABLE:
        result["errors"].append("FinanceDataReader가 설치되지 않아 미국 주가 수집 불가")
        return result

    try:
        start_date = (datetime.now() - timedelta(days=400)).strftime("%Y-%m-%d")
        df = fdr.DataReader(ticker, start_date)

        if df.empty or len(df) < 2:
            result["errors"].append(f"미국 주식 시세 조회 실패: '{ticker}' — FDR에서 데이터 없음")
            return result

        latest = df.iloc[-1]
        prev = df.iloc[-2]

        current_price = round(float(latest["Close"]), 4)
        prev_close = round(float(prev["Close"]), 4)
        change_rate = round((current_price / prev_close - 1) * 100, 2) if prev_close else 0.0

        # 52주(약 252영업일) 최고가/최저가
        lookback_1y = df.tail(252)
        w52_high = round(float(lookback_1y["Close"].max()), 4)
        w52_low = round(float(lookback_1y["Close"].min()), 4)
        gap_from_high = round((current_price / w52_high - 1) * 100, 1) if w52_high else None
        volume = int(latest["Volume"]) if "Volume" in df.columns and pd.notnull(latest.get("Volume")) else None

        result["snapshot"]["current_price"] = current_price
        result["snapshot"]["change_rate"] = change_rate
        result["snapshot"]["52w_high"] = w52_high
        result["snapshot"]["52w_low"] = w52_low
        result["snapshot"]["gap_from_52w_high"] = gap_from_high
        result["snapshot"]["volume"] = volume
        result["snapshot"]["currency"] = "USD"

        logger.info(f"[US] {ticker} FDR 수집 완료: 현재가=${current_price}, 등락률={change_rate}%, 52W High=${w52_high}")

    except Exception as e:
        msg = f"미국 주식 FDR 수집 중 오류({ticker}): {str(e)}"
        logger.error(f"[ERROR] {msg}")
        result["errors"].append(msg)

    # Serper 뉴스 수집 (영어+한국어 혼용으로 검색)
    news_query = f"{display_name} {ticker} stock"
    try:
        news_items, news_errors = fetch_serper_news(news_query) or ([], ["뉴스 수집 실패"])
        result["news"] = news_items
        if news_errors:
            result["errors"].extend(news_errors)
    except Exception as e:
        result["errors"].append(f"뉴스 수집 오류: {str(e)}")

    return result


def fetch_stock_data(code: str) -> dict:
    """
    종목코드(6자리)로 네이버 증권 3대 API와 Serper News API를 통합 호출하여
    시세 스냅샷, 실적 추이, 최신 뉴스 5건을 취합한 최종 JSON을 반환합니다.
    """
    result = {
        "code": str(code).zfill(6),
        "name": "",
        "snapshot": {
            "current_price": None,
            "change_rate": None,
            "market_cap": None,
            "per": None,
            "pbr": None
        },
        "financials": [],
        "news": [],
        "errors": []
    }

    # 종목코드 유효성 검사 (6자리 숫자 여부)
    clean_code = str(code).strip()
    if not clean_code.isdigit() or len(clean_code) != 6:
        msg = f"유효하지 않은 종목코드입니다: '{code}' (6자리 숫자여야 합니다)"
        logger.error(f"[ERROR] {msg}")
        result["errors"].append(msg)
        return result

    result["code"] = clean_code

    # 1. basic API 호출 (정식 종목명, 현재가, 등락률)
    basic_url = f"https://m.stock.naver.com/api/stock/{clean_code}/basic"
    logger.info(f"[NAVER] 네이버 증권 API 접근 시작 (User-Agent 적용) code={clean_code}")

    try:
        res_basic = requests.get(basic_url, headers=HEADERS, timeout=5)
        if res_basic.status_code != 200:
            msg = f"네이버 basic API 접근 실패 (HTTP 상태 코드: {res_basic.status_code})"
            logger.error(f"[ERROR] {msg}")
            result["errors"].append(msg)
            return result

        basic_data = res_basic.json()
        stock_name = basic_data.get("stockName")
        if not stock_name:
            msg = f"종목명 파싱 실패: 해당 코드({clean_code})의 종목 정보를 찾을 수 없습니다."
            logger.error(f"[ERROR] {msg}")
            result["errors"].append(msg)
            return result

        result["name"] = stock_name
        result["snapshot"]["current_price"] = clean_number(basic_data.get("closePrice"))
        result["snapshot"]["change_rate"] = clean_number(basic_data.get("fluctuationsRatio"))

    except Exception as e:
        msg = f"네이버 basic API 수집 중 오류: {str(e)}"
        logger.error(f"[ERROR] {msg}")
        result["errors"].append(msg)
        return result

    # 2. integration API 호출 (시총, PER, PBR)
    integration_url = f"https://m.stock.naver.com/api/stock/{clean_code}/integration"
    try:
        res_int = requests.get(integration_url, headers=HEADERS, timeout=5)
        if res_int.status_code == 200:
            int_data = res_int.json()
            total_infos = int_data.get("totalInfos", [])
            info_map = {item.get("code"): item.get("value") for item in total_infos if item.get("code")}

            result["snapshot"]["market_cap"] = parse_korean_money(info_map.get("marketValue"))
            result["snapshot"]["per"] = clean_number(info_map.get("per"))
            result["snapshot"]["pbr"] = clean_number(info_map.get("pbr"))

            logger.info(
                f"[PARSE] 투자정보 파싱 완료: market_cap={result['snapshot']['market_cap']}, "
                f"per={result['snapshot']['per']}, pbr={result['snapshot']['pbr']}"
            )
        else:
            msg = f"네이버 integration API 접근 실패 (HTTP 상태 코드: {res_int.status_code})"
            logger.warning(f"[WARNING] {msg}")
            result["errors"].append(msg)

    except Exception as e:
        msg = f"네이버 integration API 수집 중 오류: {str(e)}"
        logger.error(f"[ERROR] {msg}")
        result["errors"].append(msg)

    # 3. finance/annual API 호출 (연간 실적 표 및 추정치 신호등)
    finance_url = f"https://m.stock.naver.com/api/stock/{clean_code}/finance/annual"
    try:
        res_fin = requests.get(finance_url, headers=HEADERS, timeout=5)
        if res_fin.status_code == 200:
            fin_data = res_fin.json()
            fi = fin_data.get("financeInfo", {})
            title_list = fi.get("trTitleList", [])

            rows = {row.get("title"): row.get("columns", {}) for row in fi.get("rowList", []) if row.get("title")}

            rev_dict = rows.get("매출액", {})
            op_dict = rows.get("영업이익", {})
            roe_dict = rows.get("ROE", {})

            financial_items = []
            for col in title_list:
                key = col.get("key")
                raw_title = col.get("title", "")
                period = raw_title.rstrip(".")
                is_consensus = (col.get("isConsensus") == "Y")

                rev_raw = clean_number(rev_dict.get(key, {}).get("value"))
                revenue = rev_raw * (10 ** 8) if rev_raw is not None else None

                op_raw = clean_number(op_dict.get(key, {}).get("value"))
                operating_income = op_raw * (10 ** 8) if op_raw is not None else None

                roe = clean_number(roe_dict.get(key, {}).get("value"))

                financial_items.append({
                    "period": period,
                    "period_type": "annual",
                    "is_consensus": is_consensus,
                    "revenue": revenue,
                    "operating_income": operating_income,
                    "roe": roe
                })

            result["financials"] = financial_items
            logger.info(f"[PARSE] 실적 파싱 완료: {len(financial_items)}개년 데이터 (추정치 구분 포함)")
        else:
            msg = f"네이버 finance API 접근 실패 (HTTP 상태 코드: {res_fin.status_code})"
            logger.warning(f"[WARNING] {msg}")
            result["errors"].append(msg)

    except Exception as e:
        msg = f"네이버 finance API 수집 중 오류: {str(e)}"
        logger.error(f"[ERROR] {msg}")
        result["errors"].append(msg)

    # 4. Serper News API 호출 (반드시 '정식 종목명'으로 조회)
    news_items, news_errors = fetch_serper_news(result["name"]) or ([], ["뉴스 수집 실패"])
    result["news"] = news_items
    if news_errors:
        result["errors"].extend(news_errors)

    logger.info(f"[RESPONSE] 수집 완료 / name={result['name']}, news_count={len(result['news'])}, errors={len(result['errors'])}")
    return result


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
    test_result = fetch_stock_data("000660")
    import json
    print("\n[수집 결과 미리보기 (JSON)]")
    print(json.dumps(test_result, indent=2, ensure_ascii=False))

