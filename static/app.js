/**
 * 나의 투자도우미 (My Investment Assistant) - Vanilla JavaScript
 * - 탭 1: 종목 심층분석 채팅 (Dify 종목분석 챗봇 + 증권사 수석 애널리스트 프롬프트 + 마크다운 렌더링)
 * - 탭 2: 포트폴리오 리밸런싱 (100% Python Monte Carlo 시뮬레이션 + Chart.js 도넛 차트)
 * - 탭 3: 기술지표 차트 & 채팅 (FDR 1년 데이터 + 지표 계산 + Dify 마크다운 해석 챗봇)
 * - /test: 기존 1차 단독 수집기 화면 완벽 호환
 */

document.addEventListener("DOMContentLoaded", () => {
  console.log("[PAGE] 페이지 로드 완료");

  // ==========================================================================
  // 0. 공통 마크다운 및 화폐 포맷 헬퍼
  // ==========================================================================
  function renderMarkdown(text) {
    if (!text) return "";
    if (typeof marked !== "undefined" && marked.parse) {
      try {
        return marked.parse(text);
      } catch (err) {
        console.warn("Markdown parse error:", err);
        return escapeHtml(text);
      }
    }
    return escapeHtml(text);
  }

  function appendChatMessage(container, text, sender = "ai") {
    const bubble = document.createElement("div");
    bubble.className = `chat-bubble ${sender}-bubble`;
    if (sender === "ai") {
      bubble.classList.add("markdown-body");
      bubble.innerHTML = renderMarkdown(text);
    } else {
      bubble.textContent = text;
    }
    container.appendChild(bubble);
    container.scrollTop = container.scrollHeight;
    return bubble;
  }

  function updateChatBubble(bubble, text) {
    bubble.classList.add("markdown-body");
    bubble.innerHTML = renderMarkdown(text);
  }

  function formatCurrencyKRW(val) {
    if (val === null || val === undefined) return "-";
    const num = Number(val);
    if (isNaN(num)) return "-";
    const absNum = Math.abs(num);
    const jo = Math.floor(absNum / 1000000000000);
    const eok = Math.floor((absNum % 1000000000000) / 100000000);
    let result = "";
    if (jo > 0) result += `${jo.toLocaleString()}조 `;
    if (eok > 0) result += `${eok.toLocaleString()}억`;
    if (!result) result = `${absNum.toLocaleString()}원`;
    else result += "원";
    return num < 0 ? `-${result}` : result;
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  // ==========================================================================
  // 1. 공통: 3개 탭 전환 제어 및 종목 동기화 공유 상태
  // ==========================================================================
  const tabBtns = document.querySelectorAll(".tab-btn");
  const tabContents = document.querySelectorAll(".tab-content");

  // 탭 간 실시간 공유되는 활성 종목 정보
  let sharedSelectedStock = { code: "", name: "" };

  tabBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.getAttribute("data-tab");
      const tabName = btn.textContent.trim();

      tabBtns.forEach((b) => b.classList.remove("active"));
      tabContents.forEach((c) => c.classList.remove("active"));

      btn.classList.add("active");
      const targetContent = document.getElementById(targetId);
      if (targetContent) targetContent.classList.add("active");

      console.log(`[TAB] 탭 전환 (${tabName})`);

      // 탭 3으로 이동 시, 탭 1에서 선택/분석된 종목이 있으면 자동 연동
      if (targetId === "tab-tech" && sharedSelectedStock.code) {
        if (currentTechCode !== sharedSelectedStock.code) {
          if (techCodeInput) techCodeInput.value = sharedSelectedStock.code;
          executeTechSearch(sharedSelectedStock.code);
          const syncBadge = document.getElementById("tech-sync-badge");
          if (syncBadge) {
            syncBadge.textContent = `🔗 탭 1 분석 종목(${sharedSelectedStock.name || sharedSelectedStock.code})과 실시간 연동됨`;
            syncBadge.style.display = "inline-block";
          }
        }
      }
    });
  });

  // ==========================================================================
  // 2. 탭 1: 종목 심층분석 채팅 (Dify 종목분석 챗봇 연동)
  // ==========================================================================
  const analysisForm = document.getElementById("analysis-form");
  const analysisCodeInput = document.getElementById("analysis-code-input");
  const analysisBtn = document.getElementById("analysis-btn");
  const analysisLoading = document.getElementById("analysis-loading");
  const analysisResultArea = document.getElementById("analysis-result-area");
  const analysisChatMessages = document.getElementById("analysis-chat-messages");
  const analysisFollowupForm = document.getElementById("analysis-followup-form");
  const analysisUserQuery = document.getElementById("analysis-user-query");
  const quickBtnsAnalysis = document.querySelectorAll(".quick-btn-analysis");

  let currentAnalysisCode = "";
  let currentAnalysisConvId = "";

  if (analysisForm) {
    quickBtnsAnalysis.forEach((btn) => {
      btn.addEventListener("click", () => {
        const code = btn.getAttribute("data-code");
        if (analysisCodeInput) analysisCodeInput.value = code;
        executeAnalysis(code);
      });
    });

    analysisForm.addEventListener("submit", (e) => {
      e.preventDefault();
      const code = analysisCodeInput.value.trim();
      if (code) executeAnalysis(code);
    });

    if (analysisFollowupForm) {
      analysisFollowupForm.addEventListener("submit", (e) => {
        e.preventDefault();
        const query = analysisUserQuery.value.trim();
        if (!query || !currentAnalysisCode) return;

        appendChatMessage(analysisChatMessages, query, "user");
        analysisUserQuery.value = "";
        sendAnalysisFollowupQuery(currentAnalysisCode, query, currentAnalysisConvId);
      });
    }
  }

  async function executeAnalysis(code) {
    currentAnalysisCode = code;
    currentAnalysisConvId = "";
    console.log(`[SEARCH] 데이터 수집 및 전문가 심층분석 시작 (탭1 종목: ${code})`);

    if (analysisLoading) analysisLoading.style.display = "block";
    if (analysisBtn) analysisBtn.disabled = true;
    if (analysisResultArea) analysisResultArea.style.display = "none";
    if (analysisChatMessages) analysisChatMessages.innerHTML = "";

    try {
      const defaultQuery = `${code} 종목의 가치평가 및 최근 실적 추이를 분석해줘.`;
      const response = await fetch("/api/chat/analysis", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code: code, query: defaultQuery, conversation_id: "" })
      });

      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "분석 요청에 실패했습니다.");

      const resolvedCode = data.code || code;
      currentAnalysisCode = resolvedCode;
      currentAnalysisConvId = data.conversation_id || "";
      console.log(`[DIFY] Dify AI 종목분석 응답 수신 완료 (code: ${resolvedCode}, conv_id: ${currentAnalysisConvId})`);

      // 탭 간 활성 종목 상태 동기화
      sharedSelectedStock.code = resolvedCode;
      sharedSelectedStock.name = data.stock_data?.name || resolvedCode;
      const syncBtnStockName = document.getElementById("sync-btn-stock-name");
      if (syncBtnStockName) syncBtnStockName.textContent = sharedSelectedStock.name;
      if (techCodeInput) techCodeInput.value = sharedSelectedStock.name || resolvedCode;

      // 1. 좌측 근거 데이터 패널 렌더링 (테스트 버전 이상의 고가독성)
      renderEvidencePanel(data.stock_data || {});

      // 1-1. 연관 분야 및 그룹 계열사 목록 쫘르륵 렌더링
      renderRelatedStocksChips(data.related_stocks || data.stock_data?.related_stocks, "analysis");

      // 2. 우측 Dify AI 수석 애널리스트 분석 리포트 마크다운 렌더링
      appendChatMessage(analysisChatMessages, data.answer || "분석 리포트를 불러오지 못했습니다.", "ai");

      if (analysisResultArea) analysisResultArea.style.display = "grid";
    } catch (err) {
      console.error(`[ERROR] 화면 처리 오류 발생: ${err.message}`);
      alert(`오류: ${err.message}`);
    } finally {
      if (analysisLoading) analysisLoading.style.display = "none";
      if (analysisBtn) analysisBtn.disabled = false;
    }
  }

  async function sendAnalysisFollowupQuery(code, query, convId) {
    const loadingBubble = appendChatMessage(analysisChatMessages, "애널리스트 AI가 추가 답변을 작성하는 중입니다...", "ai");
    try {
      const response = await fetch("/api/chat/analysis", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code: code, query: query, conversation_id: convId })
      });
      const data = await response.json();
      currentAnalysisConvId = data.conversation_id || currentAnalysisConvId;
      updateChatBubble(loadingBubble, data.answer || "응답이 없습니다.");
    } catch (err) {
      updateChatBubble(loadingBubble, `오류가 발생했습니다: ${err.message}`);
    }
  }

  function renderEvidencePanel(stockData) {
    const snap = stockData.snapshot || {};

    // 1. 스냅샷 메트릭 렌더링
    const nameEl = document.getElementById("ev-stock-name");
    const codeEl = document.getElementById("ev-stock-code");
    const priceEl = document.getElementById("ev-price");
    const rateEl = document.getElementById("ev-rate");
    const mcapEl = document.getElementById("ev-market-cap");
    const perEl = document.getElementById("ev-per");
    const pbrEl = document.getElementById("ev-pbr");

    if (nameEl) nameEl.textContent = stockData.name || "-";
    if (codeEl) codeEl.textContent = stockData.code || "-";
    if (priceEl) priceEl.textContent = snap.current_price !== null && snap.current_price !== undefined ? `${snap.current_price.toLocaleString()}원` : "-";

    const rate = snap.change_rate;
    if (rateEl) {
      if (rate !== null && rate !== undefined) {
        rateEl.textContent = `${rate > 0 ? "+" : ""}${rate}%`;
        rateEl.style.color = rate > 0 ? "var(--stock-up)" : (rate < 0 ? "var(--stock-down)" : "inherit");
      } else {
        rateEl.textContent = "-";
      }
    }

    if (mcapEl) mcapEl.textContent = formatCurrencyKRW(snap.market_cap);
    if (perEl) perEl.textContent = snap.per !== null && snap.per !== undefined ? `${snap.per}배` : "-";
    if (pbrEl) pbrEl.textContent = snap.pbr !== null && snap.pbr !== undefined ? `${snap.pbr}배` : "-";

    // KOSPI 벤치마크 지표 렌더링
    const bench = stockData.benchmark || {};
    const alphaEl = document.getElementById("ev-alpha");
    const betaEl = document.getElementById("ev-beta");
    const perPbrCombinedEl = document.getElementById("ev-per-pbr-combined");

    if (perPbrCombinedEl) {
      const perStr = snap.per !== null && snap.per !== undefined ? `${snap.per}배` : "-";
      const pbrStr = snap.pbr !== null && snap.pbr !== undefined ? `${snap.pbr}배` : "-";
      perPbrCombinedEl.textContent = `${perStr} / ${pbrStr}`;
    }

    if (alphaEl) {
      if (bench.excess_return !== undefined && bench.excess_return !== null) {
        const sign = bench.excess_return > 0 ? "+" : "";
        alphaEl.textContent = `${sign}${bench.excess_return}%p`;
        alphaEl.style.color = bench.excess_return > 0 ? "var(--stock-up)" : (bench.excess_return < 0 ? "var(--stock-down)" : "inherit");
      } else {
        alphaEl.textContent = "-";
      }
    }

    if (betaEl) {
      if (bench.beta !== undefined && bench.beta !== null) {
        betaEl.textContent = `${bench.beta} (${bench.beta > 1 ? "고베타" : "저베타"})`;
      } else {
        betaEl.textContent = "-";
      }
    }

    // 2. 4개년 실적분석 테이블 렌더링
    const headerRow = document.getElementById("ev-financial-header-row");
    const rowRev = document.getElementById("ev-row-revenue");
    const rowOp = document.getElementById("ev-row-operating-income");
    const rowRoe = document.getElementById("ev-row-roe");

    if (headerRow && rowRev && rowOp && rowRoe) {
      headerRow.innerHTML = "<th>항목</th>";
      rowRev.innerHTML = "<td class='row-label'>매출액</td>";
      rowOp.innerHTML = "<td class='row-label'>영업이익</td>";
      rowRoe.innerHTML = "<td class='row-label'>ROE</td>";

      const financials = stockData.financials || [];
      if (financials.length > 0) {
        financials.forEach((f) => {
          const th = document.createElement("th");
          th.innerHTML = `${escapeHtml(f.period || "")}${f.is_consensus ? " <span class='consensus-tag'>(E)</span>" : ""}`;
          headerRow.appendChild(th);

          const tdRev = document.createElement("td");
          tdRev.textContent = formatCurrencyKRW(f.revenue);
          rowRev.appendChild(tdRev);

          const tdOp = document.createElement("td");
          tdOp.textContent = formatCurrencyKRW(f.operating_income);
          if (f.operating_income < 0) tdOp.style.color = "var(--stock-down)";
          rowOp.appendChild(tdOp);

          const tdRoe = document.createElement("td");
          tdRoe.textContent = f.roe !== null && f.roe !== undefined ? `${f.roe}%` : "-";
          rowRoe.appendChild(tdRoe);
        });
      } else {
        const th = document.createElement("th");
        th.textContent = "데이터 없음";
        headerRow.appendChild(th);
        rowRev.appendChild(document.createElement("td"));
        rowOp.appendChild(document.createElement("td"));
        rowRoe.appendChild(document.createElement("td"));
      }
    }

    // 3. 최신 뉴스 5선 렌더링
    const newsList = document.getElementById("ev-news-list");
    if (newsList) {
      newsList.innerHTML = "";
      const news = stockData.news || [];
      if (news.length > 0) {
        news.slice(0, 5).forEach((n) => {
          const item = document.createElement("div");
          item.className = "mini-news-item";
          item.innerHTML = `
            <a class="mini-news-title" href="${n.url}" target="_blank" rel="noopener noreferrer">${escapeHtml(n.title)}</a>
            <div class="mini-news-meta">
              <span>${escapeHtml(n.source || "뉴스")}</span> • <span>${escapeHtml(n.published || "")}</span>
            </div>
            ${n.description ? `<p class="mini-news-snippet">${escapeHtml(n.description.substring(0, 80))}...</p>` : ""}
          `;
          newsList.appendChild(item);
        });
      } else {
        newsList.innerHTML = "<div style='color: var(--text-muted); font-size: 0.85rem; padding: 10px 0;'>수집된 관련 뉴스가 없습니다.</div>";
      }
    }
  }

  // ==========================================================================
  // 3. 탭 2: 리밸런싱 도우미 (100% Python 몬테카를로 계산 + Chart.js)
  // ==========================================================================
  const rebalanceForm = document.getElementById("rebalance-form");
  const rebalanceCodesInput = document.getElementById("rebalance-codes-input");
  const rebalanceInvestmentInput = document.getElementById("rebalance-investment-input");
  const rebalanceBtn = document.getElementById("rebalance-btn");
  const rebalanceLoading = document.getElementById("rebalance-loading");
  const rebalanceResultArea = document.getElementById("rebalance-result-area");
  const maxSharpeMetrics = document.getElementById("max-sharpe-metrics");
  const rebalanceAllocationTbody = document.getElementById("rebalance-allocation-tbody");
  const minVolSummary = document.getElementById("min-vol-summary");

  let rebalanceChartInstance = null;

  if (rebalanceForm) {
    rebalanceForm.addEventListener("submit", async (e) => {
      e.preventDefault();

      const rawCodes = rebalanceCodesInput.value;
      const codes = rawCodes.split(",").map((s) => s.trim()).filter(Boolean);
      const totalInvestment = parseFloat(rebalanceInvestmentInput.value) || 10000000;

      if (codes.length < 2) {
        alert("리밸런싱을 위해 최소 2개 이상의 종목코드를 쉼표로 구분하여 입력해주세요.");
        return;
      }

      console.log(`[SEARCH] 몬테카를로 계산 시작 (탭2 리밸런싱: ${codes.join(", ")}, ${totalInvestment}원)`);

      rebalanceLoading.style.display = "block";
      rebalanceBtn.disabled = true;
      rebalanceResultArea.style.display = "none";

      try {
        const response = await fetch("/api/quant/rebalance", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ codes: codes, total_investment: totalInvestment })
        });

        const data = await response.json();
        if (!response.ok || (data.errors && data.errors.length > 0 && !data.max_sharpe?.allocations)) {
          throw new Error((data.errors && data.errors[0]) || "리밸런싱 계산에 실패했습니다.");
        }

        const ms = data.max_sharpe || {};
        maxSharpeMetrics.textContent = `기대 연수익률: ${ms.expected_annual_return_pct}% | 연간 변동성: ${ms.annual_volatility_pct}% | Sharpe: ${ms.sharpe_ratio}`;

        rebalanceAllocationTbody.innerHTML = "";
        const allocations = ms.allocations || [];
        const labels = [];
        const chartValues = [];
        const chartColors = ["#2563eb", "#0d9488", "#f59e0b", "#ec4899", "#8b5cf6", "#10b981"];

        allocations.forEach((item) => {
          const tr = document.createElement("tr");
          tr.innerHTML = `
            <td style="text-align: left;"><strong>${item.code}</strong></td>
            <td><span class="badge-highlight">${item.weight_pct}%</span></td>
            <td><strong>${item.allocated_amount.toLocaleString()}원</strong></td>
          `;
          rebalanceAllocationTbody.appendChild(tr);

          labels.push(item.code);
          chartValues.push(item.weight_pct);
        });

        const mv = data.min_variance || {};
        const mvItems = (mv.allocations || []).map((a) => `${a.code}: ${a.weight_pct}%`).join(", ");
        minVolSummary.textContent = `가장 위험(출렁임)을 낮춘 포트폴리오 (연 변동성 ${mv.annual_volatility_pct}%, 기대수익 ${mv.expected_annual_return_pct}%): ${mvItems}`;

        renderRebalancePieChart(labels, chartValues, chartColors);

        rebalanceResultArea.style.display = "block";
        console.log("[CHART] 차트 시각화 렌더링 완료 (리밸런싱 파이 차트)");
      } catch (err) {
        console.error(`[ERROR] 화면 처리 오류 발생 (${err.message})`);
        alert(`오류: ${err.message}`);
      } finally {
        rebalanceLoading.style.display = "none";
        rebalanceBtn.disabled = false;
      }
    });
  }

  function renderRebalancePieChart(labels, dataValues, colors) {
    const ctxEl = document.getElementById("rebalance-pie-chart");
    if (!ctxEl) return;
    const ctx = ctxEl.getContext("2d");
    if (rebalanceChartInstance) {
      rebalanceChartInstance.destroy();
    }

    rebalanceChartInstance = new Chart(ctx, {
      type: "doughnut",
      data: {
        labels: labels,
        datasets: [
          {
            data: dataValues,
            backgroundColor: colors.slice(0, labels.length),
            borderWidth: 2,
            borderColor: "#1e293b"
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: true,
        plugins: {
          legend: { position: "bottom", labels: { color: "#cbd5e1", font: { size: 12, weight: "600" } } },
          tooltip: {
            callbacks: {
              label: (ctx) => ` ${ctx.label}: ${ctx.raw}%`
            }
          }
        }
      }
    });
  }

  // ==========================================================================
  // 4. 탭 3: 기술지표 차트 + 채팅 (Dify 지표해석기 챗봇 연동)
  // ==========================================================================
  const techSearchForm = document.getElementById("tech-search-form");
  const techCodeInput = document.getElementById("tech-code-input");
  const techSearchBtn = document.getElementById("tech-search-btn");
  const techLoading = document.getElementById("tech-loading");
  const techResultArea = document.getElementById("tech-result-area");
  const quickBtnsTech = document.querySelectorAll(".quick-btn-tech");

  const techStockTitle = document.getElementById("tech-stock-title");
  const techLatestClose = document.getElementById("tech-latest-close");
  const techValRsi = document.getElementById("tech-val-rsi");
  const techValMacd = document.getElementById("tech-val-macd");
  const techValBb = document.getElementById("tech-val-bb");

  const chipBtns = document.querySelectorAll(".chip-btn");
  const techChatMessages = document.getElementById("tech-chat-messages");
  const techChatForm = document.getElementById("tech-chat-form");
  const techUserQuery = document.getElementById("tech-user-query");

  let currentTechCode = "";
  let currentTechConvId = "";
  let techLineChartInstance = null;
  let rawTechChartData = null;
  let currentPeriod = "1Y";
  let newsByDateMap = {};

  if (techSearchForm) {
    quickBtnsTech.forEach((btn) => {
      btn.addEventListener("click", () => {
        const code = btn.getAttribute("data-code");
        techCodeInput.value = code;
        executeTechSearch(code);
      });
    });

    techSearchForm.addEventListener("submit", (e) => {
      e.preventDefault();
      const code = techCodeInput.value.trim();
      if (code) executeTechSearch(code);
    });

    // 빠른 질문 칩 클릭
    chipBtns.forEach((chip) => {
      chip.addEventListener("click", () => {
        if (!currentTechCode) {
          alert("먼저 상단에서 종목코드를 입력하고 지표를 계산해주세요.");
          return;
        }
        const query = chip.getAttribute("data-query");
        appendChatMessage(techChatMessages, query, "user");
        sendTechChat(currentTechCode, query, currentTechConvId);
      });
    });

    // 기술지표 직접 질문하기 폼 제출
    if (techChatForm) {
      techChatForm.addEventListener("submit", (e) => {
        e.preventDefault();
        const query = techUserQuery.value.trim();
        if (!query) return;
        if (!currentTechCode) {
          alert("먼저 상단에서 종목코드를 입력하고 지표를 계산해주세요.");
          return;
        }

        appendChatMessage(techChatMessages, query, "user");
        techUserQuery.value = "";
        sendTechChat(currentTechCode, query, currentTechConvId);
      });
    }
  }

  async function executeTechSearch(code) {
    currentTechCode = code;
    currentTechConvId = "";
    console.log(`[SEARCH] 데이터 수집/계산 요청 시작 (탭3 기술지표: ${code})`);

    techLoading.style.display = "block";
    techSearchBtn.disabled = true;
    techResultArea.style.display = "none";

    try {
      const response = await fetch("/api/quant/indicators", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code: code })
      });

      const data = await response.json();
      if (!response.ok || (data.errors && data.errors.length > 0 && !data.latest?.latest_close)) {
        throw new Error((data.errors && data.errors[0]) || "기술지표 계산 실패");
      }

      const resolvedCode = data.code || code;
      currentTechCode = resolvedCode;

      // 1. 상단 요약 카드 렌더링
      const latest = data.latest || {};
      techStockTitle.textContent = `${data.name || resolvedCode} (${resolvedCode})`;
      techLatestClose.textContent = latest.latest_close ? `${latest.latest_close.toLocaleString()}원` : "-";
      techValRsi.textContent = latest.rsi14 !== null ? `${latest.rsi14}` : "-";
      techValMacd.textContent = `MACD ${latest.macd ?? "-"} / Sig ${latest.macd_signal ?? "-"}`;
      techValBb.textContent = `${latest.bb_upper?.toLocaleString() || "-"} / ${latest.bb_mid?.toLocaleString() || "-"} / ${latest.bb_lower?.toLocaleString() || "-"}`;

      // KOSPI 벤치마크 지표 렌더링
      const bench = data.benchmark || {};
      const techAlphaEl = document.getElementById("tech-val-alpha");
      const techBetaEl = document.getElementById("tech-val-beta");
      if (techAlphaEl) {
        if (bench.excess_return !== undefined && bench.excess_return !== null) {
          const sign = bench.excess_return > 0 ? "+" : "";
          techAlphaEl.textContent = `${sign}${bench.excess_return}%p`;
          techAlphaEl.style.color = bench.excess_return > 0 ? "var(--stock-up)" : (bench.excess_return < 0 ? "var(--stock-down)" : "inherit");
        } else {
          techAlphaEl.textContent = "-";
        }
      }
      if (techBetaEl) {
        if (bench.beta !== undefined && bench.beta !== null) {
          techBetaEl.textContent = `${bench.beta} (${bench.beta > 1 ? "고베타" : "저베타"})`;
        } else {
          techBetaEl.textContent = "-";
        }
      }

      // 연관 분야 / 계열사 쫘르륵 표시
      renderRelatedStocksChips(data.related_stocks, "tech");

      // 탭 간 활성 종목 동기화
      sharedSelectedStock.code = resolvedCode;
      sharedSelectedStock.name = data.name || resolvedCode;
      const syncBtnStockName = document.getElementById("sync-btn-stock-name");
      if (syncBtnStockName) syncBtnStockName.textContent = sharedSelectedStock.name;

      // 전체 시계열 데이터 및 뉴스 일자 매핑 보관
      rawTechChartData = data.chart_data || {};
      newsByDateMap = {};
      (data.news || []).forEach((n) => {
        if (n.published) {
          const dMatch = String(n.published).match(/\d{4}[-.]\d{2}[-.]\d{2}/);
          if (dMatch) {
            const stdDate = dMatch[0].replace(/\./g, "-");
            newsByDateMap[stdDate] = n.title;
          }
        }
      });

      // 2. Chart.js 라인 차트 렌더링 (선택된 기간 기준)
      const slicedData = sliceChartDataByPeriod(rawTechChartData, currentPeriod);
      renderTechLineChart(slicedData);

      techResultArea.style.display = "block";
      console.log("[CHART] 차트 시각화 렌더링 완료 (기술지표 라인 차트)");
    } catch (err) {
      console.error(`[ERROR] 기술지표 조회 오류: ${err.message}`);
      alert(`오류: ${err.message}`);
    } finally {
      techLoading.style.display = "none";
      techSearchBtn.disabled = false;
    }
  }

  function renderTechLineChart(chartData) {
    const ctxEl = document.getElementById("tech-line-chart");
    if (!ctxEl) return;
    const ctx = ctxEl.getContext("2d");
    if (techLineChartInstance) {
      techLineChartInstance.destroy();
    }

    techLineChartInstance = new Chart(ctx, {
      type: "line",
      data: {
        labels: chartData.dates || [],
        datasets: [
          {
            label: "종가 (Close)",
            data: chartData.close || [],
            borderColor: "#38bdf8",
            borderWidth: 2.2,
            pointRadius: 0,
            fill: false
          },
          {
            label: "20일 이평 (MA20)",
            data: chartData.ma20 || [],
            borderColor: "#fbbf24",
            borderWidth: 1.6,
            pointRadius: 0,
            fill: false
          },
          {
            label: "60일 이평 (MA60)",
            data: chartData.ma60 || [],
            borderColor: "#c084fc",
            borderWidth: 1.6,
            pointRadius: 0,
            fill: false
          },
          {
            label: "120일 이평 (MA120)",
            data: chartData.ma120 || [],
            borderColor: "#94a3b8",
            borderWidth: 1.6,
            pointRadius: 0,
            fill: false
          },
          {
            label: "볼린저 상단",
            data: chartData.bb_upper || [],
            borderColor: "rgba(244, 63, 94, 0.7)",
            borderDash: [4, 4],
            borderWidth: 1.3,
            pointRadius: 0,
            fill: false
          },
          {
            label: "볼린저 하단",
            data: chartData.bb_lower || [],
            borderColor: "rgba(56, 189, 248, 0.7)",
            borderDash: [4, 4],
            borderWidth: 1.3,
            pointRadius: 0,
            fill: false
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        scales: {
          x: { 
            ticks: { color: "#94a3b8", maxTicksLimit: 12, font: { size: 11 } }, 
            grid: { color: "rgba(255, 255, 255, 0.06)", display: true } 
          },
          y: { 
            ticks: { color: "#94a3b8", font: { size: 11 } },
            grid: { color: "rgba(255, 255, 255, 0.06)" }
          }
        },
        plugins: {
          legend: { position: "top", labels: { color: "#cbd5e1", boxWidth: 12, font: { size: 11 } } },
          tooltip: {
            enabled: true,
            backgroundColor: "rgba(15, 23, 42, 0.96)",
            titleColor: "#ffffff",
            titleFont: { size: 13, weight: "bold" },
            bodyColor: "#e2e8f0",
            bodyFont: { size: 12 },
            borderColor: "rgba(56, 189, 248, 0.4)",
            borderWidth: 1,
            padding: 12,
            cornerRadius: 8,
            displayColors: true,
            callbacks: {
              title: function (items) {
                if (!items || items.length === 0) return "";
                const idx = items[0].dataIndex;
                const d = chartData.dates[idx];
                return `📅 일자: ${d}`;
              },
              label: function (ctx) {
                const label = ctx.dataset.label || "";
                const val = ctx.raw !== null && ctx.raw !== undefined ? Number(ctx.raw).toLocaleString() + "원" : "-";
                return ` ${label}: ${val}`;
              },
              afterBody: function (items) {
                if (!items || items.length === 0) return [];
                const idx = items[0].dataIndex;
                const date = chartData.dates[idx];
                const lines = [""];

                // 1. 전일 대비 증감액 및 증감률
                const pct = chartData.change_pct ? chartData.change_pct[idx] : null;
                const diff = chartData.change_val ? chartData.change_val[idx] : null;
                if (pct !== null && pct !== undefined && diff !== null && diff !== undefined) {
                  const sign = pct > 0 ? "▲ +" : (pct < 0 ? "▼ " : "- ");
                  lines.push(`📈 전일대비: ${sign}${Number(diff).toLocaleString()}원 (${pct > 0 ? "+" : ""}${pct}%)`);
                }

                // 2. 보조지표 상태 (RSI)
                const rsi = chartData.rsi14 ? chartData.rsi14[idx] : null;
                if (rsi !== null && rsi !== undefined) {
                  let rsiDesc = "";
                  if (rsi >= 70) rsiDesc = " (과매수 주의구간)";
                  else if (rsi <= 30) rsiDesc = " (과매도 반등주목)";
                  lines.push(`📊 RSI(14): ${rsi}${rsiDesc}`);
                }

                // 3. 당시 뉴스 이슈 (Serper 실시간 연계)
                const newsTitle = newsByDateMap[date];
                if (newsTitle) {
                  lines.push(`📰 당시 뉴스: ${newsTitle}`);
                }

                // 4. 시스템 감지 이벤트 (급등락 / 볼린저 돌파 등)
                const ev = chartData.events ? chartData.events[idx] : null;
                if (ev) {
                  lines.push(`⚡ 특이이슈: ${ev}`);
                }

                return lines;
              }
            }
          }
        }
      }
    });

    // 차트 생성 직후 현재 필터 체크 상태 반영
    applyChartFilters();
  }

  // ==========================================================================
  // 기간 필터 (1M / 6M / 1Y / ALL) 제어 로직
  // ==========================================================================
  function sliceChartDataByPeriod(fullData, period) {
    if (!fullData || !fullData.dates || fullData.dates.length === 0) return fullData;
    let sliceCount = fullData.dates.length;
    if (period === "1M") sliceCount = Math.min(22, fullData.dates.length);
    else if (period === "6M") sliceCount = Math.min(125, fullData.dates.length);
    else if (period === "1Y") sliceCount = Math.min(250, fullData.dates.length);
    else if (period === "ALL") sliceCount = fullData.dates.length;

    const startIdx = fullData.dates.length - sliceCount;
    const sliced = {};
    Object.keys(fullData).forEach((key) => {
      if (Array.isArray(fullData[key])) {
        sliced[key] = fullData[key].slice(startIdx);
      } else {
        sliced[key] = fullData[key];
      }
    });
    return sliced;
  }

  const periodBtns = document.querySelectorAll(".period-btn");
  periodBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      periodBtns.forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      currentPeriod = btn.getAttribute("data-period");
      if (rawTechChartData) {
        const sliced = sliceChartDataByPeriod(rawTechChartData, currentPeriod);
        renderTechLineChart(sliced);
      }
    });
  });

  // ==========================================================================
  // 차트 필터 인터랙티브 제어
  // ==========================================================================
  function applyChartFilters() {
    if (!techLineChartInstance) return;
    const closeChecked = document.getElementById("filter-close")?.checked ?? true;
    const ma20Checked = document.getElementById("filter-ma20")?.checked ?? true;
    const ma60Checked = document.getElementById("filter-ma60")?.checked ?? true;
    const ma120Checked = document.getElementById("filter-ma120")?.checked ?? true;
    const bbChecked = document.getElementById("filter-bb")?.checked ?? true;

    if (techLineChartInstance.getDatasetMeta(0)) techLineChartInstance.getDatasetMeta(0).hidden = !closeChecked;
    if (techLineChartInstance.getDatasetMeta(1)) techLineChartInstance.getDatasetMeta(1).hidden = !ma20Checked;
    if (techLineChartInstance.getDatasetMeta(2)) techLineChartInstance.getDatasetMeta(2).hidden = !ma60Checked;
    if (techLineChartInstance.getDatasetMeta(3)) techLineChartInstance.getDatasetMeta(3).hidden = !ma120Checked;
    if (techLineChartInstance.getDatasetMeta(4)) techLineChartInstance.getDatasetMeta(4).hidden = !bbChecked;
    if (techLineChartInstance.getDatasetMeta(5)) techLineChartInstance.getDatasetMeta(5).hidden = !bbChecked;

    techLineChartInstance.update();

    // 칩 active 시각 효과 동기화
    ["filter-close", "filter-ma20", "filter-ma60", "filter-ma120", "filter-bb"].forEach((id) => {
      const el = document.getElementById(id);
      if (el && el.parentElement) {
        el.parentElement.classList.toggle("active", el.checked);
      }
    });
  }

  ["filter-close", "filter-ma20", "filter-ma60", "filter-ma120", "filter-bb"].forEach((id) => {
    const el = document.getElementById(id);
    if (el) {
      el.addEventListener("change", applyChartFilters);
    }
  });

  // ==========================================================================
  // 탭 1 ➜ 탭 3 / 탭 3 ➜ 탭 1 원클릭 바로가기 버튼 이벤트
  // ==========================================================================
  const btnSyncToTab3 = document.getElementById("btn-sync-to-tab3");
  if (btnSyncToTab3) {
    btnSyncToTab3.addEventListener("click", () => {
      const code = currentAnalysisCode || (analysisCodeInput ? analysisCodeInput.value.trim() : "");
      if (!code) {
        alert("먼저 분석할 종목코드를 선택하거나 입력해주세요.");
        return;
      }

      // 탭 3으로 전환
      const techTabBtn = document.querySelector('.tab-btn[data-tab="tab-tech"]');
      if (techTabBtn) techTabBtn.click();

      // 탭 3 입력창 채우고 즉시 기술지표 차트 실행
      if (techCodeInput) techCodeInput.value = code;
      executeTechSearch(code);

      // 연동 뱃지 표시
      const syncBadge = document.getElementById("tech-sync-badge");
      if (syncBadge) {
        syncBadge.textContent = `🔗 탭 1 분석 종목(${sharedSelectedStock.name || code})과 실시간 연동됨`;
        syncBadge.style.display = "inline-block";
      }

      // 차트 영역으로 부드럽게 스크롤
      const techArea = document.getElementById("tech-result-area");
      if (techArea) {
        techArea.scrollIntoView({ behavior: "smooth" });
      }
    });
  }

  const btnSyncToTab1 = document.getElementById("btn-sync-to-tab1");
  if (btnSyncToTab1) {
    btnSyncToTab1.addEventListener("click", () => {
      const code = currentTechCode || (techCodeInput ? techCodeInput.value.trim() : "");
      if (!code) return;

      // 탭 1로 전환
      const analysisTabBtn = document.querySelector('.tab-btn[data-tab="tab-analysis"]');
      if (analysisTabBtn) analysisTabBtn.click();

      // 탭 1에 종목 채우고 분석 미수행 상태면 실행
      if (analysisCodeInput) analysisCodeInput.value = code;
      if (currentAnalysisCode !== code) {
        executeAnalysis(code);
      }
    });
  }

  async function sendTechChat(code, query, convId) {
    const loadingBubble = appendChatMessage(techChatMessages, "지표 수치를 분석하고 있습니다...", "ai");
    try {
      const response = await fetch("/api/chat/tech", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code: code, query: query, conversation_id: convId })
      });

      const data = await response.json();
      currentTechConvId = data.conversation_id || currentTechConvId;
      console.log(`[DIFY] Dify AI 응답 수신 완료 (지표해석: ${currentTechConvId})`);

      updateChatBubble(loadingBubble, data.answer || "응답이 없습니다.");
    } catch (err) {
      console.error(`[ERROR] 지표 AI 오류: ${err.message}`);
      updateChatBubble(loadingBubble, `오류: ${err.message}`);
    }
  }

  // ==========================================================================
  // 연관 분야 / 그룹 계열사 종목 칩 렌더링 함수
  // ==========================================================================
  function renderRelatedStocksChips(relatedData, tabPrefix) {
    const box = document.getElementById(`${tabPrefix}-related-box`);
    const label = document.getElementById(`${tabPrefix}-related-label`);
    const container = document.getElementById(`${tabPrefix}-related-chips`);
    if (!box || !container) return;

    if (relatedData && relatedData.items && relatedData.items.length > 0) {
      if (label) label.textContent = `🏢 ${relatedData.group_label || "관련 분야 종목"}:`;
      container.innerHTML = "";

      relatedData.items.forEach((item) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = `related-chip ${item.is_current ? "active" : ""}`;
        btn.textContent = `${item.name} (${item.code})`;
        btn.addEventListener("click", () => {
          if (tabPrefix === "analysis") {
            if (analysisCodeInput) analysisCodeInput.value = item.name;
            executeAnalysis(item.code);
          } else if (tabPrefix === "tech") {
            if (techCodeInput) techCodeInput.value = item.name;
            executeTechSearch(item.code);
          }
        });
        container.appendChild(btn);
      });

      box.style.display = "flex";
    } else {
      box.style.display = "none";
    }
  }

  // ==========================================================================
  // 5. /test 단독 수집기 화면 호환 코드 (collector_test.html)
  // ==========================================================================
  const testForm = document.getElementById("search-form");
  if (testForm) {
    const testInput = document.getElementById("stock-code-input");
    const testBtn = document.getElementById("search-btn");
    const testSpinner = document.getElementById("search-spinner");
    const testAlert = document.getElementById("alert-box");
    const testLoading = document.getElementById("loading-indicator");
    const testDashboard = document.getElementById("result-dashboard");
    const testQuickBtns = document.querySelectorAll(".quick-code-btn");

    testQuickBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        const code = btn.getAttribute("data-code");
        testInput.value = code;
        runTestCollector(code);
      });
    });

    testForm.addEventListener("submit", (e) => {
      e.preventDefault();
      const code = testInput.value.trim();
      if (code) runTestCollector(code);
    });

    async function runTestCollector(code) {
      if (testAlert) testAlert.style.display = "none";
      if (testDashboard) testDashboard.style.display = "none";
      if (testLoading) testLoading.style.display = "block";
      if (testBtn) testBtn.disabled = true;
      if (testSpinner) testSpinner.style.display = "inline-block";

      try {
        const res = await fetch("/api/collector", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ code: code })
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.errors?.[0] || "수집 실패");

        const snap = data.snapshot || {};
        document.getElementById("stock-name").textContent = data.name || "-";
        document.getElementById("stock-code").textContent = data.code || "-";
        document.getElementById("current-price").textContent = snap.current_price?.toLocaleString() + "원";
        document.getElementById("change-rate").textContent = (snap.change_rate > 0 ? "+" : "") + snap.change_rate + "%";
        document.getElementById("market-cap").textContent = formatCurrencyKRW(snap.market_cap);
        document.getElementById("metric-per").textContent = (snap.per ?? "-") + "배";
        document.getElementById("metric-pbr").textContent = (snap.pbr ?? "-") + "배";

        // Financials
        const fHeader = document.getElementById("financial-header-row");
        const fRev = document.getElementById("row-revenue");
        const fOp = document.getElementById("row-operating-income");
        const fRoe = document.getElementById("row-roe");
        if (fHeader && fRev && fOp && fRoe) {
          fHeader.innerHTML = "<th>주요 재무 항목</th>";
          fRev.innerHTML = "<td class='row-label'>매출액 (원)</td>";
          fOp.innerHTML = "<td class='row-label'>영업이익 (원)</td>";
          fRoe.innerHTML = "<td class='row-label'>ROE (%)</td>";
          (data.financials || []).forEach((f) => {
            const th = document.createElement("th");
            th.innerHTML = `${f.period}${f.is_consensus ? " <span class='consensus-tag'>(E)</span>" : ""}`;
            fHeader.appendChild(th);
            const td1 = document.createElement("td");
            td1.textContent = formatCurrencyKRW(f.revenue);
            fRev.appendChild(td1);
            const td2 = document.createElement("td");
            td2.textContent = formatCurrencyKRW(f.operating_income);
            fOp.appendChild(td2);
            const td3 = document.createElement("td");
            td3.textContent = (f.roe ?? "-") + "%";
            fRoe.appendChild(td3);
          });
        }

        // News
        const nList = document.getElementById("news-list");
        if (nList) {
          nList.innerHTML = "";
          (data.news || []).forEach((n) => {
            const card = document.createElement("article");
            card.className = "news-item";
            card.innerHTML = `
              <div class="news-content">
                <a href="${n.url}" target="_blank" rel="noopener noreferrer" class="news-title">${escapeHtml(n.title)}</a>
                <p class="news-snippet">${escapeHtml(n.description || "")}</p>
                <div class="news-meta"><span>${escapeHtml(n.source || "언론사")}</span> • <span>${escapeHtml(n.published || "")}</span></div>
              </div>
            `;
            nList.appendChild(card);
          });
        }

        testDashboard.style.display = "block";
      } catch (err) {
        if (testAlert) {
          testAlert.textContent = `수집 오류: ${err.message}`;
          testAlert.style.display = "block";
        }
      } finally {
        if (testLoading) testLoading.style.display = "none";
        if (testBtn) testBtn.disabled = false;
        if (testSpinner) testSpinner.style.display = "none";
      }
    }
  }
});
