/**
 * [탭 5] 예금 유지 vs 5대 자산 레버리지(빚투) 의사결정 시뮬레이터
 */

document.addEventListener("DOMContentLoaded", () => {
  const assetSelect = document.getElementById("dep-asset-select");
  if (!assetSelect) return;

  const tabBtn = document.querySelector('.tab-btn[data-tab="tab-deposit-sim"]');
  const equityInput = document.getElementById("dep-equity-input");
  const levRange = document.getElementById("dep-lev-range");
  const loanRateInput = document.getElementById("dep-loan-rate-input");
  const depRateInput = document.getElementById("dep-rate-input");

  const chatBox = document.getElementById("dep-chat-box");
  const chatForm = document.getElementById("dep-chat-form");
  const questionInput = document.getElementById("dep-user-question");

  let compareChart = null;
  let bokTrendChart = null;
  let bokLoaded = false;
  let latestBok = { date: "2026-11", base_rate: 3.25, deposit_rate: 3.60, loan_rate: 5.45 };
  let depConversationId = "";

  const kpiModal = document.getElementById("dep-kpi-modal");
  const kpiModalTitle = document.getElementById("dep-kpi-modal-title");
  const kpiModalBody = document.getElementById("dep-kpi-modal-body");
  const kpiModalClose = document.getElementById("dep-kpi-modal-close");

  function openKpiModal(kpiType) {
    if (!kpiModal) return;
    const breakevenText = document.getElementById("dep-kpi-breakeven")?.textContent || "+5.85%";
    const s = getSimState();

    const explanations = {
      base: {
        title: `🏦 한국은행 기준금리 (${latestBok.base_rate.toFixed(2)}%)란?`,
        body:
          `한국은행 금융통화위원회가 물가와 경기를 조절하기 위해 결정하는 '우리나라 모든 금리의 기준점'입니다.\n\n` +
          `• 2025년 2.50%에서 단계적으로 인상되어 2026년 11월 26일 기준 ${latestBok.base_rate.toFixed(2)}%가 되었습니다.\n` +
          `• 기준금리가 오르면 은행 예금금리와 대출금리도 함께 올라, 빚투(대출 투자)의 이자 부담이 커집니다.`,
      },
      deposit: {
        title: `🛡️ 시중은행 정기예금 평균 (${latestBok.deposit_rate.toFixed(2)}%)이란?`,
        body:
          `시중은행에 돈을 안전하게 1년 맡겼을 때 받을 수 있는 평균 이자율입니다.\n\n` +
          `• 원금 손실 위험이 거의 없는 '무위험 기회비용' 역할을 합니다.\n` +
          `• 즉, 위험을 감수하고 투자한다면 최소한 정기예금 금리(연 ${latestBok.deposit_rate.toFixed(2)}%)보다는 더 벌어야 투자할 가치가 생깁니다.`,
      },
      loan: {
        title: `⚡ 가계대출 / 신용융자 평균 금리 (${latestBok.loan_rate.toFixed(2)}% ~ 9.2%)란?`,
        body:
          `은행에서 돈을 빌릴 때(가계대출 평균 연 ${latestBok.loan_rate.toFixed(2)}%)나 증권사에서 주식을 사기 위해 돈을 빌릴 때(신용융자 평균 연 9.2%) 내야 하는 이자 비용입니다.\n\n` +
          `• 투자 수익이 나든 손실이 나든 대출 이자는 매일 확정적으로 빠져나갑니다.\n` +
          `• 따라서 대출 금리보다 낮은 수익이 나면 '역마진(벌어서 이자도 못 내는 상태)'이 발생합니다.`,
      },
      breakeven: {
        title: `🎯 선택 자산 손익분기 수익률 (${breakevenText})이란?`,
        body:
          `현재 설정한 '${s.asset_name}'(대출비율 ${s.lev_pct}%, 대출금리 ${s.loan_rate}%, 예금금리 ${s.dep_rate}%) 조건에서,\n` +
          `"그냥 예금에 넣어뒀을 때의 수익 + 대출 이자 비용"을 모두 합친 것보다 더 많이 벌기 위해 필요한 최소 연간 수익률입니다.\n\n` +
          `• 이 숫자(${breakevenText})보다 자산이 덜 오르면, 위험만 안고 예금만 못 한 결과를 얻게 됩니다.`,
      },
    };

    const info = explanations[kpiType];
    if (!info) return;
    kpiModalTitle.textContent = info.title;
    kpiModalBody.textContent = info.body;
    kpiModal.style.display = "flex";
  }

  function closeKpiModal() {
    if (kpiModal) kpiModal.style.display = "none";
  }

  if (kpiModalClose) kpiModalClose.addEventListener("click", closeKpiModal);
  if (kpiModal) {
    kpiModal.addEventListener("click", (e) => {
      if (e.target === kpiModal) closeKpiModal();
    });
  }
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeKpiModal();
  });

  document.querySelectorAll(".lev-kpi-clickable").forEach((card) => {
    card.addEventListener("click", () => openKpiModal(card.getAttribute("data-kpi")));
    card.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        openKpiModal(card.getAttribute("data-kpi"));
      }
    });
  });

  function renderBokTrendChart(records) {
    if (typeof Chart === "undefined" || !records || !records.length) return;
    const canvas = document.getElementById("dep-bok-trend-chart");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (bokTrendChart) bokTrendChart.destroy();

    bokTrendChart = new Chart(ctx, {
      type: "line",
      data: {
        labels: records.map((r) => r.date),
        datasets: [
          {
            label: "한국은행 기준금리 (%)",
            data: records.map((r) => r.base_rate),
            borderColor: "#38bdf8",
            backgroundColor: "rgba(56, 189, 248, 0.12)",
            borderWidth: 2.5,
            stepped: true,
            pointRadius: 2.5,
          },
          {
            label: "시중은행 예금금리 (%)",
            data: records.map((r) => r.deposit_rate),
            borderColor: "#34d399",
            borderWidth: 2,
            tension: 0.25,
            pointRadius: 2,
          },
          {
            label: "가계대출 평균금리 (%)",
            data: records.map((r) => r.loan_rate),
            borderColor: "#fb7185",
            borderWidth: 2,
            tension: 0.25,
            pointRadius: 2,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: { position: "top", labels: { color: "#cbd5e1", boxWidth: 10, font: { size: 11 } } },
        },
        scales: {
          x: { grid: { display: false }, ticks: { color: "#94a3b8", font: { size: 10 }, maxTicksLimit: 12 } },
          y: {
            min: 2.0,
            max: 6.0,
            grid: { color: "rgba(148, 163, 184, 0.12)" },
            ticks: { color: "#cbd5e1", callback: (v) => `${v.toFixed(1)}%` },
          },
        },
      },
    });
  }

  async function loadBokRates() {
    try {
      const res = await fetch("/api/leverage/bok-rates");
      if (!res.ok) return;
      const data = await res.json();
      if (data.latest) {
        latestBok = data.latest;
        const baseEl = document.getElementById("dep-kpi-base-rate");
        const depEl = document.getElementById("dep-kpi-deposit-rate");
        const loanEl = document.getElementById("dep-kpi-loan-rate");
        const srcEl = document.getElementById("dep-bok-source");

        if (baseEl) baseEl.textContent = `${latestBok.base_rate.toFixed(2)}%`;
        if (depEl) depEl.textContent = `${latestBok.deposit_rate.toFixed(2)}%`;
        if (loanEl) loanEl.textContent = `${latestBok.loan_rate.toFixed(2)}% ~ 9.2%`;
        if (srcEl && data.source) srcEl.textContent = data.source;

        if (!bokLoaded) {
          depRateInput.value = latestBok.deposit_rate.toFixed(2);
          loanRateInput.value = latestBok.loan_rate.toFixed(2);
          bokLoaded = true;
          calculate();
        }
      }
      if (data.records) {
        renderBokTrendChart(data.records);
      }
    } catch (err) {
      console.warn("[DEPOSIT SIM] BOK 금리 CSV 로드 실패:", err);
    }
  }

  // 막대 위/아래에 수치 레이블을 직접 표시하는 Chart.js 플러그인
  const barDataLabelsPlugin = {
    id: "barDataLabels",
    afterDatasetsDraw(chart) {
      const { ctx } = chart;
      const meta = chart.getDatasetMeta(0);
      if (!meta || !meta.data) return;

      ctx.save();
      ctx.font = "bold 11px Pretendard, -apple-system, sans-serif";
      ctx.textAlign = "center";

      meta.data.forEach((bar, index) => {
        const val = Number(chart.data.datasets[0].data[index]);
        const label = `${val >= 0 ? "+" : ""}${val.toFixed(1)}만`;
        ctx.fillStyle = val >= 0 ? "#e2e8f0" : "#fda4af";
        const yPos = val >= 0 ? bar.y - 6 : bar.y + 13;
        ctx.fillText(label, bar.x, yPos);
      });
      ctx.restore();
    },
  };

  function getSimState() {
    const opt = assetSelect.options[assetSelect.selectedIndex];
    return {
      asset_name: opt.text.split(" (")[0],
      asset_ret: parseFloat(opt.dataset.ret) || 8.5,
      asset_mdd: parseFloat(opt.dataset.mdd) || -35,
      equity: Math.max(100, parseFloat(equityInput.value) || 1000),
      lev_pct: Math.max(0, parseFloat(levRange.value) || 0),
      loan_rate: Math.max(0, parseFloat(loanRateInput.value) || 6.5),
      dep_rate: Math.max(0, parseFloat(depRateInput.value) || 3.1),
    };
  }

  function calculate() {
    const s = getSimState();
    const debt = s.equity * (s.lev_pct / 100);
    const totalInvest = s.equity + debt;

    document.getElementById("dep-lev-label").textContent = `${s.lev_pct}% (${Math.round(debt).toLocaleString()}만 원 차입)`;

    const depProfit = s.equity * (s.dep_rate / 100);
    document.getElementById("dep-res-profit").textContent = `+${depProfit.toFixed(1)}만 원`;
    document.getElementById("dep-res-desc").textContent = `원금 손실 위험 0%. 1년 뒤 ${(s.equity + depProfit).toFixed(1)}만 원 확정 보유.`;

    const grossProfit = totalInvest * (s.asset_ret / 100);
    const interestCost = debt * (s.loan_rate / 100);
    const netProfit = grossProfit - interestCost;
    const netRoi = (netProfit / s.equity) * 100;

    const mddLoss = totalInvest * (s.asset_mdd / 100) - interestCost;
    const mddRoi = (mddLoss / s.equity) * 100;

    const breakevenRet = ((depProfit + interestCost) / totalInvest) * 100;
    document.getElementById("dep-kpi-breakeven").textContent = `+${breakevenRet.toFixed(2)}%`;

    const levEl = document.getElementById("dep-lev-profit");
    levEl.textContent = `${netProfit >= 0 ? "+" : ""}${netProfit.toFixed(1)}만 원 (${netRoi >= 0 ? "+" : ""}${netRoi.toFixed(1)}%)`;
    levEl.className = netProfit >= depProfit ? "lev-text-sky" : "lev-text-rose";

    document.getElementById("dep-lev-desc").textContent =
      `과거 평균(${s.asset_ret}%) 시 이자 ${interestCost.toFixed(1)}만 원 차감 후 순이익 · 최대낙폭(${s.asset_mdd}%) 시 원금 대비 ${mddRoi.toFixed(1)}% (${mddLoss.toFixed(1)}만 원)`;

    updateChart(s.asset_name, depProfit, netProfit, mddLoss);
  }

  function updateChart(assetName, depProfit, netProfit, mddLoss) {
    if (typeof Chart === "undefined") return;
    const canvas = document.getElementById("dep-compare-chart");
    if (!canvas) return;

    const values = [
      Number(depProfit.toFixed(1)),
      Number(netProfit.toFixed(1)),
      Number(mddLoss.toFixed(1)),
    ];
    const labels = [
      "예금 유지 (확정)",
      `${assetName} 레버리지 (평균수익)`,
      `${assetName} 레버리지 (최대낙폭)`,
    ];
    const maxVal = Math.max(...values, 0);
    const minVal = Math.min(...values, 0);
    const padTop = Math.max(20, Math.abs(maxVal) * 0.22);
    const padBottom = Math.max(20, Math.abs(minVal) * 0.18);

    if (compareChart) {
      compareChart.data.labels = labels;
      compareChart.data.datasets[0].data = values;
      compareChart.options.scales.y.suggestedMax = Math.ceil(maxVal + padTop);
      compareChart.options.scales.y.suggestedMin = Math.floor(minVal - padBottom);
      compareChart.update();
      return;
    }

    const ctx = canvas.getContext("2d");
    compareChart = new Chart(ctx, {
      type: "bar",
      data: {
        labels,
        datasets: [
          {
            label: "1년 후 순손익 (만 원)",
            data: values,
            backgroundColor: ["#10b981", "#8b5cf6", "#ef4444"],
            borderRadius: 7,
            barPercentage: 0.55,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        layout: { padding: { top: 22, bottom: 18 } },
        plugins: { legend: { display: false } },
        scales: {
          x: { grid: { display: false }, ticks: { color: "#cbd5e1", font: { size: 11 } } },
          y: {
            beginAtZero: true,
            suggestedMax: Math.ceil(maxVal + padTop),
            suggestedMin: Math.floor(minVal - padBottom),
            grid: { color: "rgba(148, 163, 184, 0.12)" },
            ticks: { color: "#cbd5e1", callback: (v) => `${v}만` },
            title: { display: true, text: "순손익 (만 원)", color: "#94a3b8" },
          },
        },
      },
      plugins: [barDataLabelsPlugin],
    });
  }

  function appendBubble(sender, text, isMarkdown = false) {
    const div = document.createElement("div");
    div.className = `chat-bubble ${sender}-bubble`;
    if (sender === "ai" && isMarkdown && typeof marked !== "undefined" && marked.parse) {
      div.classList.add("markdown-body");
      div.innerHTML = marked.parse(text);
    } else {
      div.textContent = text;
    }
    chatBox.appendChild(div);
    chatBox.scrollTop = chatBox.scrollHeight;
    return div;
  }

  async function sendQuestion(qText) {
    const q = (qText || "").trim();
    if (!q) return;
    const s = getSimState();

    appendBubble("user", q);
    const loading = appendBubble("ai", "⏳ 시뮬레이션 조건과 AI 분석을 처리 중입니다...");

    try {
      const res = await fetch("/api/leverage/deposit-qa", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: q,
          message: q,
          conversation_id: depConversationId,
          ...s,
        }),
      });
      const contentType = res.headers.get("content-type") || "";
      if (!contentType.includes("application/json")) {
        throw new Error(`서버가 JSON 대신 HTML을 반환했습니다 (HTTP ${res.status}). Flask 서버를 재시작해 주세요.`);
      }
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status} 진단 실패`);

      if (data.conversation_id) depConversationId = data.conversation_id;
      if (data.ai_error) {
        console.warn("[DEPOSIT SIM QA] Dify AI 폴백 발생:", data.ai_error);
      }

      if (typeof marked !== "undefined" && marked.parse) {
        loading.classList.add("markdown-body");
        loading.innerHTML = marked.parse(data.answer || "");
      } else {
        loading.textContent = data.answer || "";
      }
      chatBox.scrollTop = chatBox.scrollHeight;
    } catch (err) {
      console.error("[DEPOSIT SIM QA] 요청 오류:", err);
      loading.textContent = `⚠️ 오류: ${err.message}`;
    }
  }

  // 탭 5로 전환될 때 숨겨진 캔버스 크기를 재계산하고 차트를 다시 그림
  if (tabBtn) {
    tabBtn.addEventListener("click", () => {
      requestAnimationFrame(() => {
        calculate();
        if (compareChart) compareChart.resize();
        if (bokTrendChart) bokTrendChart.resize();
      });
    });
  }

  [assetSelect, equityInput, levRange, loanRateInput, depRateInput].forEach((el) => {
    el.addEventListener("input", calculate);
    el.addEventListener("change", calculate);
  });

  chatForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const q = questionInput.value.trim();
    if (!q) return;
    questionInput.value = "";
    sendQuestion(q);
  });

  document.querySelectorAll(".dep-preset-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const q = btn.getAttribute("data-q");
      if (q) sendQuestion(q);
    });
  });

  async function loadFdrAssets() {
    const grid = document.getElementById("dep-fdr-assets-grid");
    try {
      const res = await fetch("/api/leverage/assets");
      if (!res.ok) return;
      const data = await res.json();
      const assets = data.assets || [];
      if (!assets.length) return;

      if (grid) {
        grid.innerHTML = "";
        assets.forEach((a) => {
          const card = document.createElement("a");
          card.href = a.url;
          card.target = "_blank";
          card.rel = "noopener";
          card.className = "lev-chip-card";
          card.style.textDecoration = "none";
          const cagrText = a.cagr !== null ? `${a.cagr >= 0 ? "+" : ""}${a.cagr}%` : "-";
          const mddText = a.mdd !== null ? `${a.mdd}%` : "-";
          const cagrCls = a.cagr !== null && a.cagr >= 0 ? "lev-text-emerald" : "lev-text-rose";
          card.innerHTML = `
            <div class="lev-chip-top">
              <span>${a.label}</span>
              <span class="lev-risk-pill lev-pill-amber">${a.category}</span>
            </div>
            <div class="lev-chip-mid">
              <strong class="${cagrCls}">연 ${cagrText}</strong>
              <span class="lev-text-rose">MDD ${mddText}</span>
            </div>
            <div class="lev-chip-sub">5년 실측 · 클릭해 시세 원자료 확인 ↗</div>
          `;
          grid.appendChild(card);
        });
      }

      // 5대 자산 드롭다운을 실측 CAGR·MDD로 업데이트 (국내/미국 대표 자산 반영)
      const byKey = Object.fromEntries(assets.map((a) => [a.key, a]));
      const mapping = [
        { val: "stock", item: byKey.stock_us || byKey.stock_kr, name: "미국 S&P500·주식" },
        { val: "reits", item: byKey.reits_us || byKey.reits_kr, name: "부동산 리츠(VNQ)" },
        { val: "gold", item: byKey.gold, name: "금 현물·ETF(GLD)" },
        { val: "bond", item: byKey.bond, name: "국고채 10년(148070)" },
        { val: "coin", item: byKey.coin, name: "비트코인(BTC-USD)" },
      ];
      mapping.forEach(({ val, item, name }) => {
        if (!item || item.cagr === null || item.mdd === null) return;
        const opt = assetSelect.querySelector(`option[value="${val}"]`);
        if (opt) {
          opt.dataset.ret = item.cagr;
          opt.dataset.mdd = item.mdd;
          opt.textContent = `${name} (5년 연 ${item.cagr >= 0 ? "+" : ""}${item.cagr}% / MDD ${item.mdd}%)`;
        }
      });
      calculate();
    } catch (err) {
      console.warn("[DEPOSIT SIM] FDR 7대 자산 로드 실패:", err);
    }
  }

  calculate();
  loadBokRates();
  loadFdrAssets();
});
