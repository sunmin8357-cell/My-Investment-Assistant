/**
 * [탭 4] 빚투(레버리지 투자) 진단 대시보드 프론트엔드 로직
 * - /api/leverage/overview: 실시간 KOSPI 월별 추이 + 주요 6종목 시세·리스크 지표
 * - /api/leverage/stock: 임의 종목(국내/미국) 실시간 시세·변동성·MDD 조회
 * - /api/leverage/qa: 실시간 종목 데이터 + 시뮬레이터 설정 기반 Q&A
 */

document.addEventListener("DOMContentLoaded", () => {
  const tabBtn = document.querySelector('.tab-btn[data-tab="tab-leverage"]');
  if (!tabBtn) return;

  let initialized = false;
  let stocksList = [];
  let selectedCode = "005930";
  let levConversationId = "";
  let macroChart = null;
  let lossChart = null;
  let corpChart = null;

  const statusEl = document.getElementById("lev-kospi-status");
  const refreshBtn = document.getElementById("lev-refresh-btn");
  const chipsContainer = document.getElementById("lev-stock-chips");
  const simSelect = document.getElementById("lev-sim-stock-select");
  const simPriceInput = document.getElementById("lev-sim-price");
  const simCurrencyEl = document.getElementById("lev-sim-currency");
  const ownSlider = document.getElementById("lev-sim-own");
  const loanSlider = document.getElementById("lev-sim-loan");
  const rateInput = document.getElementById("lev-sim-rate");
  const maintInput = document.getElementById("lev-sim-maint");

  const searchForm = document.getElementById("lev-search-form");
  const stockInput = document.getElementById("lev-stock-input");
  const chatMessages = document.getElementById("lev-chat-messages");
  const chatForm = document.getElementById("lev-chat-form");
  const chatInput = document.getElementById("lev-chat-input");

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function appendChat(sender, content, isMarkdown = false) {
    const div = document.createElement("div");
    div.className = `chat-bubble ${sender}-bubble`;
    if (sender === "ai" && isMarkdown && typeof marked !== "undefined" && marked.parse) {
      div.classList.add("markdown-body");
      div.innerHTML = marked.parse(content);
    } else if (sender === "ai") {
      div.innerHTML = content;
    } else {
      div.textContent = content;
    }
    chatMessages.appendChild(div);
    chatMessages.scrollTop = chatMessages.scrollHeight;
    return div;
  }

  function formatPrice(stock) {
    if (!stock || !stock.price) return "-";
    if (stock.is_us) return `$${Number(stock.price).toLocaleString(undefined, { maximumFractionDigits: 2 })}`;
    return `${Math.round(stock.price).toLocaleString()}원`;
  }

  function renderCharts(macro) {
    if (typeof Chart === "undefined") return;
    Chart.defaults.color = "#cbd5e1";

    // 1. KOSPI vs 신용잔고
    const ctx1 = document.getElementById("lev-macro-chart").getContext("2d");
    if (macroChart) macroChart.destroy();
    const minK = Math.floor(Math.min(...macro.kospi) * 0.92);
    const maxK = Math.ceil(Math.max(...macro.kospi) * 1.06);

    macroChart = new Chart(ctx1, {
      type: "bar",
      data: {
        labels: macro.labels,
        datasets: [
          {
            type: "line",
            label: "코스피 지수 (pt)",
            data: macro.kospi,
            borderColor: "#38bdf8",
            backgroundColor: "rgba(56, 189, 248, 0.15)",
            borderWidth: 2.5,
            pointRadius: 3.5,
            tension: 0.3,
            yAxisID: "yIndex",
          },
          {
            type: "bar",
            label: "신용거래융자 잔고 (조 원)",
            data: macro.credit_balance,
            backgroundColor: "rgba(167, 139, 250, 0.65)",
            borderRadius: 5,
            barPercentage: 0.55,
            yAxisID: "yCredit",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: { position: "top", labels: { boxWidth: 10, font: { size: 11 } } },
        },
        scales: {
          x: { grid: { display: false }, ticks: { font: { size: 10 } } },
          yIndex: {
            type: "linear",
            position: "left",
            min: minK,
            max: maxK,
            grid: { color: "rgba(148, 163, 184, 0.12)" },
            title: { display: true, text: "KOSPI (pt)", font: { size: 10 } },
          },
          yCredit: {
            type: "linear",
            position: "right",
            min: 18,
            max: 42,
            grid: { drawOnChartArea: false },
            title: { display: true, text: "신용잔고 (조 원)", font: { size: 10 } },
          },
        },
      },
    });

    // 2. 하락률별 손실 증폭 비교
    const ctx2 = document.getElementById("lev-loss-chart").getContext("2d");
    if (lossChart) lossChart.destroy();
    lossChart = new Chart(ctx2, {
      type: "bar",
      data: {
        labels: ["주가 -10%", "주가 -20%", "주가 -30% (반대매매)", "주가 -45% (전액손실)"],
        datasets: [
          {
            label: "현금 100% 손실률 (%)",
            data: [-10, -20, -30, -45],
            backgroundColor: "#38bdf8",
            borderRadius: 5,
          },
          {
            label: "신용융자(2.22배) 손실률 (%)",
            data: [-22.2, -44.4, -66.7, -100],
            backgroundColor: "#fb7185",
            borderRadius: 5,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "top", labels: { boxWidth: 10, font: { size: 11 } } } },
        scales: {
          x: { grid: { display: false }, ticks: { font: { size: 10 } } },
          y: {
            min: -110,
            max: 0,
            grid: { color: "rgba(148, 163, 184, 0.12)" },
            ticks: { callback: (v) => `${v}%` },
          },
        },
      },
    });

    // 3. 기업 레버리지 비교
    const ctx3 = document.getElementById("lev-corp-chart").getContext("2d");
    if (corpChart) corpChart.destroy();
    corpChart = new Chart(ctx3, {
      type: "bar",
      data: {
        labels: [
          "A사 (건전 설비투자 · 배율 14.8배)",
          "B사 (평균적 차입운용 · 배율 3.4배)",
          "C사 (과잉 차입투자 · 배율 0.24배)",
        ],
        datasets: [
          {
            label: "분기 영업이익 (10억 원)",
            data: [1480, 680, 207],
            backgroundColor: "#34d399",
            borderRadius: 5,
          },
          {
            label: "분기 순이자비용 (10억 원)",
            data: [100, 200, 846],
            backgroundColor: "#fb7185",
            borderRadius: 5,
          },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "top", labels: { boxWidth: 10, font: { size: 11 } } } },
        scales: {
          x: { grid: { color: "rgba(148, 163, 184, 0.12)" } },
          y: { grid: { display: false }, ticks: { font: { size: 11 } } },
        },
      },
    });
  }

  function renderStocks() {
    chipsContainer.innerHTML = "";
    simSelect.innerHTML = "";

    stocksList.forEach((stock) => {
      const isSelected = stock.code === selectedCode;
      const changeCls = stock.change_pct >= 0 ? "lev-text-rose" : "lev-text-sky";
      const sign = stock.change_pct >= 0 ? "+" : "";

      const card = document.createElement("button");
      card.type = "button";
      card.className = `lev-chip-card ${isSelected ? "active" : ""}`;
      card.innerHTML = `
        <div class="lev-chip-top">
          <span>${escapeHtml(stock.name)}</span>
          <span class="lev-risk-pill lev-pill-${stock.risk_color || "amber"}">${escapeHtml(stock.risk_level)}</span>
        </div>
        <div class="lev-chip-mid">
          <strong>${formatPrice(stock)}</strong>
          <span class="${changeCls}">${sign}${Number(stock.change_pct || 0).toFixed(2)}%</span>
        </div>
        <div class="lev-chip-sub">
          ${stock.credit_ratio !== null && stock.credit_ratio !== undefined
            ? `신용 ${stock.credit_ratio}%`
            : `변동성 ${stock.volatility_pct ?? "-"}%`}
          · MDD ${stock.mdd_pct ?? "-"}%
        </div>
      `;
      card.addEventListener("click", () => selectStock(stock.code, true));
      chipsContainer.appendChild(card);

      const opt = document.createElement("option");
      opt.value = stock.code;
      opt.textContent = `${stock.name} (${stock.code}) — ${formatPrice(stock)}`;
      if (isSelected) opt.selected = true;
      simSelect.appendChild(opt);
    });

    const customOpt = document.createElement("option");
    customOpt.value = "custom";
    customOpt.textContent = "직접 주가 입력";
    if (selectedCode === "custom") customOpt.selected = true;
    simSelect.appendChild(customOpt);
  }

  function selectStock(code, triggerQuestion = false) {
    selectedCode = code;
    const stock = stocksList.find((s) => s.code === code);
    if (stock) {
      simPriceInput.value = stock.is_us ? Number(stock.price).toFixed(2) : Math.round(stock.price);
      simPriceInput.step = stock.is_us ? "1" : "100";
      simCurrencyEl.textContent = stock.is_us ? "달러" : "원";
      renderStocks();
      calculateSimulation();
      if (triggerQuestion) {
        sendQaQuery(`${stock.name}의 현재 변동성, MDD 및 반대매매 위험을 진단해줘.`);
      }
    }
  }

  function getSimParams() {
    return {
      own_capital: Number(ownSlider.value) || 1000,
      loan_amount: Number(loanSlider.value) || 0,
      interest_rate: Number(rateInput.value) || 9.2,
      maintenance_ratio: Number(maintInput.value) || 140,
    };
  }

  function calculateSimulation() {
    const stock = stocksList.find((s) => s.code === selectedCode);
    const isUs = stock ? stock.is_us : false;
    const unit = isUs ? "$" : "";
    const unitSuffix = isUs ? "" : "원";

    const price = Math.max(1, Number(simPriceInput.value) || 50000);
    const ownCapital = Math.max(100, Number(ownSlider.value) || 1000);
    const loanAmount = Math.max(0, Number(loanSlider.value) || 0);
    const interestRate = Math.max(0, Number(rateInput.value) || 9.2);
    const maintenanceRatio = Math.max(100, Number(maintInput.value) || 140);

    document.getElementById("lev-own-label").textContent = ownCapital.toLocaleString();
    document.getElementById("lev-loan-label").textContent = loanAmount.toLocaleString();

    const maxLoan = Math.round(ownCapital * (0.55 / 0.45));
    document.getElementById("lev-max-loan-hint").textContent = `보증금률 45% 기준 최대 약 ${maxLoan.toLocaleString()}만 원`;

    const totalInvest = ownCapital + loanAmount;
    const leverageRatio = totalInvest / ownCapital;
    document.getElementById("lev-res-total").textContent = `${totalInvest.toLocaleString()}만 원`;
    document.getElementById("lev-res-leverage").textContent = `${leverageRatio.toFixed(2)}배 레버리지`;

    const annualInterest = loanAmount * (interestRate / 100);
    const breakevenPct = totalInvest > 0 ? (annualInterest / totalInvest) * 100 : 0;
    const breakevenPrice = price * (1 + breakevenPct / 100);
    const fmt = (val) => (isUs ? `${unit}${val.toFixed(2)}` : `${Math.round(val).toLocaleString()}${unitSuffix}`);

    document.getElementById("lev-res-breakeven").textContent = fmt(breakevenPrice);
    document.getElementById("lev-res-breakeven-pct").textContent = `+${breakevenPct.toFixed(2)}% 상승 필요`;

    const riskBadge = document.getElementById("lev-sim-risk-badge");
    const gaugeBar = document.getElementById("lev-gauge-bar");
    const gaugeText = document.getElementById("lev-gauge-text");
    const verdict = document.getElementById("lev-sim-verdict");

    if (loanAmount === 0) {
      document.getElementById("lev-res-liq").textContent = "없음 (현금 100%)";
      document.getElementById("lev-res-drop").textContent = "반대매매 위험 없음";
      riskBadge.className = "lev-risk-badge lev-pill-emerald";
      riskBadge.textContent = "안전 (현금 100%)";
      gaugeBar.style.width = "100%";
      gaugeText.textContent = "강제 청산 위험 없음";
      verdict.innerHTML = `신용융자를 사용하지 않은 <strong>순수 현금 투자</strong> 상태입니다.`;
      return;
    }

    const requiredCollateral = loanAmount * (maintenanceRatio / 100);
    const liquidationPrice = price * (requiredCollateral / totalInvest);
    const dropMarginPct = ((liquidationPrice - price) / price) * 100;

    if (liquidationPrice >= price) {
      document.getElementById("lev-res-liq").textContent = `${fmt(price)} 이상`;
      document.getElementById("lev-res-drop").textContent = "즉시 담보부족";
      riskBadge.className = "lev-risk-badge lev-pill-rose";
      riskBadge.textContent = "매수 불가 / 즉시 반대매매";
      gaugeBar.style.width = "5%";
      gaugeText.textContent = "담보유지비율 미달";
      verdict.innerHTML = `대출 비중이 높아 매수 직후부터 담보유지비율(${maintenanceRatio}%)을 충족하지 못합니다.`;
      return;
    }

    document.getElementById("lev-res-liq").textContent = fmt(liquidationPrice);
    document.getElementById("lev-res-drop").textContent = `현재가 대비 ${dropMarginPct.toFixed(1)}%`;

    const marginAbs = Math.abs(dropMarginPct);
    const gaugePct = Math.min(100, Math.max(8, (marginAbs / 60) * 100));
    gaugeBar.style.width = `${gaugePct}%`;

    if (marginAbs < 20) {
      riskBadge.className = "lev-risk-badge lev-pill-rose";
      riskBadge.textContent = "고위험 · 반대매매 임박";
      gaugeText.textContent = `단 ${marginAbs.toFixed(1)}% 하락 시 강제 청산`;
    } else if (marginAbs < 35) {
      riskBadge.className = "lev-risk-badge lev-pill-amber";
      riskBadge.textContent = "주의 구간";
      gaugeText.textContent = `${marginAbs.toFixed(1)}% 하락 시 강제 청산`;
    } else {
      riskBadge.className = "lev-risk-badge lev-pill-emerald";
      riskBadge.textContent = "상대적 양호";
      gaugeText.textContent = `${marginAbs.toFixed(1)}% 하락 여유폭`;
    }

    verdict.innerHTML = `연간 이자 약 <strong>${annualInterest.toFixed(1)}만 원</strong> 발생 · 1년 보유 시 최소 <strong>+${breakevenPct.toFixed(2)}%</strong> 올라야 본전이며, <strong>${fmt(liquidationPrice)} (${dropMarginPct.toFixed(1)}%)</strong> 도달 시 반대매매가 발동됩니다.`;
  }

  async function loadOverview() {
    statusEl.textContent = "⏳ 실시간 KOSPI·종목 시세 및 변동성 수집 중...";
    try {
      const res = await fetch("/api/leverage/overview");
      const data = await res.json();
      if (!res.ok) throw new Error((data.errors && data.errors[0]) || "데이터 로드 실패");

      renderCharts(data.macro);
      stocksList = data.stocks || [];
      if (stocksList.length > 0 && !stocksList.some((s) => s.code === selectedCode)) {
        selectedCode = stocksList[0].code;
      }
      selectStock(selectedCode, false);

      const kospiTxt = data.macro.is_live_kospi
        ? `✅ FDR 실시간 KOSPI (${data.macro.latest_kospi?.toLocaleString()} pt) · 주요 6종목 시세 연동 완료`
        : "ℹ️ KOSPI 참조 데이터 표시 중";
      statusEl.textContent = kospiTxt;
    } catch (err) {
      console.error("[LEVERAGE] Overview error:", err);
      statusEl.textContent = `⚠️ 데이터 로드 오류: ${err.message}`;
    }
  }

  async function sendQaQuery(queryText) {
    if (!queryText) return;
    const code = selectedCode === "custom" ? "005930" : selectedCode;
    appendChat("user", queryText);
    const loadingBubble = appendChat("ai", "⏳ 실시간 종목 데이터와 시뮬레이터 조건을 분석 중입니다...");

    try {
      const res = await fetch("/api/leverage/qa", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          code,
          query: queryText,
          question: queryText,
          sim: getSimParams(),
          conversation_id: levConversationId,
        }),
      });
      const contentType = res.headers.get("content-type") || "";
      if (!contentType.includes("application/json")) {
        throw new Error(`서버가 JSON 대신 HTML을 반환했습니다 (HTTP ${res.status}). Flask 서버를 재시작해 주세요.`);
      }
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status} 분석 실패`);

      if (data.conversation_id) levConversationId = data.conversation_id;
      if (data.ai_error) {
        console.warn("[LEVERAGE QA] Dify AI 폴백 발생:", data.ai_error);
      }

      const answerText = data.answer_markdown || data.answer || "";
      if (typeof marked !== "undefined" && marked.parse) {
        loadingBubble.classList.add("markdown-body");
        loadingBubble.innerHTML = marked.parse(answerText);
      } else {
        loadingBubble.textContent = answerText;
      }
      chatMessages.scrollTop = chatMessages.scrollHeight;
    } catch (err) {
      console.error("[LEVERAGE QA] 요청 오류:", err);
      loadingBubble.textContent = `⚠️ 오류: ${err.message}`;
    }
  }

  // 이벤트 바인딩 (tab-leverage가 기본 활성 탭이므로 초기 로드 시 즉시 데이터 수집)
  if (!initialized) {
    initialized = true;
    loadOverview();
  }

  tabBtn.addEventListener("click", () => {
    if (!initialized) {
      initialized = true;
      loadOverview();
    }
  });

  refreshBtn.addEventListener("click", loadOverview);

  simSelect.addEventListener("change", () => {
    const val = simSelect.value;
    if (val === "custom") {
      selectedCode = "custom";
      renderStocks();
      calculateSimulation();
    } else {
      selectStock(val, false);
    }
  });

  [simPriceInput, ownSlider, loanSlider, rateInput, maintInput].forEach((el) => {
    el.addEventListener("input", calculateSimulation);
  });

  searchForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const q = stockInput.value.trim();
    if (!q) return;

    const btn = document.getElementById("lev-search-btn");
    btn.disabled = true;
    btn.textContent = "조회 중";
    try {
      const res = await fetch("/api/leverage/stock", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code: q }),
      });
      const stock = await res.json();
      if (!res.ok || !stock.code) throw new Error(stock.error || "종목 조회 실패");

      const existingIdx = stocksList.findIndex((s) => s.code === stock.code);
      if (existingIdx >= 0) {
        stocksList[existingIdx] = stock;
      } else {
        stocksList.unshift(stock);
      }
      selectStock(stock.code, true);
      stockInput.value = "";
    } catch (err) {
      appendChat("ai", `⚠️ 종목 조회 실패: ${escapeHtml(err.message)}`);
    } finally {
      btn.disabled = false;
      btn.textContent = "조회";
    }
  });

  chatForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const q = chatInput.value.trim();
    if (!q) return;
    chatInput.value = "";
    sendQaQuery(q);
  });

  document.querySelectorAll("#tab-leverage .lev-quick-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const q = btn.getAttribute("data-q");
      if (q) sendQaQuery(q);
    });
  });
});
