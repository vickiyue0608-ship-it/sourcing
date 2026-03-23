// === 状态 ===
let ws = null;
let suppliers = [];
let sortField = null;
let sortAsc = true;
let selectedIndices = new Set();

const statusMap = {
    searching: { text: "搜索中", class: "status-searching" },
    chatting: { text: "询价中", class: "status-chatting" },
    quoted: { text: "已报价", class: "status-quoted" },
    timeout: { text: "超时", class: "status-timeout" },
    error: { text: "出错", class: "status-error" },
};

const stepOrder = ["login", "search", "shop_info", "inquiry", "collect", "analysis"];

// === WebSocket ===
function connectWS() {
    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    ws = new WebSocket(`${protocol}//${location.host}/ws`);
    ws.onopen = () => console.log("WebSocket 已连接");
    ws.onmessage = (event) => handleMessage(JSON.parse(event.data));
    ws.onclose = () => setTimeout(connectWS, 3000);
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
    ws.send(JSON.stringify({ type: "cancel" }));
    document.getElementById("btnSubmit").disabled = false;
    document.getElementById("btnCancel").style.display = "none";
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
        const pct = Math.round(((stepIdx + (msg.status === "success" ? 1 : 0.5)) / stepOrder.length) * 100);
        document.getElementById("progressBar").style.width = pct + "%";
    }

    const log = document.getElementById("progressLog");
    const icon = msg.status === "success" ? "\u2705" : msg.status === "error" ? "\u274c" : "\ud83d\udd04";
    log.innerHTML += `<p>${icon} ${msg.message}</p>`;
    log.scrollTop = log.scrollHeight;

    if (msg.step === "analysis" && msg.status === "success") {
        document.getElementById("spinner").style.display = "none";
        document.getElementById("btnSubmit").disabled = false;
        document.getElementById("btnCancel").style.display = "none";
    }
}

function resetSteps() {
    stepOrder.forEach(s => document.getElementById(`step-${s}`).className = "step");
    document.getElementById("progressBar").style.width = "0%";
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
    renderTable();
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

    const tbody = document.getElementById("supplierTable");
    tbody.innerHTML = data.map((s) => {
        const realIdx = suppliers.indexOf(s);
        const q = s.quote || {};
        const st = statusMap[s.status] || { text: s.status || "-", class: "" };
        return `<tr>
            <td><input type="checkbox" ${selectedIndices.has(realIdx) ? "checked" : ""} onchange="toggleSelect(${realIdx})" /></td>
            <td>${s.name || "-"}</td>
            <td>${s.rating || "-"}</td>
            <td>${s.years_in_business ? s.years_in_business + "\u5e74" : "-"}</td>
            <td>${s.company_scale || "-"}</td>
            <td>${s.repurchase_rate || "-"}</td>
            <td>${q.unit_price != null ? q.unit_price : "-"}</td>
            <td>${q.moq != null ? q.moq : "-"}</td>
            <td>${q.delivery_days != null ? q.delivery_days + "\u5929" : "-"}</td>
            <td>${q.payment_terms || "-"}</td>
            <td><span class="${st.class}">${st.text}</span></td>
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
    renderTable();
}

function toggleAll() {
    const checked = document.getElementById("checkAll").checked;
    if (checked) suppliers.forEach((_, i) => selectedIndices.add(i));
    else selectedIndices.clear();
    updateCompareButton();
    renderTable();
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

    let html = `<tr><th></th>${selected.map(s => `<th>${s.name}</th>`).join("")}</tr>`;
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
    if (data.recommendation) {
        html += `<div class="recommendation">
            <h3>\u63a8\u8350\u4f9b\u5e94\u5546\uff1a${data.recommendation.supplier}</h3>
            <p>${data.recommendation.reason}</p>
        </div>`;
    }
    if (data.analysis) {
        const a = data.analysis;
        if (a.historical_benchmark) {
            html += `<div class="analysis-item"><h4>\u5386\u53f2\u4ef7\u683c\u5bf9\u6bd4</h4><p>${a.historical_benchmark}</p></div>`;
        }
        if (a.market_trend) {
            html += `<div class="analysis-item"><h4>\u5e02\u573a\u884c\u60c5</h4><p>${a.market_trend}</p></div>`;
        }
        if (a.tco_ranking && a.tco_ranking.length) {
            html += `<div class="analysis-item"><h4>TCO \u6392\u540d</h4><table class="compare-table">
                <tr><th>\u4f9b\u5e94\u5546</th><th>\u5355\u4ef7</th><th>TCO</th><th>\u5386\u53f2\u5bf9\u6bd4</th></tr>`;
            for (const r of a.tco_ranking) {
                html += `<tr><td>${r.supplier}</td><td>${r.unit_price}</td><td>${r.tco}</td><td>${r.price_vs_history || "-"}</td></tr>`;
            }
            html += `</table></div>`;
        }
    }
    if (data.raw_result) {
        html += `<div class="analysis-item"><h4>\u539f\u59cb\u7ed3\u679c</h4><pre style="white-space:pre-wrap;">${data.raw_result}</pre></div>`;
    }

    document.getElementById("reportContent").innerHTML = html;
}

// === 错误 ===
function handleError(msg) {
    const log = document.getElementById("progressLog");
    log.innerHTML += `<p>\u274c ${msg.message}</p>`;
    document.getElementById("btnSubmit").disabled = false;
    document.getElementById("btnCancel").style.display = "none";
}

// === 初始化 ===
connectWS();
