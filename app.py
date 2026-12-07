import os
import logging
from flask import Flask, jsonify, redirect, render_template, render_template_string, request, session
from dotenv import load_dotenv

from collector import fetch_stock_data, fetch_us_stock_data
from quant import (
    fetch_technical_indicators,
    calculate_portfolio_rebalance,
    resolve_stock_code,
    get_benchmark_comparison,
    get_related_stocks,
    is_us_stock,
)
from dify_client import send_chat_analysis, send_chat_tech
from leverage import (
    analyze_stock_leverage,
    answer_category_qa,
    answer_deposit_vs_leverage_qa,
    answer_leverage_qa,
    get_asset_5y_benchmarks,
    get_bok_interest_rates,
    get_featured_leverage_stocks,
    get_macro_leverage_data,
    get_project_analytics_summary,
)

# .env 환경변수 로드
load_dotenv(override=True)

# 로깅 설정 (print 대신 logging 모듈 사용)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or os.environ.get("APP_PIN") or "myy3-pin-secret-key"
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("VERCEL") == "1"

PIN_LOGIN_HTML = """
<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>비밀번호 입력</title>
</head>
<body style="display:flex;justify-content:center;align-items:center;height:100vh;margin:0;font-family:sans-serif;background:#f8fafc;">
  <form method="post" action="/unlock-pin" style="background:#fff;padding:28px;border-radius:12px;box-shadow:0 4px 12px rgba(0,0,0,0.08);text-align:center;">
    <h3 style="margin-top:0;">4자리 비밀번호</h3>
    <input type="password" name="pin" maxlength="4" pattern="[0-9]{4}" inputmode="numeric" required autofocus
           style="font-size:20px;text-align:center;letter-spacing:8px;padding:8px 12px;width:130px;border:1px solid #cbd5e1;border-radius:8px;">
    <br><br>
    <button type="submit" style="padding:10px 22px;background:#2563eb;color:#fff;border:none;border-radius:8px;cursor:pointer;">입장</button>
    {% if error %}<p style="color:#ef4444;font-size:13px;margin-top:10px;">{{ error }}</p>{% endif %}
  </form>
</body>
</html>
"""


def _extract_question(req_data: dict) -> str:
    return (
        req_data.get('question')
        or req_data.get('query')
        or req_data.get('message')
        or ''
    ).strip()


@app.before_request
def check_app_pin():
    expected_pin = (os.environ.get("APP_PIN") or "").strip()
    if not expected_pin:
        return None
    if request.path == "/unlock-pin":
        return None
    if session.get("pin_ok") is True:
        return None
    return render_template_string(PIN_LOGIN_HTML)


@app.route("/unlock-pin", methods=["POST"])
def unlock_pin():
    expected_pin = (os.environ.get("APP_PIN") or "").strip()
    entered_pin = (request.form.get("pin") or "").strip()
    if expected_pin and entered_pin == expected_pin:
        session["pin_ok"] = True
        session.modified = True
        return redirect("/")
    return render_template_string(PIN_LOGIN_HTML, error="4자리 비밀번호가 틀렸습니다.")


# ==============================================================================
# 페이지 라우트
# ==============================================================================

@app.route('/')
def index():
    """메인 3탭 통합 대시보드 화면 반환"""
    if app.template_folder and os.path.exists(os.path.join(app.template_folder, 'index.html')):
        return render_template('index.html')
    return jsonify({
        "message": "My Investment Assistant Server is running.",
        "status": "ready"
    })


@app.route('/test')
def collector_test():
    """기존 1차 종목 데이터 수집기 단독 검증 전용 화면 (영구 보존)"""
    if app.template_folder and os.path.exists(os.path.join(app.template_folder, 'collector_test.html')):
        return render_template('collector_test.html')
    return jsonify({
        "message": "collector_test.html template not found.",
        "status": "error"
    }), 404


@app.route('/health', methods=['GET'])
def health():
    """서버 상태 및 API 키 설정 여부 확인 (보안상 실제 키 값은 절대 반환하지 않음)"""
    load_dotenv(override=True)
    serper_key = os.getenv('SERPER_API_KEY')
    gemini_key = os.getenv('GEMINI_API_KEY')
    dify_analysis_key = os.getenv('DIFY_ANALYSIS_API_KEY')
    dify_tech_key = os.getenv('DIFY_TECH_API_KEY')

    has_serper = bool(serper_key and serper_key != 'your_serper_api_key_here')
    has_gemini = bool(gemini_key and gemini_key != 'your_gemini_api_key_here')
    has_dify_analysis = bool(dify_analysis_key and dify_analysis_key != 'your_dify_analysis_api_key_here')
    has_dify_tech = bool(dify_tech_key and dify_tech_key != 'your_dify_tech_api_key_here')

    logger.info("[HEALTH] Server health check requested")
    return jsonify({
        "status": "ok",
        "pin_enabled": bool((os.environ.get("APP_PIN") or "").strip()),
        "api_keys_configured": {
            "serper": has_serper,
            "gemini": has_gemini,
            "dify_analysis": has_dify_analysis,
            "dify_tech": has_dify_tech
        }
    })


# ==============================================================================
# API 라우트
# ==============================================================================

@app.route('/api/collector', methods=['POST'])
@app.route('/fetch', methods=['POST'])
def fetch():
    """[기존 1차 수집기 호환] 종목명 또는 종목코드로 네이버 증권 + Serper 뉴스 수집 데이터 반환"""
    req_data = request.get_json(silent=True) or {}
    raw_code = req_data.get('code') or request.form.get('code')

    if not raw_code:
        msg = "종목명 또는 6자리 종목코드를 입력해주세요."
        logger.warning(f"[REQUEST] POST /api/collector 실패: {msg}")
        return jsonify({
            "code": "",
            "name": "",
            "snapshot": {},
            "financials": [],
            "news": [],
            "errors": [msg]
        }), 400

    code_str = resolve_stock_code(raw_code)
    logger.info(f"[REQUEST] POST /api/collector input='{raw_code}' -> resolved='{code_str}'")

    try:
        data = fetch_stock_data(code_str)
        return jsonify(data), 200
    except Exception as e:
        logger.error(f"[ERROR] POST /api/collector 처리 중 오류: {str(e)}", exc_info=True)
        return jsonify({
            "code": code_str,
            "name": "",
            "snapshot": {},
            "financials": [],
            "news": [],
            "errors": [f"서버 내부 처리 오류: {str(e)}"]
        }), 500


@app.route('/api/chat/analysis', methods=['POST'])
def chat_analysis():
    """
    [탭 1 API] 종목 심층분석 채팅
    종목명 또는 종목코드의 객관적 데이터(시세, 재무, 뉴스, KOSPI 벤치마크 지표, 관련 분야 종목)를 수집하여
    Dify 분석 챗봇에 전달하고 답변 반환
    """
    req_data = request.get_json(silent=True) or {}
    raw_code = req_data.get('code', '').strip()
    conversation_id = req_data.get('conversation_id', '')

    if not raw_code:
        return jsonify({"answer": "종목명 또는 종목코드를 입력해주세요.", "error": "종목코드 누락"}), 400

    code = resolve_stock_code(raw_code)
    query = req_data.get('query', '').strip() or f"{code} 종목의 가치평가 및 최근 실적 추이를 분석해줘."

    logger.info(f"[REQUEST] POST /api/chat/analysis input='{raw_code}' -> code={code}, conv_id='{conversation_id}'")

    try:
        if is_us_stock(code):
            stock_data = fetch_us_stock_data(code)
            query = req_data.get('query', '').strip() or f"{stock_data.get('name', code)} 종목의 최근 실적과 주가 흐름, 투자 매력을 분석해줘."
        else:
            stock_data = fetch_stock_data(code)

        benchmark_data = get_benchmark_comparison(code)
        stock_data["benchmark"] = benchmark_data

        related_stocks = get_related_stocks(raw_code, code, stock_data.get("name", ""))
        stock_data["related_stocks"] = related_stocks

        dify_res = send_chat_analysis(query, stock_data=stock_data, conversation_id=conversation_id)

        return jsonify({
            "code": code,
            "stock_data": stock_data,
            "benchmark": benchmark_data,
            "related_stocks": related_stocks,
            "answer": dify_res.get("answer"),
            "conversation_id": dify_res.get("conversation_id"),
            "error": dify_res.get("error")
        }), 200

    except Exception as e:
        logger.error(f"[ERROR] POST /api/chat/analysis 오류: {str(e)}", exc_info=True)
        return jsonify({"answer": f"분석 처리 중 오류: {str(e)}", "error": str(e)}), 500


@app.route('/api/quant/rebalance', methods=['POST'])
def quant_rebalance():
    """
    [탭 2 API] 포트폴리오 리밸런싱
    종목명 또는 종목코드 목록과 투자금을 받아 몬테카를로 시뮬레이션 기반 최적 비중 계산
    """
    req_data = request.get_json(silent=True) or {}
    raw_codes = req_data.get('codes', [])
    if isinstance(raw_codes, str):
        raw_codes = [c.strip() for c in raw_codes.replace(',', ' ').split() if c.strip()]

    codes = [resolve_stock_code(c) for c in raw_codes if resolve_stock_code(c)]
    total_investment = float(req_data.get('total_investment', 10000000.0))

    logger.info(f"[REQUEST] POST /api/quant/rebalance input={raw_codes} -> codes={codes}, amount={total_investment:,.0f}")

    try:
        result = calculate_portfolio_rebalance(codes, total_investment=total_investment)
        return jsonify(result), 200
    except Exception as e:
        logger.error(f"[ERROR] POST /api/quant/rebalance 오류: {str(e)}", exc_info=True)
        return jsonify({"errors": [f"리밸런싱 계산 오류: {str(e)}"]}), 500


@app.route('/api/quant/indicators', methods=['POST'])
def quant_indicators():
    """
    [탭 3 API - 1] 기술지표 차트 데이터 조회
    FDR 기반 주가 시계열 및 MA, RSI, MACD, 볼린저밴드, KOSPI 벤치마크, 연관 종목 반환
    """
    req_data = request.get_json(silent=True) or {}
    raw_code = req_data.get('code', '').strip()

    if not raw_code:
        return jsonify({"errors": ["종목명 또는 종목코드를 입력해주세요."]}), 400

    code = resolve_stock_code(raw_code)
    logger.info(f"[REQUEST] POST /api/quant/indicators input='{raw_code}' -> code={code}")

    try:
        result = fetch_technical_indicators(code)
        try:
            if is_us_stock(code):
                us_info = fetch_us_stock_data(code)
                result["name"] = us_info.get("name", code)
            else:
                stock_info = fetch_stock_data(code)
                result["name"] = stock_info.get("name", code)
            result["latest"]["name"] = result["name"]
            result["latest"]["code"] = code
            result["news"] = []
        except Exception:
            result["name"] = code
            result["news"] = []

        result["benchmark"] = get_benchmark_comparison(code)
        result["related_stocks"] = get_related_stocks(raw_code, code, result.get("name", ""))

        return jsonify(result), 200
    except Exception as e:
        logger.error(f"[ERROR] POST /api/quant/indicators 오류: {str(e)}", exc_info=True)
        return jsonify({"errors": [f"지표 계산 오류: {str(e)}"]}), 500


@app.route('/api/search/suggest', methods=['GET'])
def search_suggest():
    """
    검색창 실시간 타이핑 시 연관 분야/계열사 종목 추천 목록 반환 (자동완성)
    """
    q = request.args.get('q', '').strip()
    if not q:
        return jsonify({"group_label": "", "items": []}), 200
    res = get_related_stocks(q, "", q)
    return jsonify(res), 200


@app.route('/api/chat/tech', methods=['POST'])
def chat_tech():
    """
    [탭 3 API - 2] 기술지표 설명 전용 Dify 챗봇 대화
    FDR로 계산된 객관적 최신 지표 수치를 히든 주입하여 Dify 지표해석기 호출
    """
    req_data = request.get_json(silent=True) or {}
    raw_code = req_data.get('code', '').strip()
    code = resolve_stock_code(raw_code) if raw_code else ""
    query = _extract_question(req_data)
    conversation_id = req_data.get('conversation_id', '')

    if not query:
        return jsonify({"answer": "질문 내용을 입력해주세요.", "error": "질문 누락"}), 400

    logger.info(f"[REQUEST] POST /api/chat/tech input='{raw_code}' -> code={code}, conv_id='{conversation_id}'")

    try:
        indicator_data = None
        if code:
            ind_res = fetch_technical_indicators(code)
            indicator_data = ind_res.get("latest", {})
            try:
                stock_info = fetch_stock_data(code)
                indicator_data["name"] = stock_info.get("name", code)
                indicator_data["code"] = code
            except Exception:
                indicator_data["name"] = code
                indicator_data["code"] = code

        dify_res = send_chat_tech(query, indicator_data=indicator_data, conversation_id=conversation_id)

        return jsonify({
            "answer": dify_res.get("answer"),
            "conversation_id": dify_res.get("conversation_id"),
            "error": dify_res.get("error")
        }), 200

    except Exception as e:
        logger.error(f"[ERROR] POST /api/chat/tech 오류: {str(e)}", exc_info=True)
        return jsonify({"answer": f"지표 해설 중 오류: {str(e)}", "error": str(e)}), 500


@app.route('/api/leverage/overview', methods=['GET'])
def leverage_overview():
    """[탭 4 API - 1] 거시 코스피·신용잔고 추이 및 주요 6개 종목 실시간 레버리지 데이터 반환"""
    try:
        macro = get_macro_leverage_data()
        stocks = get_featured_leverage_stocks()
        return jsonify({"macro": macro, "stocks": stocks}), 200
    except Exception as e:
        logger.error(f"[ERROR] GET /api/leverage/overview 오류: {str(e)}", exc_info=True)
        return jsonify({"errors": [f"레버리지 대시보드 데이터 수집 오류: {str(e)}"]}), 500


@app.route('/api/leverage/stock', methods=['POST'])
def leverage_stock():
    """[탭 4 API - 2] 임의 종목 검색 시 실시간 시세·변동성·MDD·위험등급 반환"""
    req_data = request.get_json(silent=True) or {}
    raw_code = req_data.get('code', '').strip()
    if not raw_code:
        return jsonify({"error": "종목명 또는 종목코드를 입력해주세요."}), 400

    try:
        data = analyze_stock_leverage(raw_code)
        return jsonify(data), 200
    except Exception as e:
        logger.error(f"[ERROR] POST /api/leverage/stock 오류: {str(e)}", exc_info=True)
        return jsonify({"error": f"종목 레버리지 분석 오류: {str(e)}"}), 500


@app.route('/api/leverage/qa', methods=['POST'])
def leverage_qa():
    """[탭 4 API - 3] 실시간 종목 데이터 + 시뮬레이터 설정 기반 빚투 Q&A 응답"""
    req_data = request.get_json(silent=True) or {}
    raw_code = (req_data.get('code') or '').strip() or '005930'
    query = _extract_question(req_data)
    sim_params = req_data.get('sim') or req_data.get('sim_params') or {}
    conversation_id = req_data.get('conversation_id', '')

    if not query:
        return jsonify({"error": "질문 내용을 입력해주세요."}), 400

    try:
        res = answer_leverage_qa(raw_code, query, sim_params=sim_params, conversation_id=conversation_id)
        return jsonify(res), 200
    except Exception as e:
        logger.error(f"[ERROR] POST /api/leverage/qa 오류: {str(e)}", exc_info=True)
        return jsonify({"error": f"Q&A 처리 오류: {str(e)}"}), 500


@app.route('/api/leverage/deposit-qa', methods=['POST'])
@app.route('/ask', methods=['POST'])
def leverage_deposit_qa():
    """[탭 5 API] 예금 vs 5대 자산 레버리지 시뮬레이터 Q&A"""
    req_data = request.get_json(silent=True) or {}
    question = _extract_question(req_data)
    conversation_id = req_data.get('conversation_id', '')
    if not question:
        return jsonify({"error": "질문 내용을 입력해주세요."}), 400

    try:
        res = answer_deposit_vs_leverage_qa(
            question=question,
            asset_name=req_data.get('asset_name') or '국내외 주식',
            asset_ret=float(req_data.get('asset_ret', 8.5)),
            asset_mdd=float(req_data.get('asset_mdd', -35.0)),
            equity=float(req_data.get('equity', 1000.0)),
            lev_pct=float(req_data.get('lev_pct', 50.0)),
            loan_rate=float(req_data.get('loan_rate', 6.5)),
            dep_rate=float(req_data.get('dep_rate', 3.1)),
            conversation_id=conversation_id,
        )
        return jsonify(res), 200
    except Exception as e:
        logger.error(f"[ERROR] POST /api/leverage/deposit-qa 오류: {str(e)}", exc_info=True)
        return jsonify({"error": f"진단 처리 오류: {str(e)}"}), 500


@app.route('/api/leverage/bok-rates', methods=['GET'])
def leverage_bok_rates():
    """[탭 5 API] 한국은행 ECOS Open API + CSV 기반 기준·예금·가계대출 금리 추이 반환"""
    try:
        return jsonify(get_bok_interest_rates()), 200
    except Exception as e:
        logger.error(f"[ERROR] GET /api/leverage/bok-rates 오류: {str(e)}", exc_info=True)
        return jsonify({"error": f"금리 데이터 로드 오류: {str(e)}"}), 500


@app.route('/api/leverage/assets', methods=['GET'])
def leverage_assets():
    """[탭 5 API] FinanceDataReader 기반 7개 주요 자산 최근 5년 CAGR·MDD 실측치 반환"""
    try:
        return jsonify(get_asset_5y_benchmarks()), 200
    except Exception as e:
        logger.error(f"[ERROR] GET /api/leverage/assets 오류: {str(e)}", exc_info=True)
        return jsonify({"error": f"자산 데이터 로드 오류: {str(e)}"}), 500


@app.route('/api/leverage/analytics-summary', methods=['GET'])
def leverage_analytics_summary():
    """[전체 가이드] 원자료 메타데이터 · 통계 분석 요약 · 발견/한계 반환"""
    try:
        return jsonify(get_project_analytics_summary()), 200
    except Exception as e:
        logger.error(f"[ERROR] GET /api/leverage/analytics-summary 오류: {str(e)}", exc_info=True)
        return jsonify({"error": f"통계 요약 로드 오류: {str(e)}"}), 500


@app.route('/api/leverage/category-qa', methods=['POST'])
def leverage_category_qa():
    """[유형별 가이드 API] 4대 빚투 유형(주식·부동산·코인·기타) 초보자 Q&A"""
    req_data = request.get_json(silent=True) or {}
    question = _extract_question(req_data)
    if not question:
        return jsonify({"error": "질문 내용을 입력해주세요."}), 400
    try:
        res = answer_category_qa(
            question=question,
            category=req_data.get('category') or 'stock',
            subtype=req_data.get('subtype') or '신용융자',
            sim_summary=req_data.get('sim_summary') or '',
            conversation_id=req_data.get('conversation_id', ''),
        )
        return jsonify(res), 200
    except Exception as e:
        logger.error(f"[ERROR] POST /api/leverage/category-qa 오류: {str(e)}", exc_info=True)
        return jsonify({"error": f"유형별 Q&A 오류: {str(e)}"}), 500


if __name__ == '__main__':
    debug_mode = os.getenv('FLASK_DEBUG', 'true').lower() == 'true'
    logger.info("Starting Flask server on http://127.0.0.1:5000")
    app.run(host='127.0.0.1', port=5000, debug=debug_mode)
