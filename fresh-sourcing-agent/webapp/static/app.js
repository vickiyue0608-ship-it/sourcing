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

let suppliers = [];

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

function renderRows() {
  const query = filterBox.value.trim().toLowerCase();
  const rows = suppliers.filter((supplier) => {
    const blob = [
      supplier.name,
      supplier.location,
      supplier.status,
      supplier.missing_fields.join(" "),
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
          <td>${supplier.score}</td>
          <td>${supplier.status}</td>
          <td>${supplier.missing_fields.map((field) => `<span class="pill">${field}</span>`).join("")}</td>
          <td><a href="${supplier.url}" target="_blank" rel="noreferrer">打开</a></td>
        </tr>
      `,
    )
    .join("");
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

copyPrompt.addEventListener("click", async () => {
  await navigator.clipboard.writeText(promptBox.textContent);
  copyPrompt.textContent = "已复制";
  setTimeout(() => {
    copyPrompt.textContent = "复制";
  }, 900);
});

runSourcing();
