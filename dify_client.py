import os
import time
import logging
import requests
from dotenv import load_dotenv

load_dotenv(override=True)
logger = logging.getLogger(__name__)

DIFY_BASE_URL = os.getenv("DIFY_BASE_URL", "https://api.dify.ai/v1").rstrip("/")

def send_dify_message(api_key: str, query: str, inputs: dict = None, conversation_id: str = "", user: str = "investor-user") -> dict:
    """
    Dify 챗봇(Chatbot) REST API (/v1/chat-messages)를 호출하여 답변을 수신합니다.
    (response_mode: blocking 방식)
    """
    if not api_key or api_key.startswith("your_dify_"):
        msg = "Dify API Key가 설정되지 않았습니다 (.env 파일의 설정을 확인해주세요)"
        logger.warning(f"[WARNING] {msg}")
        return {
            "answer": msg,
            "conversation_id": conversation_id,
            "error": msg
        }

    url = f"{DIFY_BASE_URL}/chat-messages"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "inputs": inputs or {},
        "query": query,
        "response_mode": "blocking",
        "conversation_id": conversation_id or "",
        "user": user
    }

    # 보안 규칙: API Key는 절대 로그에 출력하지 않고 Query 요약만 로깅
    query_preview = (query[:60] + "...") if len(query) > 60 else query
    logger.info(f"[DIFY] Dify Chat API 호출 (Query: '{query_preview}', conv_id='{conversation_id}')")

    max_retries = 3
    for attempt in range(1, max_retries + 1):
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=40)
            if response.status_code == 200:
                data = response.json()
                answer = data.get("answer", "")
                new_conv_id = data.get("conversation_id", conversation_id)
                logger.info(f"[DIFY] Dify AI 응답 수신 완료 (answer_len={len(answer)}, conv_id='{new_conv_id}')")
                return {
                    "answer": answer,
                    "conversation_id": new_conv_id,
                    "error": None
                }

            res_text = response.text
            # 구글 Gemini 일시적 과부하(high demand) 또는 429/503 발생 시 자동 재시도
            is_high_demand = ("high demand" in res_text.lower()) or response.status_code in [429, 503]
            if is_high_demand and attempt < max_retries:
                wait_seconds = attempt * 2  # 2초, 4초 대기 후 자동 재시도
                logger.warning(f"[DIFY] Gemini 모델 트래픽 과부하 감지. {wait_seconds}초 후 자동 재시도 ({attempt}/{max_retries})...")
                time.sleep(wait_seconds)
                continue

            # 재시도 실패 시 친절한 사용자 안내 메시지 생성
            if "high demand" in res_text.lower():
                user_msg = (
                    "⚠️ **AI 모델(Google Gemini) 서버의 일시적 트래픽 과부하 상태입니다.**\n\n"
                    "구글 서버에 일시적으로 요청이 몰려 응답이 지연되었습니다. **약 30초~1분 후 다시 질문해 주세요.**\n\n"
                    "💡 *해결 팁: Dify 웹 콘솔에서 해당 챗봇의 모델을 `gemini-1.5-flash` 또는 `gpt-4o-mini`로 변경하시면 트래픽 제한 없이 훨씬 빠르고 안정적으로 이용하실 수 있습니다.*"
                )
            else:
                user_msg = f"AI 응답 생성 중 오류가 발생했습니다: Dify API 호출 실패 (상태 코드: {response.status_code}, 내용: {res_text[:200]})"

            logger.error(f"[ERROR] Dify 호출 실패 (attempt {attempt}): {res_text[:200]}")
            return {
                "answer": user_msg,
                "conversation_id": conversation_id,
                "error": res_text[:200]
            }

        except requests.exceptions.Timeout:
            if attempt < max_retries:
                logger.warning(f"[DIFY] 타임아웃 발생. 2초 후 재시도 ({attempt}/{max_retries})...")
                time.sleep(2)
                continue
            msg = "Dify 서버 응답 시간 초과 (타임아웃). 잠시 후 다시 시도해 주세요."
            logger.error(f"[ERROR] {msg}")
            return {"answer": msg, "conversation_id": conversation_id, "error": msg}
        except Exception as e:
            msg = f"Dify 통신 중 예기치 않은 오류 발생: {str(e)}"
            logger.error(f"[ERROR] {msg}", exc_info=True)
            return {"answer": msg, "conversation_id": conversation_id, "error": msg}


def send_chat_analysis(query: str, stock_data: dict = None, conversation_id: str = "") -> dict:
    """
    탭 1: 종목 심층분석 챗봇 호출
    collector.py가 수집한 네이버 시세/실적 및 뉴스 근거를 주입하고,
    전문 애널리스트 리포트 형식의 체계적인 프롬프트로 분석을 요청합니다.
    """
    load_dotenv(override=True)
    api_key = os.getenv("DIFY_ANALYSIS_API_KEY")

    enriched_query = query
    inputs = {}
    if stock_data:
        snap = stock_data.get("snapshot", {})
        financials = stock_data.get("financials", [])
        news = stock_data.get("news", [])
        is_us = stock_data.get("is_us", False)
        currency = "USD" if is_us else "KRW"
        currency_sym = "$" if is_us else "₩"

        # 가격 및 벤치마크 텍스트
        price_val = snap.get("current_price", 0) or 0
        if is_us:
            price_text = f"${price_val:,.2f}"
        else:
            price_text = f"{price_val:,.0f}원"

        # 실적 텍스트 정리
        fin_lines = []
        for f in financials:
            e_flag = "(추정치E)" if f.get("is_consensus") else "(확정)"
            if is_us:
                rev_str = f"${(f.get('revenue', 0) or 0):,.0f}" if f.get('revenue') else "-"
                op_str  = f"${(f.get('operating_income', 0) or 0):,.0f}" if f.get('operating_income') else "-"
            else:
                rev_str = f"{(f.get('revenue', 0) or 0):,}원" if f.get('revenue') else "-"
                op_str  = f"{(f.get('operating_income', 0) or 0):,}원" if f.get('operating_income') else "-"
            roe_val = f"{f.get('roe')}%" if f.get('roe') is not None else "-"
            fin_lines.append(f"  * {f.get('period')} {e_flag}: 매출액 {rev_str}, 영업이익 {op_str}, ROE {roe_val}")
        fin_text = "\n".join(fin_lines) if fin_lines else "  * 실적 데이터 없음 (미국 주식은 FDR 기반 주가 데이터만 제공)"

        # 뉴스 텍스트 정리
        news_lines = []
        for i, n in enumerate(news[:5], 1):
            news_lines.append(f"  {i}. {n.get('title')} ({n.get('published')}) - {n.get('description', '')[:80]}")
        news_text = "\n".join(news_lines) if news_lines else "  * 뉴스 데이터 없음"

        # 벤치마크 텍스트
        bench = stock_data.get("benchmark", {})
        bench_name = bench.get("benchmark_name", "S&P 500 (SPY)" if is_us else "KOSPI")
        if bench and bench.get("beta") is not None:
            bench_text = (
                f"- {bench_name} 벤치마크 대비 객관적 퍼포먼스 팩트:\n"
                f"  * 1년 수익률 비교: 종목 {bench.get('stock_1y_return')}% vs {bench_name} {bench.get('benchmark_1y_return', bench.get('kospi_1y_return'))}%\n"
                f"  * 시장 대비 초과수익률(알파, Alpha): {bench.get('excess_return'):+}%p ({'시장 아웃퍼폼' if bench.get('outperforming') else '시장 언더퍼폼'})\n"
                f"  * 시장 민감도(베타, Beta): {bench.get('beta')} ({bench.get('diagnosis')})\n"
                f"  * 시장 상관계수: {bench.get('correlation')}\n"
            )
        else:
            bench_text = f"- {bench_name} 벤치마크 지표: 계산 진행 중\n"

        # 미국 주식 추가 정보
        us_extra = ""
        if is_us:
            w52_high = snap.get("52w_high")
            w52_low = snap.get("52w_low")
            gap = snap.get("gap_from_52w_high")
            sector = stock_data.get("sector", "")
            us_extra = (
                f"- 거래소/섹터: {stock_data.get('market', 'NASDAQ')} | {sector}\n"
                f"- 52주 최고가: ${w52_high} / 최저가: ${w52_low} (현재가 고점 대비 {gap:+}%)" if w52_high else ""
            )

        if not conversation_id:
            market_label = "글로벌 애널리스트 (미국 주식)" if is_us else "공인 금융투자분석사(증권사 수석 애널리스트)"
            expert_prompt = (
                f"[지침]\n"
                f"당신은 {market_label}입니다.\n"
                f"아래 제공된 **실제 수집 데이터, {bench_name} 벤치마크 비교 지표, 최신 뉴스**에 철저히 근거하여, "
                f"초보 투자자도 이해하기 쉬우면서도 깊이 있는 전문 종목 심층 분석 리포트를 마크다운 형식으로 작성해주세요.\n"
                f"절대 허위 사실이나 근거 없는 숫자를 지어내지 말고, 오직 제공된 데이터만을 인용하여 객관적으로 서술하세요.\n\n"
                f"--- 제공된 객관적 종목 및 시장 데이터 ---\n"
                f"- 종목명/코드: {stock_data.get('name')} ({stock_data.get('code')}) | 통화: {currency_sym}\n"
                f"- 시세: 현재가 {price_text} (전일대비 등락률 {snap.get('change_rate')}%), 시가총액 {snap.get('market_cap', '미제공')}\n"
                f"- 밸류에이션: PER {snap.get('per', '미제공')}배, PBR {snap.get('pbr', '미제공')}배\n"
                f"{us_extra}\n"
                f"{bench_text}"
                f"- 최근 실적 궤적:\n{fin_text}\n"
                f"- 최신 관련 뉴스 5선:\n{news_text}\n"
                f"---------------------------------\n\n"
                f"[요청 분석 항목]\n"
                f"1. **기업 개요 및 밸류에이션, {bench_name} 벤치마크 대비 초과수익률(알파) 및 베타 분석**\n"
                f"2. **최근 실적 추이 및 성장성/수익성 분석** (매출·영업이익 성장세, ROE 자본효율성)\n"
                f"3. **최신 뉴스로 본 핵심 모멘텀 및 리스크 요인** (수집된 뉴스 기사 기반)\n"
                f"4. **애널리스트 종합 결론 및 투자 유의사항**"
            )
            enriched_query = expert_prompt
        else:
            enriched_query = (
                f"[후속 질의]\n"
                f"분석 대상 종목: {stock_data.get('name')} ({stock_data.get('code')})\n"
                f"사용자 질문: {query}\n\n"
                f"앞서 분석한 데이터와 이전 대화 맥락에 기반하여, 질문에 대해 구체적이고 명확하게 마크다운 형식으로 답변해주세요."
            )
        inputs["stock_code"] = stock_data.get("code", "")
        inputs["stock_name"] = stock_data.get("name", "")
        bench_text = "- 코스피 벤치마크 지표: 계산 진행 중\n"

        if not conversation_id:
            # 최초 심층분석 요청: 증권사 수석 애널리스트 4단계 심층 리포트 프롬프트
            expert_prompt = (
                f"[지침]\n"
                f"당신은 공인 금융투자분석사(증권사 수석 애널리스트)입니다.\n"
                f"아래 제공된 **실제 네이버 증권 수집 데이터, KOSPI 벤치마크 비교 지표, 최신 뉴스**에 철저히 근거하여, "
                f"초보 투자자도 이해하기 쉬우면서도 깊이 있는 전문 종목 심층 분석 리포트를 마크다운 형식으로 작성해주세요.\n"
                f"절대 허위 사실이나 근거 없는 숫자를 지어내지 말고, 오직 제공된 데이터만을 인용하여 객관적으로 서술하세요.\n\n"
                f"--- 제공된 객관적 종목 및 시장 데이터 ---\n"
                f"- 종목명/코드: {stock_data.get('name')} ({stock_data.get('code')})\n"
                f"- 시세: 현재가 {snap.get('current_price', 0):,}원 (전일대비 등락률 {snap.get('change_rate')}%), 시가총액 {snap.get('market_cap', 0):,}원\n"
                f"- 밸류에이션: PER {snap.get('per')}배, PBR {snap.get('pbr')}배\n"
                f"{bench_text}"
                f"- 최근 4개년 실적 궤적:\n{fin_text}\n"
                f"- 최신 관련 뉴스 5선:\n{news_text}\n"
                f"---------------------------------\n\n"
                f"[요청 분석 항목]\n"
                f"1. **기업 개요 및 밸류에이션, 코스피 벤치마크 대비 초과수익률(알파) 및 베타 분석** (시장 대비 아웃퍼폼/언더퍼폼 여부 및 민감도 진단)\n"
                f"2. **최근 실적 추이 및 성장성/수익성 분석** (매출·영업이익 성장세, 흑자전환/적자 여부, ROE 자본효율성)\n"
                f"3. **최신 뉴스로 본 핵심 모멘텀 및 리스크 요인** (수집된 5개 뉴스 기사 기반 분석)\n"
                f"4. **애널리스트 종합 결론 및 투자 유의사항**"
            )
            enriched_query = expert_prompt
        else:
            # 후속 질의응답: 이전 대화 맥락과 수집 데이터 근거로 연속 상담
            enriched_query = (
                f"[후속 질의]\n"
                f"분석 대상 종목: {stock_data.get('name')} ({stock_data.get('code')})\n"
                f"사용자 질문: {query}\n\n"
                f"앞서 분석한 데이터와 이전 대화 맥락에 기반하여, 질문에 대해 구체적이고 명확하게 마크다운 형식으로 답변해주세요."
            )
        inputs["stock_code"] = stock_data.get("code", "")
        inputs["stock_name"] = stock_data.get("name", "")

    return send_dify_message(api_key, enriched_query, inputs=inputs, conversation_id=conversation_id)


def send_chat_tech(query: str, indicator_data: dict = None, conversation_id: str = "") -> dict:
    """
    탭 3: 기술지표 해석기 챗봇 호출
    FDR 기반으로 계산된 MA, RSI, MACD, 볼린저밴드 수치를 사용자 모르게 히든 주입하여 해설을 요청합니다.
    """
    load_dotenv(override=True)
    api_key = os.getenv("DIFY_TECH_API_KEY")

    enriched_query = query
    inputs = {}
    if indicator_data:
        context_text = (
            f"\n\n[Python 백엔드가 계산한 객관적 최신 기술지표 수치]\n"
            f"- 종목: {indicator_data.get('name', '')} ({indicator_data.get('code', '')})\n"
            f"- 최근 종가: {indicator_data.get('latest_close')}원\n"
            f"- 이동평균선: MA20={indicator_data.get('ma20')}, MA60={indicator_data.get('ma60')}, MA120={indicator_data.get('ma120')}\n"
            f"- RSI(14): {indicator_data.get('rsi14')} (70이상 과매수, 30이하 과매도)\n"
            f"- MACD: MACD={indicator_data.get('macd')}, Signal={indicator_data.get('macd_signal')}, Hist={indicator_data.get('macd_hist')}\n"
            f"- 볼린저밴드: 상단={indicator_data.get('bb_upper')}, 중심={indicator_data.get('bb_mid')}, 하단={indicator_data.get('bb_lower')}\n"
            f"AI의 주관적 추측을 배제하고, 오직 위 계산된 기술지표 숫자의 객관적 상태와 의미를 마크다운 형식으로 가독성 높게 설명해주세요."
        )
        enriched_query = query + context_text
        inputs["stock_code"] = indicator_data.get("code", "")
        inputs["stock_name"] = indicator_data.get("name", "")

    return send_dify_message(api_key, enriched_query, inputs=inputs, conversation_id=conversation_id)


def send_chat_leverage(query: str, context_text: str = "", conversation_id: str = "") -> dict:
    """
    탭 4(빚투 진단) 및 탭 5(예금 vs 5대 자산) Q&A 챗봇 호출
    시뮬레이터 설정값과 실시간 수집 데이터를 프롬프트에 주입해 Dify AI 응답을 받습니다.
    """
    load_dotenv(override=True)
    api_key = os.getenv("DIFY_ANALYSIS_API_KEY") or os.getenv("DIFY_TECH_API_KEY")

    enriched_query = query
    if context_text:
        enriched_query = (
            f"[금융 시뮬레이터 및 실시간 데이터 컨텍스트]\n"
            f"{context_text}\n\n"
            f"[사용자 질문]\n"
            f"{query}\n\n"
            f"위 수치와 조건을 근거로 질문 의도에 맞게 핵심만 명확하고 객관적으로 마크다운 형식으로 답변해주세요."
        )

    return send_dify_message(api_key, enriched_query, inputs={}, conversation_id=conversation_id)
