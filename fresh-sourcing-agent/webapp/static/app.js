const form = document.querySelector("#sourcingForm");
const runButton = document.querySelector("#runButton");
const promptBox = document.querySelector("#promptBox");
const timeline = document.querySelector("#timeline");
const supplierRows = document.querySelector("#supplierRows");
const supplierCount = document.querySelector("#supplierCount");
const modeBadge = document.querySelector("#modeBadge");
const runId = document.querySelector("#runId");
const fileList = document.querySelector("#fileList");
const filterBox = document.querySelector("#filterBox");
const copyPrompt = document.querySelector("#copyPrompt");
const rawRequirement = document.querySelector("#rawRequirement");
const parseRequirement = document.querySelector("#parseRequirement");
const pasteParse = document.querySelector("#pasteParse");
const supplierHead = document.querySelector("#supplierHead");

let suppliers = [];

const requirementColumns = [
  { id: "region_prd_2h", label: "珠三角 2h", group: "地区" },
  { id: "revenue_gt_500m", label: "营收 >5亿", group: "规模" },
  { id: "founded_gt_5y", label: "成立 >5年", group: "规模" },
  { id: "quality_equipment", label: "RoHS/检测设备", group: "质量" },
  { id: "pc_abs_grade_experience", label: "PC/ABS 等级经验", group: "技术" },
  { id: "modified_engineer_bachelor", label: "工程师本科+", group: "人员" },
  { id: "sampling_lt_7d", label: "打样 <7天", group: "交付" },
  { id: "pc_polymerization_preferred", label: "PC 聚合优先", group: "成本" },
];

const sourceLabels = {
  official_site: "官网",
  industry_directory: "行业目录",
  b2b_profile: "B2B",
  brand_profile: "品牌页",
  public_filing: "公开披露",
  factory_directory: "工厂目录",
  directory: "目录",
  company_profile: "公司简介",
  public_company_profile: "公开公司页",
};

function formPayload() {
  const data = new FormData(form);
  return {
    category: data.get("category"),
    region: data.get("region"),
    scale: data.get("scale"),
    quality: data.get("quality"),
    customer: data.get("customer"),
    delivery: data.get("delivery"),
    target_count: Number(data.get("target_count") || 40),
    use_codex: data.get("use_codex") === "on",
  };
}

function renderTimeline(items = []) {
  timeline.innerHTML = items
    .map(
      (item) => `
        <li class="status-${item.status}">
          <span class="status-dot"></span>
          <strong>${item.label}</strong>
          <small>${item.status}</small>
        </li>
      `,
    )
    .join("");
}

function renderFiles(outputs = {}) {
  fileList.innerHTML = Object.entries(outputs)
    .map(([name, path]) => `<li><strong>${name}</strong><br />${path}</li>`)
    .join("");
}

function statusCell(supplier, requirement) {
  const matched = supplier.matched_signals.includes(requirement.id);
  const missing = supplier.missing_fields.includes(requirement.id);
  const note = supplier.verification_notes?.[requirement.id] || "";
  if (matched) {
    return `<span class="req req-ok" title="${note}">满足</span>`;
  }
  if (missing) {
    return `<span class="req req-missing" title="${note}">待核验</span>`;
  }
  return `<span class="req req-neutral" title="${note}">未证明</span>`;
}

function renderHeader() {
  supplierHead.innerHTML = `
    <tr>
      <th>#</th>
      <th>供应商</th>
      <th>地区</th>
      ${requirementColumns.map((column) => `<th><small>${column.group}</small>${column.label}</th>`).join("")}
      <th>来源可视化</th>
      <th>链接</th>
    </tr>
  `;
}

function sourceStrength(supplier) {
  let value = 1;
  if (supplier.source_type === "official_site") value += 2;
  if (supplier.matched_signals.includes("quality_equipment")) value += 1;
  if (supplier.matched_signals.includes("pc_abs_grade_experience")) value += 1;
  return Math.min(value, 5);
}

function renderSource(supplier) {
  const strength = sourceStrength(supplier);
  return `
    <div class="source-viz">
      <span class="source-type">${sourceLabels[supplier.source_type] || supplier.source_type}</span>
      <span class="source-bars" aria-label="来源强度 ${strength}/5">
        ${Array.from({ length: 5 }, (_, index) => `<i class="${index < strength ? "on" : ""}"></i>`).join("")}
      </span>
      <small>${supplier.matched_signals.length} 项证据</small>
    </div>
  `;
}

function renderRows() {
  const query = filterBox.value.trim().toLowerCase();
  const rows = suppliers.filter((supplier) => {
    const blob = [
      supplier.name,
      supplier.location,
      supplier.status,
      supplier.missing_fields.join(" "),
      supplier.matched_signals.join(" "),
      supplier.source_type,
      supplier.evidence,
    ]
      .join(" ")
      .toLowerCase();
    return !query || blob.includes(query);
  });

  supplierRows.innerHTML = rows
    .map(
      (supplier, index) => `
        <tr>
          <td>${index + 1}</td>
          <td><strong>${supplier.name}</strong><br /><small>${supplier.evidence}</small></td>
          <td>${supplier.location}</td>
          ${requirementColumns.map((column) => `<td>${statusCell(supplier, column)}</td>`).join("")}
          <td>${renderSource(supplier)}</td>
          <td><a class="row-link" href="${supplier.url}" target="_blank" rel="noreferrer">打开</a></td>
        </tr>
      `,
    )
    .join("");
}

function setField(name, value) {
  const field = form.elements[name];
  if (field && value) field.value = value.trim();
}

function extractSentence(text, patterns, fallback = "") {
  const normalized = text.replace(/\s+/g, " ");
  const sentences = normalized.split(/[。；;\n]/).map((item) => item.trim()).filter(Boolean);
  return sentences.filter((sentence) => patterns.some((pattern) => pattern.test(sentence))).join("；") || fallback;
}

function parseRequirementText(text) {
  const category = extractSentence(text, [/品类|原材料|塑胶|塑料|PC|ABS|聚碳酸酯|工艺/], "塑胶原材料 PC");
  const region = extractSentence(text, [/地区|区域|珠三角|东莞|深圳|广州|佛山|惠州|车程/], "珠三角两个小时车程供应网络");
  const scale = extractSentence(text, [/规模|营收|收入|成立|年限|5\s*亿|五亿/], "营收大于人民币 5 亿，成立时间大于 5 年");
  const quality = extractSentence(text, [/技术|质量|RoHS|密度|阻燃|水分|设备|检测|光学|通用级|开发经验/], "RoHS 2.0、密度测试仪、阻燃仪、水分分析仪");
  const customer = extractSentence(text, [/人员|工程师|本科|客户|学历|改性工程师/], "有改性工程师，学历本科以上");
  const delivery = extractSentence(text, [/交付|打样|样品|7\s*天|七天|聚合|成本|优先/], "打样时长小于 7 天，有 PC 聚合能力优先");

  setField("category", category);
  setField("region", region);
  setField("scale", scale);
  setField("quality", quality);
  setField("customer", customer);
  setField("delivery", delivery);
}

async function runSourcing() {
  runButton.disabled = true;
  runButton.querySelector("span").textContent = "运行中";
  renderTimeline([
    { label: "需求结构化", status: "done" },
    { label: "公开来源发现", status: "running" },
    { label: "证据抽取", status: "queued" },
    { label: "规则评分", status: "queued" },
    { label: "缺失项核验", status: "queued" },
  ]);

  try {
    const response = await fetch("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(formPayload()),
    });
    const result = await response.json();
    if (!response.ok || result.error) throw new Error(result.error || "run failed");

    suppliers = result.suppliers;
    supplierCount.textContent = result.supplier_count;
    modeBadge.textContent = result.mode.replaceAll("_", " ");
    runId.textContent = result.run_id;
    promptBox.textContent = result.prompt;
    renderTimeline(result.workflow);
    renderFiles(result.outputs);
    renderHeader();
    renderRows();

    if (result.codex?.error) {
      promptBox.textContent += `\n\nCodex adapter note: ${result.codex.error}`;
    }
  } catch (error) {
    promptBox.textContent = `运行失败：${error.message}`;
  } finally {
    runButton.disabled = false;
    runButton.querySelector("span").textContent = "运行寻源";
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  runSourcing();
});

document.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
    event.preventDefault();
    runSourcing();
  }
});

filterBox.addEventListener("input", renderRows);

parseRequirement.addEventListener("click", () => {
  parseRequirementText(rawRequirement.value);
});

pasteParse.addEventListener("click", async () => {
  try {
    const text = await navigator.clipboard.readText();
    if (text.trim()) rawRequirement.value = text;
  } catch (_error) {
    rawRequirement.focus();
  }
  parseRequirementText(rawRequirement.value);
});

copyPrompt.addEventListener("click", async () => {
  await navigator.clipboard.writeText(promptBox.textContent);
  copyPrompt.textContent = "已复制";
  setTimeout(() => {
    copyPrompt.textContent = "复制";
  }, 900);
});

renderHeader();
parseRequirementText(rawRequirement.value);
runSourcing();
