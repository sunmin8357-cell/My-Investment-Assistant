/**
 * [탭 1] 4대 '빚을 내서 하는 투자' 종류별 가이드 · 시각화 · 시뮬레이터 · 초보자 Q&A · 용어 툴팁
 */

(function () {
  // 1. 초보자용 금융/투자 용어 툴팁 사전
  const GLOSSARY = {
    "신용융자": "증권사에 내 돈(증거금)을 담보로 맡기고 나머지 돈을 빌려 주식을 사는 방식입니다. 주가가 떨어지면 강제 매도(반대매매)를 당할 수 있습니다.",
    "증거금": "외상(대출)으로 투자할 때 내 계좌에 최소한으로 깔아두어야 하는 내 돈(보증금)입니다.",
    "반대매매": "빌린 돈 대비 주식 가치가 일정 기준(보통 140%) 밑으로 떨어질 때, 증권사가 투자자 동의 없이 주식을 시장가로 강제 처분해 빚을 회수하는 절차입니다.",
    "담보유지비율": "대출금 대비 내 계좌 총평가액이 유지해야 하는 최소 비율(통상 140%)입니다. 이 비율 아래로 내려가면 반대매매 경고가 뜹니다.",
    "마이너스통장": "은행에서 한도를 정해두고 필요할 때 꺼내 쓰는 신용대출입니다. 주가 하락만으로 반대매매가 뜨진 않지만, 매달 이자가 나가고 원금 빚은 그대로 남습니다.",
    "레버리지 ETF": "기초 지수의 '일간' 등락률을 2배·3배로 따라가도록 설계된 펀드 상품입니다. 오를 땐 빠르지만 횡보·하락장에서는 손실이 커집니다.",
    "음의 복리": "지수가 오르내리며 제자리로 돌아와도, 레버리지 ETF는 일간 배수 구조 때문에 원금이 야금야금 줄어드는 '변동성 끌림' 현상입니다.",
    "주담대": "주택담보대출의 줄임말로, 집을 담보로 은행에서 장기간 돈을 빌려 집을 사는 대출입니다.",
    "LTV": "주택담보인정비율(Loan To Value)로, 집값 대비 최대 몇 %까지 대출을 받을 수 있는지 나타냅니다.",
    "DSR": "총부채원리금상환비율(Debt Service Ratio)로, 내 연 소득 대비 모든 대출의 연간 원금+이자 상환액 비율입니다.",
    "갭투자": "집값(매매가)에서 세입자 전세보증금(전세가)을 뺀 차액(갭)만 내 돈으로 넣고 집을 사는 투자 방식입니다.",
    "역전세": "새 세입자를 구할 때 전세 시세가 예전보다 떨어져, 기존 세입자에게 돌려줄 보증금이 모자라는 위험한 상황입니다.",
    "마진 거래": "거래소에 증거금을 맡기고 그 몇 배에 달하는 금액을 빌려 코인 등 자산의 상승·하락에 베팅하는 고위험 거래입니다.",
    "강제 청산": "가격이 내 예상과 반대로 움직여 손실이 증거금 수준에 달하면, 거래소가 포지션을 강제 종료해 내 원금이 0원이 되는 현상입니다.",
    "MDD": "최대낙폭(Maximum Drawdown)으로, 특정 기간 중 최고점 대비 최저점까지 최대 몇 %까지 폭락했는지를 보여주는 위험 지표입니다.",
    "CAGR": "연평균 복리 수익률(Compound Annual Growth Rate)로, 여러 해 동안의 수익률을 매년 똑같이 복리로 환산한 연평균 성장률입니다.",
    "이자보상배율": "기업이 영업으로 번 돈(영업이익)으로 대출 이자를 몇 번 갚을 수 있는지 보여주는 지표입니다. 1배 미만이면 번 돈으로 이자도 못 냅니다.",
    "역마진": "투자로 얻은 수익률보다 빌린 돈의 대출 이자율이 더 높아, 투자를 할수록 오히려 손해가 나는 상태입니다.",
    "손익분기 수익률": "예금을 들었을 때 받을 이자와 대출 이자 비용을 모두 합친 것보다 더 많이 벌기 위해 필요한 최소 투자 수익률입니다.",
    "레버리지": "내 돈에 빌린 돈을 더해 투자 규모를 키우는 지렛대 효과입니다. 오를 땐 수익이 커지지만, 떨어질 땐 손실도 배로 커집니다.",
    "자기자본": "빌린 돈이 아니라 순수하게 내가 가진 내 돈(원금)입니다.",
    "담보비율": "빌린 돈 대비 내 계좌 주식 가치가 얼마나 되는지 보여주는 안전 비율입니다. 보통 140% 아래로 내려가면 강제 매도됩니다.",
    "마통": "마이너스통장의 줄임말로, 은행에서 한도를 정해두고 필요할 때 꺼내 쓰는 신용대출입니다.",
    "전세퇴거대출": "세입자가 나갈 때 집주인이 전세보증금을 돌려주기 위해 받는 대출입니다.",
    "선물 레버리지": "미래 가격을 예측해 내 돈의 몇 배(2배~20배 등)로 크게 베팅하는 고위험 거래입니다.",
    "리츠": "여러 사람의 돈을 모아 부동산에 투자하고 임대료 수익을 나눠주는 상품(REITs)입니다.",
    "국고채": "대한민국 정부가 돈을 빌리기 위해 발행하는 비교적 안전한 채권입니다.",
    "변동성 끌림": "지수가 오르락내리락할 때 레버리지 상품의 수익률이 원래 지수보다 더 깎여 나가는 현상입니다.",
    "원리금": "빌린 돈의 원금과 이자를 합친 금액입니다.",
    "깡통주택": "집값이 떨어져 집을 팔아도 대출금이나 전세보증금을 다 갚지 못하는 위험한 상태입니다.",
    "파생상품": "주식·지수·원자재 같은 기초 자산의 가격 움직임에 따라 가치가 결정되도록 만든 금융 상품(선물·옵션·레버리지 등)입니다. 적은 돈으로 큰 거래를 할 수 있어 위험도 큽니다.",
    "신용대출": "집이나 주식 같은 담보 없이 내 신용(직장·소득·신용점수)만 믿고 은행에서 빌리는 대출입니다.",
    "기준금리": "한국은행이 시중 금리의 기준점으로 정하는 대표 금리입니다. 기준금리가 오르면 은행 대출 금리와 예금 금리도 함께 오릅니다.",
    "가계대출": "개인이 집을 사거나 생활·투자 자금으로 쓰기 위해 은행 등 금융기관에서 빌리는 대출입니다.",
    "정기예금": "은행에 일정 기간 돈을 맡기고 약속된 이자를 받는, 원금 손실 위험이 거의 없는 안전한 상품입니다.",
    "기대수익률": "과거 데이터나 시장 상황을 바탕으로 앞으로 얻을 수 있을 것으로 예상되는 평균 수익률입니다.",
    "유지증거금": "레버리지 거래 포지션을 강제 청산당하지 않고 계속 유지하기 위해 계좌에 최소한으로 남아 있어야 하는 돈입니다.",
    "현물": "돈을 빌리거나 레버리지를 쓰지 않고, 내 돈 그대로 실제 주식이나 코인을 직접 사고파는 거래입니다.",
    "차입": "이자를 주기로 약속하고 남(은행·증권사 등)의 돈을 빌려오는 것입니다.",
    "전세가율": "집값(매매가) 대비 전세보증금이 차지하는 비율입니다. 전세가율이 높을수록 집값이 조금만 떨어져도 역전세 위험이 큽니다.",
    "순자산": "총자산(보유한 주식·집 등)에서 빌린 돈(대출금·전세보증금)을 뺀 진짜 내 몫입니다.",
    "변동성": "가격이 짧은 기간 동안 얼마나 크게 위아래로 출렁이는지를 나타내는 위험 지표입니다."
  };

  window.GLOSSARY_TERMS = GLOSSARY;

  function initGlossaryTooltips() {
    let tooltip = document.getElementById("global-term-tooltip");
    if (!tooltip) {
      tooltip = document.createElement("div");
      tooltip.id = "global-term-tooltip";
      tooltip.className = "term-tooltip-popup";
      tooltip.setAttribute("role", "tooltip");
      tooltip.style.display = "none";
      document.body.appendChild(tooltip);
    }

    function showTooltip(target) {
      const why = target.getAttribute("data-why");
      if (why) {
        tooltip.innerHTML = `<div class="term-tooltip-title">💡 왜 이 정보가 필요한가요?</div><div class="term-tooltip-body">${why}</div>`;
      } else {
        const term = target.getAttribute("data-term") || target.textContent.trim();
        const desc = GLOSSARY[term];
        if (!desc) return;
        tooltip.innerHTML = `<div class="term-tooltip-title">📖 ${term}</div><div class="term-tooltip-body">${desc}</div>`;
      }
      tooltip.style.display = "block";

      const rect = target.getBoundingClientRect();
      const tipRect = tooltip.getBoundingClientRect();
      let left = rect.left + rect.width / 2 - tipRect.width / 2;
      left = Math.max(12, Math.min(left, window.innerWidth - tipRect.width - 12));
      let top = rect.top - tipRect.height - 10;
      if (top < 12) {
        top = rect.bottom + 10;
      }
      tooltip.style.left = `${left + window.scrollX}px`;
      tooltip.style.top = `${top + window.scrollY}px`;
    }

    function hideTooltip() {
      tooltip.style.display = "none";
    }

    document.addEventListener("mouseover", (e) => {
      const tip = e.target.closest(".term-tip, [data-why]");
      if (tip) showTooltip(tip);
    });
    document.addEventListener("mouseout", (e) => {
      const tip = e.target.closest(".term-tip, [data-why]");
      if (tip) hideTooltip();
    });
    document.addEventListener("focusin", (e) => {
      const tip = e.target.closest(".term-tip, [data-why]");
      if (tip) showTooltip(tip);
    });
    document.addEventListener("focusout", (e) => {
      const tip = e.target.closest(".term-tip, [data-why]");
      if (tip) hideTooltip();
    });
  }

  // Q&A 말풍선 등 동적 텍스트 내 용어를 자동으로 툴팁 태그로 감싸기
  window.highlightGlossaryTerms = function (container) {
    if (!container) return;
    const terms = Object.keys(GLOSSARY).sort((a, b) => b.length - a.length);
    const regex = new RegExp(`(${terms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`, "g");
    const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT, null);
    const nodes = [];
    let node;
    while ((node = walker.nextNode())) {
      const p = node.parentElement;
      if (
        p &&
        !p.closest(".term-tip, option, script, style, textarea, input, .term-tooltip-popup") &&
        regex.test(node.nodeValue)
      ) {
        nodes.push(node);
      }
      regex.lastIndex = 0;
    }
    nodes.forEach((textNode) => {
      const frag = document.createDocumentFragment();
      const parts = textNode.nodeValue.split(regex);
      parts.forEach((part) => {
        if (GLOSSARY[part]) {
          const span = document.createElement("span");
          span.className = "term-tip";
          span.setAttribute("data-term", part);
          span.setAttribute("tabindex", "0");
          span.textContent = part;
          frag.appendChild(span);
        } else if (part) {
          frag.appendChild(document.createTextNode(part));
        }
      });
      textNode.parentNode.replaceChild(frag, textNode);
    });
  };

  // 2. 4대 빚투 카테고리 정의
  const CATEGORIES = {
    stock: {
      key: "stock",
      badge: "1. 주식 투자 (가장 흔한 '빚투')",
      title: "📈 주식 투자 — 신용융자 · 마이너스통장 · 레버리지 ETF",
      subtypes: [
        {
          id: "margin_loan",
          name: "신용융자",
          tag: "반대매매 주의",
          easyDesc: "증권사에서 내 돈(증거금)을 깔고 나머지 돈을 빌려 주식을 사는 방식입니다.",
          pros: "적은 내 돈으로 상승장에서 수익을 2배 안팎으로 키울 수 있습니다.",
          risk: "계좌 담보유지비율(보통 140%) 밑으로 떨어지면 주식을 강제로 파는 반대매매가 발생합니다.",
          check: "보증금률 45% 기준, 주가가 약 -30% 하락하면 강제 청산 구간에 진입합니다."
        },
        {
          id: "credit_line",
          name: "신용대출·마이너스통장",
          tag: "월 이자 누적",
          easyDesc: "은행에서 일반 신용대출이나 마이너스통장으로 돈을 빼서 주식 계좌에 넣는 방식입니다.",
          pros: "주가 하락만으로 증권사처럼 당장 반대매매가 뜨지는 않습니다.",
          risk: "매달 이자가 꼬박꼬박 나가고, 주식이 반 토막 나도 빌린 빚 원금은 그대로 남습니다.",
          check: "연 5.45%~7%대 대출 이자를 상회하는 수익을 내지 못하면 역마진이 발생합니다."
        },
        {
          id: "lev_etf",
          name: "레버리지 ETF·파생상품",
          tag: "음의 복리 주의",
          easyDesc: "지수나 종목의 '일간' 등락률을 2배·3배 따라가도록 설계된 상품에 투자합니다.",
          pros: "별도 대출 심사 없이 계좌에서 바로 2배·3배 레버리지 효과를 낼 수 있습니다.",
          risk: "횡보장에서 오르락내리락하면 일간 복리 구조(음의 복리)로 원금이 서서히 깎입니다.",
          check: "기초지수가 +10% 후 -9.1%로 제자리에 와도, 2배 ETF는 원금 손실이 누적됩니다."
        }
      ],
      quickQuestions: [
        "신용융자랑 마이너스통장 중 초보자에게 뭐가 더 위험해?",
        "레버리지 ETF는 오래 들고 있으면 왜 손해 볼 수 있어?",
        "반대매매는 정확히 언제 어떻게 일어나나요?"
      ]
    },
    real_estate: {
      key: "real_estate",
      badge: "2. 부동산 투자 (대출·전세 레버리지)",
      title: "🏠 부동산 투자 — 주담대 · 전세퇴거대출 · 갭투자",
      subtypes: [
        {
          id: "mortgage",
          name: "주택담보대출(주담대)·구입자금",
          tag: "원리금·DSR 압박",
          easyDesc: "집값의 일부만 내 돈으로 내고 나머지는 은행 대출(LTV 한도 내)을 받아 집을 삽니다.",
          pros: "집값이 오르면 내 돈 대비 수익률이 커지고 실거주와 병행할 수 있습니다.",
          risk: "금리가 오르거나 집값이 떨어지면 매달 내는 원리금 상환 부담(DSR)이 커집니다.",
          check: "금리가 3.5%에서 5.5%로 2%p만 올라도 3억 대출 기준 월 이자가 약 50만 원 늘어납니다."
        },
        {
          id: "gap_invest",
          name: "갭투자 (전세 끼고 사기)",
          tag: "역전세 위험",
          easyDesc: "매매가와 전세가 차이(갭)만 내 돈으로 넣고 세입자 보증금을 레버리지로 활용합니다.",
          pros: "대출 이자 없이 소액 자기자본으로 큰 자산 가격 상승분을 노릴 수 있습니다.",
          risk: "전세가가 빠지거나(역전세) 새 세입자를 못 구하면 보증금 반환 자금 압박이 생깁니다.",
          check: "전세가율 75% 집에서 전세가가 15%만 하락해도 내 투자금의 절반 이상이 묶이거나 추가 현금이 필요합니다."
        }
      ],
      quickQuestions: [
        "갭투자에서 역전세가 나면 집주인은 어떻게 되나요?",
        "금리가 오르면 주담대 월 이자가 얼마나 늘어나나요?",
        "주담대 받을 때 LTV와 DSR이 쉽게 무슨 뜻인가요?"
      ]
    },
    coin: {
      key: "coin",
      badge: "3. 코인(가상자산) 투자 (초고위험)",
      title: "🪙 코인(가상자산) — 마진 거래 · 선물 레버리지",
      subtypes: [
        {
          id: "coin_futures",
          name: "마진 거래·선물 레버리지",
          tag: "단시간 강제 청산",
          easyDesc: "거래소에 증거금을 걸고 2배~20배 이상의 레버리지로 가격 방향에 베팅합니다.",
          pros: "상승(롱)뿐 아니라 하락(숏) 방향에도 배팅할 수 있고 소액으로 큰 포지션을 잡습니다.",
          risk: "24시간 변동성이 극심해 짧은 시간에도 증거금 전액이 강제 청산될 위험이 매우 큽니다.",
          check: "비트코인 5년 실측 MDD는 -70%대입니다. 10배 레버리지는 약 -9%만 움직여도 청산됩니다."
        }
      ],
      quickQuestions: [
        "코인 10배 레버리지는 가격이 몇 % 떨어지면 청산되나요?",
        "주식 신용융자보다 코인 선물 거래가 훨씬 위험한 이유가 뭔가요?",
        "강제 청산이 되면 빚이 남나요, 원금만 날아가나요?"
      ]
    },
    other: {
      key: "other",
      badge: "4. 기타 자산 투자 (금·원자재·해외주식·채권)",
      title: "🌐 기타 자산 — 금 · 해외주식 · 리츠 · 국고채 레버리지",
      subtypes: [
        {
          id: "other_assets",
          name: "금·원자재·해외주식·펀드",
          tag: "금리 vs 자산수익",
          easyDesc: "비교적 안정적이거나 글로벌한 자산에도 대출이나 레버리지 비율을 높여 투자할 수 있습니다.",
          pros: "금·국고채·미국 S&P500 등은 개별 주식이나 코인보다 MDD가 상대적으로 낮습니다.",
          risk: "빌린 돈의 금리(연 5.45% 이상)보다 자산 수익률이 낮으면 역마진이 발생하며 환율 변동도 겹칩니다.",
          check: "FinanceDataReader 5년 실측 CAGR과 MDD를 대출 금리와 직접 비교해 보고 결정하세요."
        }
      ],
      quickQuestions: [
        "금이나 미국 S&P500은 안전하다는데 대출받아 투자해도 될까요?",
        "대출 금리보다 수익률이 낮으면 어떤 일이 벌어지나요?",
        "과거 5년 동안 MDD가 가장 작았던 자산은 무엇인가요?"
      ]
    }
  };

  document.addEventListener("DOMContentLoaded", () => {
    initGlossaryTooltips();

    const catButtons = document.querySelectorAll(".guide-cat-btn");
    if (!catButtons.length) return;

    let activeCat = "stock";
    let activeSubtypeIdx = 0;
    let guideChart = null;
    let fdrAssetsCache = [];
    let bokRatesCache = { base_rate: 3.25, deposit_rate: 3.60, loan_rate: 5.45 };
    let guideConversationId = "";
    const CAT_LABELS = {
      stock: "01 · 주식 투자",
      real_estate: "02 · 부동산 투자",
      coin: "03 · 코인 투자",
      other: "04 · 기타 자산 투자"
    };
    const chatHistoryByCat = {
      stock: [],
      real_estate: [],
      coin: [],
      other: []
    };

    const subtypeWrap = document.getElementById("guide-subtype-pills");
    const explainTitle = document.getElementById("guide-explain-title");
    const explainDesc = document.getElementById("guide-explain-desc");
    const explainPros = document.getElementById("guide-explain-pros");
    const explainRisk = document.getElementById("guide-explain-risk");
    const explainCheck = document.getElementById("guide-explain-check");
    const simControls = document.getElementById("guide-sim-controls");
    const simResultCards = document.getElementById("guide-sim-results");
    const simAlertBox = document.getElementById("guide-sim-alert");
    const simExplainBox = document.getElementById("guide-sim-explain");

    const quickBtnsWrap = document.getElementById("guide-quick-questions");
    const qaPanel = document.getElementById("guide-qa-panel");
    const newChatBtn = document.getElementById("guide-new-chat-btn");
    const historyToggleBtn = document.getElementById("guide-history-toggle");
    const historyPopover = document.getElementById("guide-history-popover");
    const expandChatBtn = document.getElementById("guide-expand-chat-btn");
    const expandChatLabel = document.getElementById("guide-expand-chat-label");
    const historySessionList = document.getElementById("guide-history-session-list");
    const historyMoreBtn = document.getElementById("guide-history-more-btn");
    const historyClearBtn = document.getElementById("guide-qa-history-clear");
    const chatBox = document.getElementById("guide-chat-messages");
    const chatForm = document.getElementById("guide-chat-form");
    const chatInput = document.getElementById("guide-chat-input");
    const SESSIONS_KEY = "leverage_lab_sessions_v1";
    let showAllSessions = false;
    let currentSessionIdByCat = { stock: null, real_estate: null, coin: null, other: null };
    let modalBackdrop = null;

    function loadSessions() {
      try {
        const raw = localStorage.getItem(SESSIONS_KEY);
        return raw ? JSON.parse(raw) : [];
      } catch (_) {
        return [];
      }
    }

    function saveSessions(list) {
      try {
        localStorage.setItem(SESSIONS_KEY, JSON.stringify(list.slice(0, 30)));
      } catch (_) {}
    }

    function appendFollowUps(bubbleEl, followUps) {
      if (!Array.isArray(followUps) || !followUps.length) return;
      const fuWrap = document.createElement("div");
      fuWrap.className = "qa-followup-wrap";
      fuWrap.innerHTML = `<div class="qa-followup-title">💡 이어서 이런 것도 궁금할 수 있어요</div>`;
      const btnRow = document.createElement("div");
      btnRow.className = "qa-followup-btns";
      followUps.forEach((fq) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "qa-followup-btn";
        b.textContent = fq;
        b.addEventListener("click", () => {
          if (fq.includes("상황(시드·성향)을 말하고")) {
            chatInput.value = "직장인이고 시드 1,000만 원 있는데, 원금 크게 안 잃으면서 투자할 방법 추천해줘";
            chatInput.focus();
            return;
          }
          chatInput.value = fq;
          chatForm.dispatchEvent(new Event("submit"));
        });
        btnRow.appendChild(b);
      });
      fuWrap.appendChild(btnRow);
      bubbleEl.appendChild(fuWrap);
    }

    function renderSessionList() {
      if (!historySessionList) return;
      const sessions = loadSessions();
      if (!sessions.length) {
        historySessionList.innerHTML = `<div class="qa-pop-empty">아직 나눈 대화가 없습니다.</div>`;
        if (historyMoreBtn) historyMoreBtn.style.display = "none";
        if (historyClearBtn) historyClearBtn.style.display = "none";
        return;
      }

      const visibleCount = showAllSessions ? sessions.length : 5;
      const sliced = sessions.slice(0, visibleCount);
      const currId = currentSessionIdByCat[activeCat];

      historySessionList.innerHTML = sliced
        .map(
          (s) => `
          <button type="button" class="qa-pop-item ${s.id === currId ? "active" : ""}" data-sid="${s.id}" title="${s.title}">
            <span class="qa-pop-item-icon">≡</span>
            <span class="qa-pop-item-title">${s.title}</span>
            <span class="qa-pop-item-cat">${(CAT_LABELS[s.category] || "").replace(/^\d+\s*·\s*/, "")}</span>
          </button>`
        )
        .join("");

      if (historyMoreBtn) {
        historyMoreBtn.style.display = sessions.length > 5 ? "flex" : "none";
        historyMoreBtn.querySelector("span").textContent = showAllSessions ? "··· 접기" : `··· 채팅 더보기 (${sessions.length - 5})`;
      }
      if (historyClearBtn) historyClearBtn.style.display = "inline-block";

      historySessionList.querySelectorAll(".qa-pop-item").forEach((btn) => {
        btn.addEventListener("click", () => {
          const sid = btn.getAttribute("data-sid");
          const sess = loadSessions().find((x) => x.id === sid);
          if (!sess) return;
          if (historyPopover) historyPopover.style.display = "none";

          if (sess.category && sess.category !== activeCat) {
            const targetBtn = document.querySelector(`.guide-cat-btn[data-cat="${sess.category}"]`);
            if (targetBtn) targetBtn.click();
          }

          currentSessionIdByCat[sess.category] = sess.id;
          chatHistoryByCat[sess.category] = [];
          chatBox.innerHTML = "";

          (sess.messages || []).forEach((m) => {
            if (m.sender === "user") {
              const u = document.createElement("div");
              u.className = "chat-bubble user-bubble";
              u.textContent = m.text;
              chatBox.appendChild(u);
              chatHistoryByCat[sess.category].push(u);
            } else {
              const a = document.createElement("div");
              a.className = "chat-bubble ai-bubble markdown-body";
              a.innerHTML = typeof marked !== "undefined" && marked.parse ? marked.parse(m.text || "") : m.text || "";
              window.highlightGlossaryTerms(a);
              if (m.chartType) appendInlineQaChart(a, m.chartType);
              appendFollowUps(a, m.followUps);
              chatBox.appendChild(a);
              chatHistoryByCat[sess.category].push(a);
            }
          });
          chatBox.scrollTop = chatBox.scrollHeight;
          renderSessionList();
        });
      });
    }

    function recordSessionTurn(category, question, aiData) {
      const sessions = loadSessions();
      let sid = currentSessionIdByCat[category];
      let sess = sid ? sessions.find((s) => s.id === sid) : null;

      if (!sess) {
        sid = `s_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`;
        currentSessionIdByCat[category] = sid;
        sess = {
          id: sid,
          category,
          title: question.length > 26 ? question.slice(0, 26) + "…" : question,
          updatedAt: Date.now(),
          messages: []
        };
        sessions.unshift(sess);
      } else {
        sess.updatedAt = Date.now();
        const idx = sessions.indexOf(sess);
        if (idx > 0) {
          sessions.splice(idx, 1);
          sessions.unshift(sess);
        }
      }

      sess.messages.push({ sender: "user", text: question });
      sess.messages.push({
        sender: "ai",
        text: aiData.answer || "",
        chartType: aiData.chart_type || null,
        followUps: aiData.follow_ups || []
      });
      saveSessions(sessions);
      renderSessionList();
    }

    function toggleExpandChat(forceState) {
      if (!qaPanel) return;
      const next = typeof forceState === "boolean" ? forceState : !qaPanel.classList.contains("qa-expanded-modal");
      if (next) {
        qaPanel.classList.add("qa-expanded-modal");
        if (!modalBackdrop) {
          modalBackdrop = document.createElement("div");
          modalBackdrop.className = "qa-modal-backdrop";
          modalBackdrop.addEventListener("click", () => toggleExpandChat(false));
          document.body.appendChild(modalBackdrop);
        }
        if (expandChatLabel) expandChatLabel.textContent = "기본 크기로 닫기";
      } else {
        qaPanel.classList.remove("qa-expanded-modal");
        if (modalBackdrop) {
          modalBackdrop.remove();
          modalBackdrop = null;
        }
        if (expandChatLabel) expandChatLabel.textContent = "채팅 크게 보기";
      }
      if (historyPopover) historyPopover.style.display = "none";
    }

    if (historyToggleBtn && historyPopover) {
      historyToggleBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        const isOpen = historyPopover.style.display === "block";
        if (!isOpen) renderSessionList();
        historyPopover.style.display = isOpen ? "none" : "block";
      });
      document.addEventListener("click", (e) => {
        if (historyPopover.style.display === "block" && !historyPopover.contains(e.target) && e.target !== historyToggleBtn) {
          historyPopover.style.display = "none";
        }
      });
    }

    if (expandChatBtn) {
      expandChatBtn.addEventListener("click", () => toggleExpandChat());
    }

    if (newChatBtn) {
      newChatBtn.addEventListener("click", () => {
        currentSessionIdByCat[activeCat] = null;
        chatHistoryByCat[activeCat] = [];
        renderChatForCategory();
        if (historyPopover) historyPopover.style.display = "none";
      });
    }

    if (historyMoreBtn) {
      historyMoreBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        showAllSessions = !showAllSessions;
        renderSessionList();
      });
    }

    if (historyClearBtn) {
      historyClearBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        saveSessions([]);
        currentSessionIdByCat = { stock: null, real_estate: null, coin: null, other: null };
        renderSessionList();
      });
    }
    renderSessionList();

    // 초기 원자료 통계 요약 및 FDR 자산 벤치마크 로드
    loadAnalyticsSummary();
    loadFdrBenchmarks();

    function loadAnalyticsSummary() {
      fetch("/api/leverage/analytics-summary")
        .then((r) => r.json())
        .then((data) => {
          if (data.problem_statement) {
            const probEl = document.getElementById("guide-problem-statement");
            if (probEl) probEl.textContent = data.problem_statement;
          }
          if (data.stats) {
            bokRatesCache = data.stats;
            const s1 = document.getElementById("stat-bok-latest");
            const s2 = document.getElementById("stat-hurdle-2x");
            const s3 = document.getElementById("stat-spread");
            const verif = document.getElementById("stat-raw-verification");
            const finding = document.getElementById("stat-finding-text");
            const limit = document.getElementById("stat-limitation-text");
            if (s1) s1.textContent = `${data.stats.base_rate.toFixed(2)}% / ${data.stats.loan_rate.toFixed(2)}%`;
            if (s2) s2.textContent = `연 +${data.stats.hurdle_2x_bank.toFixed(2)}%`;
            if (s3) s3.textContent = `${data.stats.rate_spread_pp.toFixed(2)}%p`;
            if (verif) verif.textContent = data.stats.raw_verification;
            if (finding) finding.textContent = data.stats.finding;
            if (limit) limit.textContent = data.stats.limitation;
          }
          if (Array.isArray(data.raw_sources)) {
            const tbody = document.getElementById("global-sources-tbody");
            if (tbody) {
              tbody.innerHTML = data.raw_sources
                .map(
                  (src) => `
                  <tr>
                    <td><strong>${src.name}</strong></td>
                    <td>${src.period}</td>
                    <td>${src.unit}</td>
                    <td>${src.denominator}</td>
                    <td>${src.missing_handling}</td>
                  </tr>`
                )
                .join("");
            }
          }
        })
        .catch((err) => console.warn("[GUIDE] 통계 요약 로드 실패:", err));
    }

    function loadFdrBenchmarks() {
      fetch("/api/leverage/assets")
        .then((r) => r.json())
        .then((data) => {
          if (Array.isArray(data.assets)) {
            fdrAssetsCache = data.assets.filter((a) => a.cagr !== null && a.mdd !== null);
            if (activeCat === "other") {
              renderSimulator();
            }
          }
        })
        .catch((err) => console.warn("[GUIDE] FDR 7대 자산 로드 실패:", err));
    }

    // 카테고리 버튼 클릭
    catButtons.forEach((btn) => {
      btn.addEventListener("click", () => {
        catButtons.forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        activeCat = btn.getAttribute("data-cat");
        activeSubtypeIdx = 0;
        renderCategoryView();
      });
    });

    function getCurrentSubtype() {
      const cat = CATEGORIES[activeCat];
      return cat.subtypes[activeSubtypeIdx] || cat.subtypes[0];
    }

    function renderChatForCategory() {
      const history = chatHistoryByCat[activeCat] || [];
      chatBox.innerHTML = "";
      if (history.length === 0) {
        const welcome = document.createElement("div");
        welcome.className = "chat-bubble ai-bubble markdown-body";
        welcome.innerHTML = `현재 <strong>${CAT_LABELS[activeCat]}</strong> 전용 Q&amp;A입니다. 좌측 시뮬레이터를 조절하거나 <strong>${CAT_LABELS[activeCat]}</strong>에 대해 궁금한 점을 질문해 보세요.`;
        chatBox.appendChild(welcome);
        window.highlightGlossaryTerms(welcome);
        return;
      }
      history.forEach((node) => chatBox.appendChild(node));
      chatBox.scrollTop = chatBox.scrollHeight;
    }

    function renderCategoryView() {
      const cat = CATEGORIES[activeCat];
      const sub = getCurrentSubtype();

      const qaBadge = document.getElementById("guide-qa-active-cat");
      if (qaBadge) qaBadge.textContent = CAT_LABELS[activeCat];
      renderChatForCategory();

      // 세부 방식 탭(알약) 렌더
      subtypeWrap.innerHTML = cat.subtypes
        .map(
          (st, idx) => `
          <button type="button" class="guide-sub-pill ${idx === activeSubtypeIdx ? "active" : ""}" data-idx="${idx}">
            ${st.name} <span class="guide-sub-tag">${st.tag}</span>
          </button>`
        )
        .join("");

      subtypeWrap.querySelectorAll(".guide-sub-pill").forEach((pill) => {
        pill.addEventListener("click", () => {
          activeSubtypeIdx = Number(pill.getAttribute("data-idx"));
          renderCategoryView();
        });
      });

      // 초보자 설명 카드 채우기 + 용어 툴팁 적용
      explainTitle.textContent = `${cat.title} — [${sub.name}]`;
      explainDesc.textContent = sub.easyDesc;
      explainPros.textContent = sub.pros;
      explainRisk.textContent = sub.risk;
      explainCheck.textContent = sub.check;
      [explainDesc, explainPros, explainRisk, explainCheck].forEach(window.highlightGlossaryTerms);

      // 빠른 질문 칩 업데이트
      quickBtnsWrap.innerHTML =
        `<span class="tag-label">초보자 추천 질문:</span>` +
        cat.quickQuestions
          .map((q) => `<button type="button" class="guide-quick-btn lev-quick-btn" data-q="${q}">${q}</button>`)
          .join("");

      quickBtnsWrap.querySelectorAll(".guide-quick-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          chatInput.value = btn.getAttribute("data-q");
          chatForm.dispatchEvent(new Event("submit"));
        });
      });

      renderSimulator();
      document.querySelectorAll(".guide-cat-btn small, #guide-subtype-pills").forEach(window.highlightGlossaryTerms);
    }

    // 3. 종류별 인터랙티브 시뮬레이터
    function getSimState() {
      const sub = getCurrentSubtype();
      const g = (id, def) => {
        const el = document.getElementById(id);
        return el ? parseFloat(el.value) : def;
      };
      if (activeCat === "stock") {
        if (sub.id === "lev_etf") {
          return {
            mode: "lev_etf",
            own: g("gsim-own", 1000),
            mult: g("gsim-mult", 2),
            days: g("gsim-days", 10),
            swing: g("gsim-swing", 5),
            chg: g("gsim-chg", -15)
          };
        }
        return {
          mode: sub.id,
          own: g("gsim-own", 1000),
          loan: g("gsim-loan", 1000),
          rate: g("gsim-rate", sub.id === "margin_loan" ? 9.2 : bokRatesCache.loan_rate || 5.45),
          chg: g("gsim-chg", -20)
        };
      }
      if (activeCat === "real_estate") {
        if (sub.id === "gap_invest") {
          return {
            mode: "gap_invest",
            price: g("gsim-re-price", 60000),
            jeonse: g("gsim-re-jeonse", 45000),
            chg: g("gsim-chg", -15)
          };
        }
        return {
          mode: "mortgage",
          price: g("gsim-re-price", 60000),
          loan: g("gsim-re-loan", 35000),
          rate: g("gsim-rate", 4.5),
          chg: g("gsim-chg", -10)
        };
      }
      if (activeCat === "coin") {
        return {
          mode: "coin",
          own: g("gsim-own", 500),
          mult: g("gsim-mult", 10),
          chg: g("gsim-chg", -10)
        };
      }
      // other
      const selEl = document.getElementById("gsim-other-asset");
      const opt = selEl ? selEl.options[selEl.selectedIndex] : null;
      return {
        mode: "other",
        assetName: opt ? opt.textContent : "금 ETF (GLD)",
        assetRet: opt ? parseFloat(opt.getAttribute("data-ret") || "9.2") : 9.2,
        assetMdd: opt ? parseFloat(opt.getAttribute("data-mdd") || "-18") : -18,
        own: g("gsim-own", 1000),
        loan: g("gsim-loan", 500),
        rate: g("gsim-rate", bokRatesCache.loan_rate || 5.45)
      };
    }

    function renderSimulator() {
      const sub = getCurrentSubtype();
      let html = "";

      const whyAttr = (text) => `data-why="${text}"`;

      if (activeCat === "stock") {
        if (sub.id === "lev_etf") {
          html = `
            <div class="lev-form-row">
              <div class="lev-field">
                <label for="gsim-own" ${whyAttr("실제로 내가 감당할 수 있는 원금이 얼마인지 기준을 잡기 위해 필요합니다.")}>내 투자 원금 (만 원)</label>
                <input type="number" id="gsim-own" value="1000" min="100" step="100">
              </div>
              <div class="lev-field">
                <label for="gsim-mult" ${whyAttr("2배·3배처럼 배수가 클수록 수익뿐 아니라 하락·횡보 손실도 빠르게 불어나기 때문에 필요합니다.")}>레버리지 배수</label>
                <select id="gsim-mult">
                  <option value="2" selected>2배 (2X 레버리지 ETF)</option>
                  <option value="3">3배 (3X 레버리지 ETF)</option>
                </select>
              </div>
            </div>
            <div class="lev-form-row">
              <div class="lev-field">
                <label for="gsim-swing" ${whyAttr("지수가 제자리에 머물러도 하루 등락폭이 클수록 원금이 얼마나 깎이는지(음의 복리) 계산하기 위해 필요합니다.")}>하루 등락 진폭 (±%)</label>
                <input type="number" id="gsim-swing" value="5" min="1" max="20" step="1">
              </div>
              <div class="lev-field">
                <label for="gsim-chg" ${whyAttr("앞으로 지수가 오르거나 내릴 때 내 계좌 잔고가 어떻게 변하는지 미리 시험해 보기 위해 필요합니다.")}>추세 변동률 (%)</label>
                <input type="number" id="gsim-chg" value="-15" min="-50" max="100" step="5">
              </div>
            </div>`;
        } else {
          const defRate = sub.id === "margin_loan" ? "9.2" : (bokRatesCache.loan_rate || 5.45).toFixed(2);
          html = `
            <div class="lev-form-row">
              <div class="lev-field">
                <label for="gsim-own" ${whyAttr("투자에서 손실이 나면 빌린 돈이 아니라 내 돈부터 먼저 깎이므로, 버틸 수 있는 한계를 계산하기 위해 필요합니다.")}>내 돈 (자기자본, 만 원)</label>
                <input type="number" id="gsim-own" value="1000" min="100" step="100">
              </div>
              <div class="lev-field">
                <label for="gsim-loan" ${whyAttr("얼마를 더 빌리느냐에 따라 수익·손실 배수(레버리지)와 매달 내는 이자 비용이 달라지기 때문에 필요합니다.")}>빌린 돈 (대출금, 만 원)</label>
                <input type="number" id="gsim-loan" value="1000" min="0" step="100">
              </div>
            </div>
            <div class="lev-form-row">
              <div class="lev-field">
                <label for="gsim-rate" ${whyAttr("주가가 안 올라도 이자는 고정으로 나가기 때문에, 본전을 찾기 위해 최소 몇 % 이상 벌어야 하는지 계산할 때 필요합니다.")}>대출 이자율 (연 %)</label>
                <input type="number" id="gsim-rate" value="${defRate}" min="1" max="20" step="0.1">
              </div>
              <div class="lev-field">
                <label for="gsim-chg" ${whyAttr("주가가 만약 이만큼 떨어지거나 오르면 내 계좌가 안전한지(반대매매 여부) 미리 확인하기 위해 필요합니다.")}>예상 주가 변동률 (%)</label>
                <input type="number" id="gsim-chg" value="-20" min="-80" max="100" step="5">
              </div>
            </div>`;
        }
      } else if (activeCat === "real_estate") {
        if (sub.id === "gap_invest") {
          html = `
            <div class="lev-form-row">
              <div class="lev-field">
                <label for="gsim-re-price" ${whyAttr("집 전체 가격 대비 내 돈이 차지하는 비중(레버리지 배수)을 계산하기 위해 필요합니다.")}>아파트 매매가 (만 원)</label>
                <input type="number" id="gsim-re-price" value="60000" min="10000" step="1000">
              </div>
              <div class="lev-field">
                <label for="gsim-re-jeonse" ${whyAttr("나중에 전세 시세가 내려가면 기존 세입자에게 보증금을 얼마나 추가로 돌려줘야 하는지(역전세) 계산하기 위해 필요합니다.")}>세입자 전세보증금 (만 원)</label>
                <input type="number" id="gsim-re-jeonse" value="45000" min="5000" step="1000">
              </div>
            </div>
            <div class="lev-form-row">
              <div class="lev-field">
                <label for="gsim-chg" ${whyAttr("부동산 가격이 하락했을 때 내 투자금이 얼마나 남고 추가 현금이 얼마나 필요한지 확인하기 위해 필요합니다.")}>집값·전세가 동반 변동률 (%)</label>
                <input type="number" id="gsim-chg" value="-15" min="-50" max="50" step="5">
              </div>
            </div>`;
        } else {
          html = `
            <div class="lev-form-row">
              <div class="lev-field">
                <label for="gsim-re-price" ${whyAttr("집값에서 대출금을 빼고 실제로 내가 넣은 내 자본이 얼마인지 계산하기 위해 필요합니다.")}>주택 매매가 (만 원)</label>
                <input type="number" id="gsim-re-price" value="60000" min="10000" step="1000">
              </div>
              <div class="lev-field">
                <label for="gsim-re-loan" ${whyAttr("대출 비중(LTV)과 매달 내야 하는 이자 부담을 계산하기 위해 필요합니다.")}>주담대 대출금 (만 원)</label>
                <input type="number" id="gsim-re-loan" value="35000" min="0" step="1000">
              </div>
            </div>
            <div class="lev-form-row">
              <div class="lev-field">
                <label for="gsim-rate" ${whyAttr("금리가 오를 때 내 월급에서 매달 고정으로 나가는 이자가 얼마인지 확인하기 위해 필요합니다.")}>주담대 금리 (연 %)</label>
                <input type="number" id="gsim-rate" value="4.5" min="1" max="12" step="0.1">
              </div>
              <div class="lev-field">
                <label for="gsim-chg" ${whyAttr("집값이 떨어져도 내 순자산이 남아있는지(깡통주택 위험 여부) 점검하기 위해 필요합니다.")}>집값 변동 시나리오 (%)</label>
                <input type="number" id="gsim-chg" value="-10" min="-50" max="50" step="5">
              </div>
            </div>`;
        }
      } else if (activeCat === "coin") {
        html = `
          <div class="lev-form-row">
            <div class="lev-field">
              <label for="gsim-own" ${whyAttr("강제 청산이 일어났을 때 내가 최대로 잃을 수 있는 원금 한도를 정하기 위해 필요합니다.")}>내 증거금 (만 원)</label>
              <input type="number" id="gsim-own" value="500" min="10" step="50">
            </div>
            <div class="lev-field">
              <label for="gsim-mult" ${whyAttr("배수가 커질수록 몇 %만 반대로 움직여도 원금이 0원이 되는 강제 청산 선이 가까워지기 때문에 필요합니다.")}>레버리지 배수 (X)</label>
              <select id="gsim-mult">
                <option value="2">2배 (청산폭 약 -50%)</option>
                <option value="5">5배 (청산폭 약 -20%)</option>
                <option value="10" selected>10배 (청산폭 약 -10%)</option>
                <option value="20">20배 (청산폭 약 -5%)</option>
              </select>
            </div>
          </div>
          <div class="lev-form-row">
            <div class="lev-field">
              <label for="gsim-chg" ${whyAttr("코인이 급락했을 때 내 증거금이 남아있는지, 즉시 강제 청산되는지 확인하기 위해 필요합니다.")}>코인 가격 변동률 (%)</label>
              <input type="number" id="gsim-chg" value="-10" min="-90" max="100" step="1">
            </div>
          </div>`;
      } else {
        const otherKeys = new Set(["stock_us", "reits_us", "reits_kr", "gold", "bond"]);
        const filteredOther = fdrAssetsCache.filter((a) => otherKeys.has(a.key));
        const assetOpts =
          filteredOther.length > 0
            ? filteredOther
                .map(
                  (a) =>
                    `<option value="${a.key}" data-ret="${a.cagr}" data-mdd="${a.mdd}">${a.label} (5년 연 ${a.cagr >= 0 ? "+" : ""}${a.cagr}% / MDD ${a.mdd}%)</option>`
                )
                .join("")
            : `<option value="gold" data-ret="9.2" data-mdd="-18">금 ETF (GLD) (연 +9.2% / MDD -18%)</option>
               <option value="stock_us" data-ret="11.5" data-mdd="-25">미국 S&P 500 (SPY) (연 +11.5% / MDD -25%)</option>
               <option value="bond" data-ret="4.1" data-mdd="-14">국고채 10년 (연 +4.1% / MDD -14%)</option>`;
        html = `
          <div class="lev-form-row">
            <div class="lev-field">
              <label for="gsim-other-asset" ${whyAttr("자산마다 과거 5년 평균 수익률과 최악의 하락폭이 다르므로, 대출 이자를 감당할 만한지 실제 데이터로 비교하기 위해 필요합니다.")}>투자 대상 자산 (FDR 실측)</label>
              <select id="gsim-other-asset">${assetOpts}</select>
            </div>
            <div class="lev-field">
              <label for="gsim-own" ${whyAttr("손실이 났을 때 내 원금이 얼마나 버틸 수 있고, 그냥 예금에 뒀을 때와 비교하기 위해 필요합니다.")}>내 돈 (자기자본, 만 원)</label>
              <input type="number" id="gsim-own" value="1000" min="100" step="100">
            </div>
          </div>
          <div class="lev-form-row">
            <div class="lev-field">
              <label for="gsim-loan" ${whyAttr("대출 비중이 커질수록 이자 비용과 하락장 손실 폭이 함께 커지기 때문에 필요합니다.")}>빌린 돈 (대출금, 만 원)</label>
              <input type="number" id="gsim-loan" value="500" min="0" step="100">
            </div>
            <div class="lev-field">
              <label for="gsim-rate" ${whyAttr("자산 수익률이 대출 금리보다 낮으면 오히려 손해(역마진)가 나기 때문에 비교 기준으로 필요합니다.")}>대출 금리 (연 %)</label>
              <input type="number" id="gsim-rate" value="${(bokRatesCache.loan_rate || 5.45).toFixed(2)}" min="1" max="15" step="0.1">
            </div>
          </div>`;
      }

      simControls.innerHTML = html;
      window.highlightGlossaryTerms(simControls);
      simControls.querySelectorAll("input, select").forEach((el) => {
        el.addEventListener("input", updateSimResults);
        el.addEventListener("change", updateSimResults);
      });
      updateSimResults();
    }

    function updateSimResults() {
      const s = getSimState();
      let cards = [];
      let alertMsg = "";
      let alertLevel = "safe"; // safe | warn | danger
      let mathLines = [];
      let verdictLine = "";
      const depRate = bokRatesCache.deposit_rate || 3.6;

      if (s.mode === "margin_loan" || s.mode === "credit_line") {
        const total = s.own + s.loan;
        const lev = s.own > 0 ? total / s.own : 1;
        const annualInterest = s.loan * (s.rate / 100);
        const pricePnl = total * (s.chg / 100);
        const evalAmt = total + pricePnl;
        const netOwn = evalAmt - s.loan - annualInterest;
        const roi = s.own > 0 ? ((netOwn - s.own) / s.own) * 100 : 0;
        const maintRatio = s.loan > 0 ? (evalAmt / s.loan) * 100 : 999;
        const depProfit = s.own * (depRate / 100);
        const breakevenPct = total > 0 ? ((annualInterest + depProfit) / total) * 100 : 0;

        cards = [
          { label: "총 매수금 (레버리지)", val: `${total.toLocaleString()}만 원 (${lev.toFixed(2)}배)` },
          { label: "연간 이자 비용", val: `${annualInterest.toFixed(1)}만 원 (연 ${s.rate}%)` },
          { label: "변동 후 내 순자산", val: `${netOwn.toFixed(0)}만 원 (${roi >= 0 ? "+" : ""}${roi.toFixed(1)}%)` }
        ];
        if (s.mode === "margin_loan" && s.loan > 0 && maintRatio < 140) {
          alertLevel = "danger";
          alertMsg = `🚨 반대매매 위험! 담보유지비율이 ${maintRatio.toFixed(1)}%로 140% 미만입니다. 추가 입금하지 않으면 강제 매도됩니다.`;
        } else if (roi < 0) {
          alertLevel = "warn";
          alertMsg = `⚠️ 원금 손실 구간입니다. (${s.mode === "credit_line" ? "반대매매는 없지만 매달 이자가 누적됩니다." : "담보비율 " + maintRatio.toFixed(1) + "%"})`;
        } else {
          alertMsg = `✅ 현재 시나리오에서는 담보비율·이자 여력이 안정 구간입니다.`;
        }

        mathLines = [
          `내 돈 <strong>${s.own.toLocaleString()}만 원</strong> + 빌린 돈 <strong>${s.loan.toLocaleString()}만 원</strong> = 총 <strong>${total.toLocaleString()}만 원</strong>을 투자했습니다.`,
          `주가가 <strong>${s.chg >= 0 ? "+" : ""}${s.chg}%</strong> 변하면 투자금 전체에서 <strong>${pricePnl >= 0 ? "+" : ""}${pricePnl.toFixed(0)}만 원</strong>이 변하고, 여기에 1년 이자 <strong>-${annualInterest.toFixed(1)}만 원</strong>이 빠집니다.`,
          `손익은 전부 내 돈에서 정산되므로, 최종 내 돈은 <strong>${netOwn.toFixed(0)}만 원 (${roi >= 0 ? "+" : ""}${roi.toFixed(1)}%)</strong>이 됩니다.`
        ];
        if (alertLevel === "danger" || lev >= 2.5) {
          verdictLine = `❌ 결론: 초보자에게는 <strong>비추천</strong>입니다. 빌린 비중(${lev.toFixed(1)}배)이 높아 작은 하락에도 강제 매도·대규모 손실이 납니다. 안전하게 예금(연 ${depRate}%)에 두면 <strong>+${depProfit.toFixed(1)}만 원</strong>인데, 이 조건에서 예금보다 나으려면 주가가 최소 <strong>+${breakevenPct.toFixed(1)}%</strong> 이상 올라야 합니다.`;
        } else if (s.loan > 0 && roi < depRate) {
          verdictLine = `⚠️ 결론: <strong>신중하세요.</strong> 이자(${annualInterest.toFixed(1)}만 원)를 감안하면 주가가 최소 <strong>+${breakevenPct.toFixed(1)}%</strong>는 올라야 그냥 예금(+${depProfit.toFixed(1)}만 원)보다 이득입니다.`;
        } else {
          verdictLine = `✅ 결론: 현재 가정에서는 수익이 나지만, 하락 시 손실도 <strong>${lev.toFixed(1)}배</strong>로 커지므로 감당 가능한 대출 한도인지 꼭 확인하세요.`;
        }
      } else if (s.mode === "lev_etf") {
        const dragFactor = Math.pow((1 + (s.swing / 100) * s.mult) * (1 - (s.swing / 100) * s.mult), 5);
        const trendRes = s.own * (1 + (s.chg / 100) * s.mult);
        const finalAmt = Math.max(0, trendRes * dragFactor);
        const roi = ((finalAmt - s.own) / s.own) * 100;
        cards = [
          { label: "적용 레버리지 배수", val: `${s.mult}배 (일간 추종)` },
          { label: "변동성 끌림(음의 복리) 손실", val: `${((dragFactor - 1) * 100).toFixed(1)}% (10일 횡보 가정)` },
          { label: "예상 계좌 잔고", val: `${finalAmt.toFixed(0)}만 원 (${roi >= 0 ? "+" : ""}${roi.toFixed(1)}%)` }
        ];
        if (roi <= -30) {
          alertLevel = "danger";
          alertMsg = `🚨 ${s.mult}배 레버리지 ETF는 하락과 일간 변동성 끌림이 겹쳐 원금이 크게 훼손됩니다.`;
        } else {
          alertLevel = "warn";
          alertMsg = `⚠️ 단기 방향성이 맞지 않고 등락을 반복하면 음의 복리 효과가 누적됩니다.`;
        }
        mathLines = [
          `내 돈 <strong>${s.own.toLocaleString()}만 원</strong>을 하루 등락률 <strong>${s.mult}배</strong> 상품에 넣었습니다.`,
          `주가가 <strong>${s.chg >= 0 ? "+" : ""}${s.chg}%</strong> 움직이면 약 <strong>${s.mult}배(${(s.chg * s.mult).toFixed(0)}%)</strong>가 반영되고, 오르내림이 반복될수록 <strong>${((dragFactor - 1) * 100).toFixed(1)}%</strong>만큼 원금이 추가로 깎입니다.`,
          `결과적으로 내 계좌에는 <strong>${finalAmt.toFixed(0)}만 원 (${roi >= 0 ? "+" : ""}${roi.toFixed(1)}%)</strong>이 남습니다.`
        ];
        verdictLine = roi < 0
          ? `❌ 결론: 초보자의 <strong>장기 보유는 비추천</strong>입니다. 방향을 확신하는 아주 짧은 단기 매매가 아니면 횡보장에서도 원금이 줄어듭니다.`
          : `⚠️ 결론: 상승장에서는 수익이 크지만, 반대 방향이 나오면 <strong>${s.mult}배 속도</strong>로 손실이 커지니 단기 투자에만 소액 활용하세요.`;
      } else if (s.mode === "mortgage") {
        const own = Math.max(0, s.price - s.loan);
        const ltv = s.price > 0 ? (s.loan / s.price) * 100 : 0;
        const monthlyInt = (s.loan * (s.rate / 100)) / 12;
        const afterPrice = s.price * (1 + s.chg / 100);
        const priceDiff = afterPrice - s.price;
        const afterOwn = afterPrice - s.loan;
        const roi = own > 0 ? ((afterOwn - own) / own) * 100 : 0;
        cards = [
          { label: "내 자본 / LTV 비율", val: `${own.toLocaleString()}만 원 (LTV ${ltv.toFixed(1)}%)` },
          { label: "매달 내는 대출 이자", val: `월 ${monthlyInt.toFixed(1)}만 원 (연 ${(monthlyInt * 12).toFixed(0)}만)` },
          { label: "집값 변동 후 순자산", val: `${afterOwn.toLocaleString()}만 원 (${roi >= 0 ? "+" : ""}${roi.toFixed(1)}%)` }
        ];
        if (afterOwn <= 0) {
          alertLevel = "danger";
          alertMsg = `🚨 깡통주택 위험! 집값이 대출금보다 낮아져 자기자본이 전액 손실 상태입니다.`;
        } else if (ltv >= 70 || roi < -15) {
          alertLevel = "warn";
          alertMsg = `⚠️ LTV가 높거나 집값 하락으로 자기자본 손실률이 확대되고 있습니다.`;
        } else {
          alertMsg = `✅ 원리금 상환 여력이 뒷받침된다면 감내 가능한 구간입니다.`;
        }
        mathLines = [
          `집값 <strong>${s.price.toLocaleString()}만 원</strong> 중 내 돈은 <strong>${own.toLocaleString()}만 원</strong>, 은행 대출은 <strong>${s.loan.toLocaleString()}만 원</strong>입니다.`,
          `대출 이자만 매달 <strong>${monthlyInt.toFixed(1)}만 원</strong>(1년 ${(monthlyInt * 12).toFixed(0)}만 원)이 고정으로 나갑니다.`,
          `집값이 <strong>${s.chg >= 0 ? "+" : ""}${s.chg}% (${priceDiff >= 0 ? "+" : ""}${priceDiff.toFixed(0)}만 원)</strong> 변하면 내 순자산은 <strong>${afterOwn.toLocaleString()}만 원 (${roi >= 0 ? "+" : ""}${roi.toFixed(1)}%)</strong>이 됩니다.`
        ];
        verdictLine = afterOwn <= 0 || ltv >= 75
          ? `❌ 결론: 대출 비중(LTV ${ltv.toFixed(0)}%)이 너무 높습니다. 집값 하락 시 깡통주택 위험이 커지므로 내 자본을 더 모아 진입하는 편이 안전합니다.`
          : `⚠️ 결론: 실거주 목적이라도 <strong>월 이자 ${monthlyInt.toFixed(1)}만 원(+원금 상환)</strong>이 내 월급에서 무리 없이 감당될 때만 대출을 실행하세요.`;
      } else if (s.mode === "gap_invest") {
        const gap = Math.max(0, s.price - s.jeonse);
        const lev = gap > 0 ? s.price / gap : 1;
        const afterPrice = s.price * (1 + s.chg / 100);
        const afterJeonse = s.jeonse * (1 + s.chg / 100);
        const shortfall = Math.max(0, s.jeonse - afterJeonse);
        const afterGap = afterPrice - s.jeonse;
        const roi = gap > 0 ? ((afterGap - gap) / gap) * 100 : 0;
        cards = [
          { label: "내 갭 투자금 (레버리지)", val: `${gap.toLocaleString()}만 원 (${lev.toFixed(1)}배)` },
          { label: "역전세 보증금 부족분", val: `${shortfall.toLocaleString()}만 원 추가 필요` },
          { label: "변동 후 내 순자산", val: `${afterGap.toLocaleString()}만 원 (${roi >= 0 ? "+" : ""}${roi.toFixed(1)}%)` }
        ];
        if (shortfall > 0) {
          alertLevel = afterGap <= 0 ? "danger" : "warn";
          alertMsg = `🚨 역전세 경고! 전세가가 내려가 세입자에게 돌려줄 돈 ${shortfall.toLocaleString()}만 원을 별도로 마련해야 합니다.`;
        } else {
          alertMsg = `✅ 전세가 하락이 없어 보증금 반환 압박이 발생하지 않았습니다.`;
        }
        mathLines = [
          `집값 <strong>${s.price.toLocaleString()}만 원</strong>에서 세입자 전세보증금 <strong>${s.jeonse.toLocaleString()}만 원</strong>을 뺀 <strong>${gap.toLocaleString()}만 원</strong>만 내 돈으로 넣었습니다.`,
          `사실상 내 돈의 <strong>${lev.toFixed(1)}배</strong>짜리 집을 산 셈이라, 집값·전세가가 <strong>${s.chg}%</strong>만 떨어져도 손실이 크게 불어납니다.`,
          `전세 만기 때 새 세입자가 <strong>${afterJeonse.toLocaleString()}만 원</strong>에만 들어오면 차액 <strong>${shortfall.toLocaleString()}만 원</strong>을 현금으로 메워야 합니다.`
        ];
        verdictLine = shortfall > 0
          ? `❌ 결론: 여분 현금 <strong>${shortfall.toLocaleString()}만 원</strong>을 따로 쥐고 있지 않다면, 역전세 시 보증금을 못 돌려주는 큰 위험이 있어 <strong>비추천</strong>합니다.`
          : `⚠️ 결론: 갭투자는 전세가가 버텨줄 때만 유효합니다. 만기 시 현금 여력이 있는지 반드시 먼저 확인하세요.`;
      } else if (s.mode === "coin") {
        const pos = s.own * s.mult;
        const liqDrop = -100 / s.mult;
        const pnl = pos * (s.chg / 100);
        const afterOwn = Math.max(0, s.own + pnl);
        const liquidated = s.chg <= liqDrop;
        cards = [
          { label: "총 포지션 규모", val: `${pos.toLocaleString()}만 원 (${s.mult}배)` },
          { label: "강제 청산 기준 하락폭", val: `${liqDrop.toFixed(1)}% 변동 시 전액 청산` },
          { label: "변동 후 내 증거금", val: liquidated ? "0만 원 (강제 청산)" : `${afterOwn.toFixed(0)}만 원 (${((afterOwn - s.own) / s.own * 100).toFixed(1)}%)` }
        ];
        if (liquidated) {
          alertLevel = "danger";
          alertMsg = `💥 강제 청산 발생! ${s.mult}배 레버리지 상태에서 ${s.chg}% 하락해 증거금 ${s.own}만 원이 전액 소멸했습니다.`;
        } else if (s.mult >= 5) {
          alertLevel = "warn";
          alertMsg = `⚠️ ${s.mult}배 고배율은 코인 하루 변동폭(${Math.abs(liqDrop).toFixed(1)}%) 안에서도 순식간에 청산될 수 있습니다.`;
        } else {
          alertMsg = `✅ 저배율 구간이지만 코인 시장 특성상 급락에 주의해야 합니다.`;
        }
        mathLines = [
          `내 증거금 <strong>${s.own.toLocaleString()}만 원</strong>으로 <strong>${s.mult}배</strong> 레버리지를 써서 총 <strong>${pos.toLocaleString()}만 원</strong> 규모에 베팅했습니다.`,
          `코인이 <strong>${s.chg >= 0 ? "+" : ""}${s.chg}%</strong> 움직이면 내 포지션에서 <strong>${pnl >= 0 ? "+" : ""}${pnl.toFixed(0)}만 원</strong>이 발생합니다.`,
          `손실이 내 증거금(${s.own.toLocaleString()}만 원)과 같아지는 <strong>${liqDrop.toFixed(1)}%</strong> 지점에 닿는 순간 거래소가 포지션을 강제 종료해 원금이 0원이 됩니다.`
        ];
        verdictLine = s.mult >= 5 || liquidated
          ? `❌ 결론: 생초보에게는 <strong>절대 비추천</strong>합니다. 코인은 하루에도 10% 이상 출렁이므로 ${s.mult}배 레버리지는 자는 사이에도 원금이 0원이 될 수 있습니다.`
          : `⚠️ 결론: 2배 이하 저배율이라도 코인은 24시간 변동성이 극심해, 잃어도 생활에 지장 없는 소액 현물로만 접근하는 것이 안전합니다.`;
      } else {
        // other
        const total = s.own + s.loan;
        const depProfit = s.own * (depRate / 100);
        const gross = total * (s.assetRet / 100);
        const interest = s.loan * (s.rate / 100);
        const net = gross - interest;
        const mddLoss = total * (s.assetMdd / 100) - interest;
        cards = [
          { label: "총 투자금 / 연 이자", val: `${total.toLocaleString()}만 원 / ${interest.toFixed(1)}만 원` },
          { label: "5년 평균 수익 시 순손익", val: `${net >= 0 ? "+" : ""}${net.toFixed(1)}만 원 (예금: +${depProfit.toFixed(1)}만)` },
          { label: "과거 MDD 발생 시 손실", val: `${mddLoss.toFixed(1)}만 원 (원금 대비 ${(mddLoss / s.own * 100).toFixed(1)}%)` }
        ];
        if (net <= depProfit) {
          alertLevel = "warn";
          alertMsg = `⚠️ 대출 이자 부담으로 인해 과거 평균 수익률 기준 예금(+${depProfit.toFixed(1)}만 원)보다 효율이 떨어집니다.`;
        } else {
          alertMsg = `✅ 기대수익은 예금보다 높으나 최대낙폭(MDD ${s.assetMdd}%) 발생 시 큰 손실을 감내해야 합니다.`;
        }
        mathLines = [
          `내 돈 <strong>${s.own.toLocaleString()}만 원</strong> + 대출 <strong>${s.loan.toLocaleString()}만 원</strong> = 총 <strong>${total.toLocaleString()}만 원</strong>을 투자했습니다.`,
          `과거 5년 평균 수익률(연 ${s.assetRet >= 0 ? "+" : ""}${s.assetRet}%)이 그대로 난다면 <strong>${gross.toFixed(1)}만 원</strong>을 벌고, 대출 이자 <strong>${interest.toFixed(1)}만 원</strong>을 내면 <strong>${net >= 0 ? "+" : ""}${net.toFixed(1)}만 원</strong>이 남습니다.`,
          `반대로 과거 최악의 하락장(MDD ${s.assetMdd}%)이 오면 이자까지 합쳐 <strong>${mddLoss.toFixed(1)}만 원</strong> 손실이 납니다.`
        ];
        verdictLine = net <= depProfit
          ? `❌ 결론: 지금 대출 금리(연 ${s.rate}%)가 너무 비싸서, 빚내서 이 자산에 넣는 것보다 <strong>그냥 안전하게 예금(+${depProfit.toFixed(1)}만 원)</strong>에 두는 편이 훨씬 낫습니다.`
          : `⚠️ 결론: 평균적으로는 예금보다 유리하지만 최악의 경우 원금의 <strong>${Math.abs(mddLoss / s.own * 100).toFixed(0)}%</strong>까지 빠질 수 있으므로, 대출 없이 내 돈만으로 투자하는 대안도 꼭 비교해 보세요.`;
      }

      simResultCards.innerHTML = cards
        .map(
          (c) => `
          <div class="lev-res-box">
            <span>${c.label}</span>
            <strong>${c.val}</strong>
          </div>`
        )
        .join("");

      simAlertBox.className = `guide-sim-alert alert-${alertLevel}`;
      simAlertBox.textContent = alertMsg;

      if (simExplainBox) {
        simExplainBox.innerHTML = `
          <div class="guide-sim-explain-title">🧮 왜 이런 결과가 나왔나요? (초보자 풀이)</div>
          <ul>${mathLines.map((l) => `<li>${l}</li>`).join("")}</ul>
          <div class="guide-sim-verdict-box">${verdictLine}</div>
        `;
        window.highlightGlossaryTerms(simExplainBox);
      }

      window.highlightGlossaryTerms(simResultCards);
      window.highlightGlossaryTerms(simAlertBox);

      // 시뮬레이터 요약 문자열 저장 (Q&A 전송용)
      simAlertBox.setAttribute(
        "data-summary",
        cards.map((c) => `${c.label}: ${c.val}`).join(" | ") + ` (${alertMsg})`
      );
    }

    // 4. 질문 의도에 맞는 경우에만 맞춤형 시각화 차트 생성 (On-Demand)
    function appendInlineQaChart(bubbleEl, chartType) {
      if (!bubbleEl || !chartType || typeof Chart === "undefined") return;
      Chart.defaults.color = "#475569";

      let title = "";
      let desc = "";
      let config = null;

      if (chartType === "credit_vs_margin") {
        const loanR = bokRatesCache.loan_rate || 5.45;
        const marginR = 9.2;
        title = `⚖️ 신용대출 vs 신용융자: 하락 후 반등 시 내 돈 변화 (1,000만 투자 기준)`;
        desc = `주가가 -30%까지 떨어졌다가 원래대로 반등할 때, 신용대출(파랑)은 버텨서 회복하지만 신용융자(빨강)는 -30%에서 강제 매도(반대매매)되어 반등해도 원금을 못 찾습니다.`;
        config = {
          type: "line",
          data: {
            labels: ["시작(0%)", "하락(-15%)", "폭락(-30% · 반대매매!)", "반등(-10%)", "원래 주가 회복(0%)"],
            datasets: [
              {
                label: `은행 신용대출 (연 ${loanR}% · 버티기 가능)`,
                data: [1000, 673, 345, 745, 945],
                borderColor: "#2563eb",
                backgroundColor: "rgba(37, 99, 235, 0.1)",
                borderWidth: 2.5,
                tension: 0.2,
                pointRadius: 4
              },
              {
                label: `증권사 신용융자 (연 ${marginR}% · -30% 강제청산)`,
                data: [1000, 654, 308, 308, 308],
                borderColor: "#e11d48",
                backgroundColor: "rgba(225, 29, 72, 0.1)",
                borderWidth: 2.5,
                borderDash: [5, 4],
                tension: 0.2,
                pointRadius: 4
              }
            ]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
              y: {
                min: 0,
                max: 1100,
                ticks: { callback: (v) => v.toLocaleString() + "만" },
                grid: { color: "rgba(15,23,42,0.08)" }
              }
            }
          }
        };
      } else if (chartType === "lev_etf_drag") {
        title = "📉 횡보장 음의 복리(변동성 끌림): 지수는 제자리인데 내 돈만 줄어드는 모습";
        desc = "주가가 매일 +5% 올랐다 -5% 내리기를 반복하며 제자리에 있어도, 2배·3배 상품은 시간이 지날수록 원금이 야금야금 깎입니다.";
        const labels = ["시작", "2일", "4일", "6일", "8일", "10일", "12일", "14일"];
        const calcPath = (mult) => {
          const arr = [100];
          let v = 100;
          for (let i = 1; i < labels.length; i++) {
            v = v * (1 + 0.05 * mult) * (1 - 0.05 * mult);
            arr.push(Number(v.toFixed(2)));
          }
          return arr;
        };
        config = {
          type: "line",
          data: {
            labels,
            datasets: [
              { label: "1배 지수 (현금)", data: calcPath(1), borderColor: "#34d399", tension: 0.25 },
              { label: "2배 레버리지 ETF", data: calcPath(2), borderColor: "#fbbf24", tension: 0.25 },
              { label: "3배 레버리지 ETF", data: calcPath(3), borderColor: "#fb7185", tension: 0.25 }
            ]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: { y: { ticks: { callback: (v) => v + "%" }, grid: { color: "rgba(15,23,42,0.08)" } } }
          }
        };
      } else if (chartType === "stock_compare") {
        const s = getSimState();
        const rateUsed = typeof s.rate === "number" && !isNaN(s.rate) ? s.rate : 5.45;
        const levRatio = s.own > 0 ? (s.own + (s.loan || 0)) / s.own : 2;
        title = `📉 내 돈 손실 비교: 주가가 떨어질 때 현금(1배) vs 빚투(${levRatio.toFixed(1)}배, 이자 ${rateUsed}%)`;
        desc = `파란 막대(내 돈만 투자)보다 빨간 막대(빚내서 투자)가 아래로 훨씬 길게 떨어지는 것을 보면, 주가 하락 시 내 원금이 몇 배로 더 빨리 사라지는지 알 수 있습니다.`;
        const drops = [0, -10, -20, -30, -40];
        config = {
          type: "bar",
          data: {
            labels: drops.map((d) => `주가 ${d}%`),
            datasets: [
              { label: "현금 100% (1배)", data: drops, backgroundColor: "rgba(56, 189, 248, 0.7)" },
              {
                label: `빚투 ${levRatio.toFixed(1)}배 (이자 포함)`,
                data: drops.map((d) => Number(Math.max(-100, d * levRatio - (levRatio - 1) * rateUsed).toFixed(1))),
                backgroundColor: "rgba(251, 113, 133, 0.8)"
              }
            ]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: { y: { min: -100, max: 10, ticks: { callback: (v) => v + "%" }, grid: { color: "rgba(15,23,42,0.08)" } } }
          }
        };
      } else if (chartType === "re_rate_interest") {
        title = "🏠 금리별 월 이자 변화: 3.5억 주담대 기준 매달 나가는 이자";
        desc = "금리가 3%대에서 6%대로 오를 때마다 내 월급에서 매달 고정으로 빠져나가는 이자가 얼마나 급증하는지 보여줍니다.";
        const rates = [3.0, 3.5, 4.0, 4.5, 5.0, 5.5, 6.0, 6.5];
        const monthly = rates.map((r) => Number(((35000 * (r / 100)) / 12).toFixed(1)));
        config = {
          type: "bar",
          data: {
            labels: rates.map((r) => `연 ${r.toFixed(1)}%`),
            datasets: [{ label: "월 대출 이자 (만 원)", data: monthly, backgroundColor: "rgba(251, 191, 36, 0.8)" }]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: { y: { ticks: { callback: (v) => v + "만 원" }, grid: { color: "rgba(15,23,42,0.08)" } } }
          }
        };
      } else if (chartType === "re_gap_shortfall") {
        const s = getSimState();
        const jeonse = s.jeonse || 45000;
        title = `🏠 역전세 위험: 전세 시세가 떨어질 때 집주인이 메워야 할 현금`;
        desc = `전세가 ${(jeonse / 10000).toFixed(1)}억 기준, 시세가 하락할수록 세입자에게 돌려줄 보증금이 모자라 집주인이 당장 구해야 하는 현금 액수입니다.`;
        const drops = [0, -5, -10, -15, -20, -25];
        config = {
          type: "bar",
          data: {
            labels: drops.map((d) => `전세가 ${d}%`),
            datasets: [{
              label: "세입자에게 돌려줄 부족 현금 (만 원)",
              data: drops.map((d) => Math.round(jeonse * Math.abs(d) / 100)),
              backgroundColor: "rgba(239, 68, 68, 0.78)"
            }]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: { y: { ticks: { callback: (v) => v.toLocaleString() + "만 원" }, grid: { color: "rgba(15,23,42,0.08)" } } }
          }
        };
      } else if (chartType === "coin_liq") {
        title = "⚡ 배율별 강제 청산 한계선: 몇 % 떨어지면 내 돈이 0원이 될까?";
        desc = "막대가 짧을수록 위험합니다. 10배는 -10%, 20배는 단 -5%만 반대로 움직여도 내 증거금이 전부 사라집니다.";
        const mults = [1, 2, 5, 10, 20];
        config = {
          type: "bar",
          data: {
            labels: mults.map((m) => `${m}배`),
            datasets: [
              {
                label: "강제 청산까지 버틸 수 있는 하락폭 (%)",
                data: mults.map((m) => Number((100 / m).toFixed(1))),
                backgroundColor: ["#34d399", "#38bdf8", "#fbbf24", "#fb7185", "#ef4444"]
              }
            ]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: { y: { max: 100, ticks: { callback: (v) => "-" + v + "%" }, grid: { color: "rgba(15,23,42,0.08)" } } }
          }
        };
      } else {
        title = `🌐 기타 자산 5년 성적표: 평균 수익률(초록) vs 최악의 하락폭(빨강)`;
        desc = `초록 막대(연평균 수익)가 대출이자(연 ${(bokRatesCache.loan_rate || 5.45).toFixed(2)}%)보다 낮으면 빚내서 투자할수록 손해고, 빨강 막대만큼 크게 빠질 수도 있습니다.`;
        const otherKeys = new Set(["stock_us", "reits_us", "reits_kr", "gold", "bond"]);
        const filtered = fdrAssetsCache.filter((a) => otherKeys.has(a.key));
        const items =
          filtered.length > 0
            ? filtered
            : [
                { label: "미국 S&P500", cagr: 11.5, mdd: -25 },
                { label: "금 ETF", cagr: 9.2, mdd: -18 },
                { label: "미국 리츠", cagr: 5.8, mdd: -28 },
                { label: "국고채10년", cagr: 4.1, mdd: -14 }
              ];
        config = {
          type: "bar",
          data: {
            labels: items.map((a) => a.label.split(" (")[0]),
            datasets: [
              { label: "5년 연평균 수익률 (%)", data: items.map((a) => a.cagr), backgroundColor: "rgba(52, 211, 153, 0.78)" },
              { label: "최대 손실폭 MDD (%)", data: items.map((a) => a.mdd), backgroundColor: "rgba(251, 113, 133, 0.78)" }
            ]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: { y: { ticks: { callback: (v) => v + "%" }, grid: { color: "rgba(15,23,42,0.08)" } } }
          }
        };
      }

      const wrap = document.createElement("div");
      wrap.className = "qa-inline-chart-wrap";
      wrap.innerHTML = `<div class="qa-inline-chart-title">${title}</div>${desc ? `<div class="qa-inline-chart-desc">${desc}</div>` : ""}<div class="qa-inline-chart-box"><canvas></canvas></div>`;
      bubbleEl.appendChild(wrap);
      const canvas = wrap.querySelector("canvas");
      new Chart(canvas.getContext("2d"), config);
    }

    // 5. 초보자 Q&A 전송
    chatForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const question = chatInput.value.trim();
      if (!question) return;
      const submittedCat = activeCat;

      const userDiv = document.createElement("div");
      userDiv.className = "chat-bubble user-bubble";
      userDiv.textContent = question;
      chatBox.appendChild(userDiv);
      chatHistoryByCat[activeCat].push(userDiv);
      chatInput.value = "";

      const loadDiv = document.createElement("div");
      loadDiv.className = "chat-bubble ai-bubble";
      loadDiv.innerHTML = "⏳ 초보자 눈높이에 맞춰 쉽게 정리 중입니다...";
      chatBox.appendChild(loadDiv);
      chatHistoryByCat[activeCat].push(loadDiv);
      chatBox.scrollTop = chatBox.scrollHeight;

      try {
        const sub = getCurrentSubtype();
        const res = await fetch("/api/leverage/category-qa", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            question,
            category: activeCat,
            subtype: sub.name,
            sim_summary: simAlertBox.getAttribute("data-summary") || "",
            conversation_id: guideConversationId
          })
        });
        const data = await res.json();
        if (data.conversation_id) guideConversationId = data.conversation_id;

        loadDiv.classList.add("markdown-body");
        if (typeof marked !== "undefined" && marked.parse) {
          loadDiv.innerHTML = marked.parse(data.answer || "응답을 생성하지 못했습니다.");
        } else {
          loadDiv.textContent = data.answer || "응답을 생성하지 못했습니다.";
        }
        window.highlightGlossaryTerms(loadDiv);

        if (data.category_mismatch && data.suggested_category) {
          const switchBtn = document.createElement("button");
          switchBtn.type = "button";
          switchBtn.className = "guide-switch-cat-btn";
          switchBtn.textContent = `👉 ${data.suggested_label}로 이동해서 바로 답변 보기`;
          switchBtn.addEventListener("click", () => {
            const targetBtn = document.querySelector(`.guide-cat-btn[data-cat="${data.suggested_category}"]`);
            if (targetBtn) targetBtn.click();
            chatInput.value = question;
            chatForm.dispatchEvent(new Event("submit"));
          });
          loadDiv.appendChild(switchBtn);
        } else if (data.chart_type) {
          appendInlineQaChart(loadDiv, data.chart_type);
        }

        if (!data.category_mismatch) {
          recordSessionTurn(submittedCat, question, data);
          appendFollowUps(loadDiv, data.follow_ups);
        }
      } catch (err) {
        loadDiv.textContent = `오류: ${err.message}`;
      }
      chatBox.scrollTop = chatBox.scrollHeight;
    });

    // 초기 렌더링
    renderCategoryView();
  });
})();
