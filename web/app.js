// === 状态 ===
let ws = null;
let intentionallyClosed = false;
let suppliers = [];
let sortField = null;
let sortAsc = true;
let selectedIndices = new Set();
let renderPending = false;   // rAF 批处理标志

// === 安全工具 ===
function escapeHtml(str) {
    if (str == null) return "-";
    return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

const statusMap = {
    searching: { text: "搜索中", class: "status-searching" },
    chatting: { text: "询价中", class: "status-chatting" },
    quoted: { text: "已报价", class: "status-quoted" },
    timeout: { text: "超时", class: "status-timeout" },
    error: { text: "出错", class: "status-error" },
};

const stepOrder = ["parse", "login", "search", "shop_info", "extract", "inquiry", "collect", "analysis"];

// === WebSocket ===
function connectWS() {
    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    ws = new WebSocket(`${protocol}//${location.host}/ws`);
    window.ws = ws;
    ws.onopen = () => {
        console.log("WebSocket 已连接");
        const btn = document.getElementById("btnSubmit");
        if (btn) btn.disabled = false;
    };
    ws.onmessage = (event) => handleMessage(JSON.parse(event.data));
    ws.onclose = () => { if (!intentionallyClosed) setTimeout(connectWS, 3000); };
    ws.onerror = (err) => console.error("WebSocket 错误", err);
}

function handleMessage(msg) {
    switch (msg.type) {
        case "progress": handleProgress(msg); break;
        case "supplier_update": handleSupplierUpdate(msg); break;
        case "captcha": handleCaptcha(msg); break;
        case "report": handleReport(msg); break;
        case "error": handleError(msg); break;
    }
}

// === 提交/取消 ===
function submitRequest() {
    const input = document.getElementById("requirement");
    const requirement = input.value.trim();
    if (!requirement) return;
    if (!ws || ws.readyState !== WebSocket.OPEN) {
        handleError({ message: "服务连接中，请稍后重试" });
        return;
    }

    ws.send(JSON.stringify({ type: "procurement_request", requirement }));
    document.getElementById("btnSubmit").disabled = true;
    document.getElementById("btnCancel").style.display = "inline-block";
    document.getElementById("progressSection").style.display = "block";
    document.getElementById("tableSection").style.display = "block";
    document.getElementById("reportSection").style.display = "none";
    document.getElementById("compareSection").style.display = "none";
    document.getElementById("progressLog").innerHTML = "";
    suppliers = [];
    selectedIndices.clear();
    renderTable();
    updateCompareButton();
    resetSteps();
}

function cancelRequest() {
    intentionallyClosed = true;
    ws.send(JSON.stringify({ type: "cancel" }));
    document.getElementById("btnSubmit").disabled = false;
    document.getElementById("btnCancel").style.display = "none";
    document.getElementById("spinner").style.display = "none";
}

// === 进度 ===
function handleProgress(msg) {
    const stepIdx = stepOrder.indexOf(msg.step);
    if (stepIdx >= 0) {
        for (let i = 0; i < stepOrder.length; i++) {
            const el = document.getElementById(`step-${stepOrder[i]}`);
            if (i < stepIdx) el.className = "step done";
            else if (i === stepIdx) el.className = msg.status === "success" ? "step done" : "step active";
            else el.className = "step";
        }
        const pct = (stepIdx + (msg.status === "success" ? 1 : 0.5)) / stepOrder.length;
        document.getElementById("progressBar").style.transform = `scaleX(${pct.toFixed(3)})`;
    }

    // 流程推进时隐藏验证码区域
    if (msg.step !== "login") {
        document.getElementById("captchaSection").style.display = "none";
    }

    const log = document.getElementById("progressLog");
    const icon = msg.status === "success" ? "✅" : msg.status === "error" ? "❌" : "🔄";
    const p = document.createElement("p");
    p.textContent = `${icon} ${msg.message}`;
    log.appendChild(p);
    log.scrollTop = log.scrollHeight;

    if (msg.step === "analysis" && (msg.status === "success" || msg.status === "error")) {
        document.getElementById("spinner").style.display = "none";
        document.getElementById("btnSubmit").disabled = false;
        document.getElementById("btnCancel").style.display = "none";
    }
}

function resetSteps() {
    stepOrder.forEach(s => document.getElementById(`step-${s}`).className = "step");
    document.getElementById("progressBar").style.transform = "scaleX(0)";
    document.getElementById("spinner").style.display = "inline-block";
}

// === 供应商更新 ===
function handleSupplierUpdate(msg) {
    const idx = msg.index;
    if (idx < suppliers.length) {
        suppliers[idx] = { ...suppliers[idx], ...msg.supplier };
    } else {
        while (suppliers.length < idx) suppliers.push({});
        suppliers[idx] = msg.supplier;
    }
    scheduleRender();
}

// 用 requestAnimationFrame 批处理高频渲染请求
// 同一帧内多次调用只渲染一次，避免 WS 消息爆发时重复 DOM 重建
function scheduleRender() {
    if (renderPending) return;
    renderPending = true;
    requestAnimationFrame(() => {
        renderPending = false;
        renderTable();
    });
}

// === 表格渲染 ===
function renderTable() {
    let data = getFilteredSuppliers();

    if (sortField) {
        data.sort((a, b) => {
            let va = getSortValue(a, sortField);
            let vb = getSortValue(b, sortField);
            if (va === null || va === undefined) return 1;
            if (vb === null || vb === undefined) return -1;
            if (typeof va === "string") return sortAsc ? va.localeCompare(vb) : vb.localeCompare(va);
            return sortAsc ? (va > vb ? 1 : -1) : (va < vb ? 1 : -1);
        });
    }

    // 建立 name→realIdx 映射，避免 O(n²) indexOf
    const indexMap = new Map(suppliers.map((s, i) => [s, i]));

    const tbody = document.getElementById("supplierTable");
    tbody.innerHTML = data.map((s) => {
        const realIdx = indexMap.get(s) ?? -1;
        const q = s.quote || {};
        const st = statusMap[s.status] || { text: escapeHtml(s.status) || "-", class: "" };
        return `<tr>
            <td><input type="checkbox" aria-label="选择${escapeHtml(s.name)}" ${selectedIndices.has(realIdx) ? "checked" : ""} onchange="toggleSelect(${realIdx})" /></td>
            <td class="cell-name" title="${escapeHtml(s.name)}">${escapeHtml(s.name)}</td>
            <td>${escapeHtml(s.rating)}</td>
            <td>${s.years_in_business != null ? escapeHtml(s.years_in_business) + "年" : "-"}</td>
            <td>${escapeHtml(s.company_scale)}</td>
            <td>${escapeHtml(s.repurchase_rate)}</td>
            <td>${q.unit_price != null ? escapeHtml(q.unit_price) : "-"}</td>
            <td>${q.moq != null ? escapeHtml(q.moq) : "-"}</td>
            <td>${q.delivery_days != null ? escapeHtml(q.delivery_days) + "天" : "-"}</td>
            <td>${escapeHtml(q.payment_terms)}</td>
            <td><span class="${escapeHtml(st.class)}">${escapeHtml(st.text)}</span></td>
        </tr>`;
    }).join("");
}

function getSortValue(s, field) {
    if (field === "unit_price" || field === "delivery_days") {
        return s.quote ? s.quote[field] : null;
    }
    return s[field] != null ? s[field] : null;
}

// === 排序 ===
function sortTable(field) {
    if (sortField === field) sortAsc = !sortAsc;
    else { sortField = field; sortAsc = true; }
    renderTable();
}

// === 筛选 ===
function getFilteredSuppliers() {
    const minRating = parseFloat(document.getElementById("filterRating").value);
    const maxDelivery = parseInt(document.getElementById("filterDelivery").value);
    const minScale = document.getElementById("filterScale").value;

    return suppliers.filter(s => {
        if (!s.name) return false;
        if (minRating && (s.rating == null || s.rating < minRating)) return false;
        if (maxDelivery < 999 && s.quote && s.quote.delivery_days && s.quote.delivery_days > maxDelivery) return false;
        if (minScale) {
            const scale = parseInt((s.company_scale || "0").replace(/\D/g, ""));
            if (scale < parseInt(minScale)) return false;
        }
        return true;
    });
}

function applyFilters() { renderTable(); }
function resetFilters() {
    document.getElementById("filterRating").value = "0";
    document.getElementById("filterDelivery").value = "999";
    document.getElementById("filterScale").value = "";
    renderTable();
}

// === 选择/对比 ===
function toggleSelect(idx) {
    if (selectedIndices.has(idx)) selectedIndices.delete(idx);
    else selectedIndices.add(idx);
    updateCompareButton();
    scheduleRender();
}

function toggleAll() {
    const checked = document.getElementById("checkAll").checked;
    if (checked) suppliers.forEach((_, i) => selectedIndices.add(i));
    else selectedIndices.clear();
    updateCompareButton();
    scheduleRender();
}

function updateCompareButton() {
    document.getElementById("compareCount").textContent = selectedIndices.size;
    document.getElementById("btnCompare").disabled = selectedIndices.size < 2;
}

function showCompare() {
    const selected = [...selectedIndices].map(i => suppliers[i]).filter(Boolean);
    if (selected.length < 2) return;

    const dimensions = [
        { key: "unit_price", label: "\u5355\u4ef7", getter: s => s.quote ? s.quote.unit_price : null, lower: true },
        { key: "moq", label: "MOQ", getter: s => s.quote ? s.quote.moq : null, lower: true },
        { key: "delivery_days", label: "\u4ea4\u671f", getter: s => s.quote ? s.quote.delivery_days : null, lower: true, suffix: "\u5929" },
        { key: "rating", label: "\u8bc4\u5206", getter: s => s.rating, lower: false },
        { key: "repurchase_rate", label: "\u590d\u8d2d\u7387", getter: s => parseFloat((s.repurchase_rate || "0").replace("%", "")), lower: false, suffix: "%" },
        { key: "years_in_business", label: "\u6210\u7acb\u5e74\u9650", getter: s => s.years_in_business, lower: false, suffix: "\u5e74" },
        { key: "company_scale", label: "\u89c4\u6a21", getter: s => parseInt((s.company_scale || "0").replace(/\D/g, "")), lower: false, suffix: "\u4eba+" },
    ];

    let html = `<tr><th></th>${selected.map(s => `<th>${escapeHtml(s.name)}</th>`).join("")}</tr>`;
    for (const dim of dimensions) {
        const values = selected.map(dim.getter);
        const validValues = values.filter(v => v != null && !isNaN(v));
        const best = validValues.length > 0 ? (dim.lower ? Math.min(...validValues) : Math.max(...validValues)) : null;

        html += `<tr><td><strong>${dim.label}</strong></td>`;
        for (let i = 0; i < selected.length; i++) {
            const v = values[i];
            const display = v != null && !isNaN(v) ? v + (dim.suffix || "") : "-";
            const isBest = v != null && v === best;
            html += `<td class="${isBest ? "best" : ""}">${display}${isBest ? " \u2b50" : ""}</td>`;
        }
        html += `</tr>`;
    }

    document.getElementById("compareTable").innerHTML = html;
    document.getElementById("compareSection").style.display = "block";
}

function hideCompare() {
    document.getElementById("compareSection").style.display = "none";
}

// === 验证码 ===
function handleCaptcha(msg) {
    document.getElementById("captchaSection").style.display = "block";
    document.getElementById("captchaImg").src = "data:image/png;base64," + msg.image_base64;
}

// === 报告 ===
function handleReport(msg) {
    const data = msg.data || {};
    const section = document.getElementById("reportSection");
    section.style.display = "block";

    let html = "";
    if (data.mode === "supplier_intelligence") {
        html = renderSupplierIntelligenceReport(data);
        document.getElementById("reportContent").innerHTML = html;
        document.getElementById("spinner").style.display = "none";
        document.getElementById("btnSubmit").disabled = false;
        document.getElementById("btnCancel").style.display = "none";
        return;
    }
    if (data.recommendation) {
        html += `<div class="recommendation">
            <h3>推荐供应商：${escapeHtml(data.recommendation.supplier)}</h3>
            <p>${escapeHtml(data.recommendation.reason)}</p>
        </div>`;
    }
    if (data.analysis) {
        const a = data.analysis;
        if (a.historical_benchmark) {
            html += `<div class="analysis-item"><h4>历史价格对比</h4><p>${escapeHtml(a.historical_benchmark)}</p></div>`;
        }
        if (a.market_trend) {
            html += `<div class="analysis-item"><h4>市场行情</h4><p>${escapeHtml(a.market_trend)}</p></div>`;
        }
        if (a.tco_ranking && a.tco_ranking.length) {
            html += `<div class="analysis-item"><h4>TCO 排名</h4><table class="compare-table">
                <tr><th>供应商</th><th>单价</th><th>TCO</th><th>历史对比</th></tr>`;
            for (const r of a.tco_ranking) {
                html += `<tr><td>${escapeHtml(r.supplier)}</td><td>${escapeHtml(r.unit_price)}</td><td>${escapeHtml(r.tco)}</td><td>${escapeHtml(r.price_vs_history)}</td></tr>`;
            }
            html += `</table></div>`;
        }
    }
    if (data.raw_result) {
        html += `<div class="analysis-item"><h4>原始结果</h4><pre class="raw-result">${escapeHtml(data.raw_result)}</pre></div>`;
    }

    document.getElementById("reportContent").innerHTML = html;
}

function renderSupplierIntelligenceReport(data) {
    const suppliers = data.suppliers || [];
    const crawl = data.crawl_report || {};
    let html = `<div class="analysis-item">
        <h4>供应商情报报告</h4>
        <p>${escapeHtml(data.warning || "")}</p>
        <p>候选供应商：${escapeHtml(crawl.profiles_found || 0)} 家；访问公开页面：${escapeHtml(crawl.pages_visited || 0)} 个；失败链接：${escapeHtml((crawl.failed_urls || []).length)} 个。</p>
    </div>`;

    if (!suppliers.length) {
        html += `<div class="analysis-item"><h4>没有可展示候选</h4><p>本次没有从公开搜索结果中抽取到供应商证据，系统未生成假数据。</p></div>`;
        return html;
    }

    html += `<div class="supplier-intel-grid">`;
    for (const supplier of suppliers) {
        const scores = supplier.scores || {};
        const evidence = supplier.evidence || [];
        const topEvidence = evidence.slice(0, 5).map(ev => {
            const url = escapeHtml(ev.source_url);
            return `<li>
                <strong>${escapeHtml(ev.field)}：</strong>${escapeHtml(ev.value)}
                <a href="${url}" target="_blank" rel="noopener noreferrer">来源</a>
                <div class="evidence-text">${escapeHtml(ev.evidence_text)}</div>
            </li>`;
        }).join("");
        html += `<article class="supplier-intel-card">
            <div class="supplier-intel-head">
                <h4>${escapeHtml(supplier.supplier_name)}</h4>
                <span class="decision decision-${escapeHtml(supplier.decision)}">${escapeHtml(supplier.decision)}</span>
            </div>
            <p>${escapeHtml(supplier.reason_to_include)}</p>
            <div class="score-row">
                <span>总分 ${escapeHtml(scores.overall_fit)}</span>
                <span>技术 ${escapeHtml(scores.technical_fit)}</span>
                <span>质量 ${escapeHtml(scores.quality_fit)}</span>
                <span>证据 ${escapeHtml(scores.evidence_confidence)}</span>
            </div>
            <p><strong>网站：</strong>${supplier.website ? `<a href="${escapeHtml(supplier.website)}" target="_blank" rel="noopener noreferrer">${escapeHtml(supplier.website)}</a>` : "-"}</p>
            <p><strong>缺失字段：</strong>${escapeHtml((supplier.missing_fields || []).join(", ") || "无")}</p>
            <ul class="evidence-list">${topEvidence || "<li>暂无证据片段</li>"}</ul>
        </article>`;
    }
    html += `</div>`;

    if ((crawl.failed_urls || []).length) {
        html += `<details class="analysis-item"><summary>失败或被拦截链接</summary><pre class="raw-result">${escapeHtml((crawl.failed_urls || []).join("\n"))}</pre></details>`;
    }
    return html;
}

// === 错误 ===
function handleError(msg) {
    const log = document.getElementById("progressLog");
    const p = document.createElement("p");
    p.textContent = `❌ ${msg.message}`;
    log.appendChild(p);
    log.scrollTop = log.scrollHeight;
    document.getElementById("spinner").style.display = "none";
    document.getElementById("btnSubmit").disabled = false;
    document.getElementById("btnCancel").style.display = "none";
}

// === 主题切换 ===
function toggleTheme() {
    const isDark = document.documentElement.classList.toggle("dark");
    const btn = document.getElementById("btnTheme");
    btn.textContent = isDark ? "☀️ 亮色" : "🌙 深色";
    localStorage.setItem("srm-theme", isDark ? "dark" : "light");
}

function initTheme() {
    const saved = localStorage.getItem("srm-theme");
    const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
    if (saved === "dark" || (!saved && prefersDark)) {
        document.documentElement.classList.add("dark");
        const btn = document.getElementById("btnTheme");
        if (btn) btn.textContent = "☀️ 亮色";
    }
}

// === 初始化 ===
intentionallyClosed = false;
initTheme();
connectWS();
