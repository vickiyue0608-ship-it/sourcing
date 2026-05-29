from __future__ import annotations

import json
import subprocess
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import sys


ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT.parents[0]
sys.path.insert(0, str(ROOT / "src"))

from evaluator import evaluate_records  # noqa: E402


RUNS_DIR = ROOT / "runs"
STATIC_DIR = Path(__file__).resolve().parent / "static"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def build_codex_prompt(form: dict) -> str:
    category = form.get("category") or "塑胶原材料 PC"
    region = form.get("region") or "珠三角两个小时车程"
    scale = form.get("scale") or "营收大于 5 亿，成立时间大于 5 年"
    quality = form.get("quality") or "RoHS 2.0、密度测试仪、阻燃仪、水分分析仪"
    customer = form.get("customer") or "有 PC、ABS、PC/ABS 的通用级、光学级、阻燃级开发经验"
    delivery = form.get("delivery") or "打样时长小于 7 天"
    target_count = int(form.get("target_count") or 40)

    return f"""你是一个供应商寻源 Agent。请使用公开网页搜索，不要编造任何供应商或数据。

任务：寻找 {target_count} 家候选供应商。
品类：{category}
地区：{region}
规模要求：{scale}
技术/质量要求：{quality}
客户/产品经验要求：{customer}
交付要求：{delivery}

输出 JSON 数组，每个对象包含：
- name
- location
- url
- source_type
- evidence
- missing_fields

规则：
- 每家公司必须有公开 URL。
- 只把网页中明确出现的信息写入 evidence。
- 营收、成立时间、人员、设备、打样周期没有证据就写入 missing_fields。
- 不要输出解释文字，只输出 JSON。
"""


def run_codex_search(prompt: str, run_dir: Path) -> dict:
    output_path = run_dir / "codex_last_message.txt"
    command = [
        "codex",
        "exec",
        "--search",
        "--sandbox",
        "workspace-write",
        "-C",
        str(REPO_ROOT),
        "-o",
        str(output_path),
        prompt,
    ]
    started = time.time()
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=360, check=False)
    except FileNotFoundError:
        return {"enabled": False, "error": "codex CLI was not found on PATH"}
    except subprocess.TimeoutExpired:
        return {"enabled": True, "error": "codex search timed out after 360 seconds"}

    return {
        "enabled": True,
        "exit_code": completed.returncode,
        "seconds": round(time.time() - started, 1),
        "stdout_tail": completed.stdout[-3000:],
        "stderr_tail": completed.stderr[-3000:],
        "output_path": str(output_path),
        "output_preview": output_path.read_text(encoding="utf-8", errors="replace")[:3000] if output_path.exists() else "",
    }


def build_run_result(form: dict) -> dict:
    run_id = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:8]
    run_dir = RUNS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    prompt = build_codex_prompt(form)
    (run_dir / "codex_prompt.txt").write_text(prompt, encoding="utf-8")

    seed = load_json(ROOT / "data" / "pc_prd_seed_sources.json")
    target_count = int(form.get("target_count") or 40)
    shortlist = evaluate_records(seed["records"], limit=target_count)

    codex = {"enabled": False}
    if form.get("use_codex"):
        codex = run_codex_search(prompt, run_dir)

    result = {
        "run_id": run_id,
        "mode": "codex_live_search" if form.get("use_codex") else "verified_seed_pool",
        "workflow": [
            {"id": "brief", "label": "需求结构化", "status": "done"},
            {"id": "discover", "label": "公开来源发现", "status": "done" if not form.get("use_codex") else "codex_invoked"},
            {"id": "extract", "label": "证据抽取", "status": "done"},
            {"id": "score", "label": "规则评分", "status": "done"},
            {"id": "review", "label": "缺失项核验", "status": "ready"},
        ],
        "prompt": prompt,
        "codex": codex,
        "supplier_count": len(shortlist),
        "suppliers": shortlist,
        "outputs": {
            "seed": str(ROOT / "data" / "pc_prd_seed_sources.json"),
            "markdown": str(ROOT / "outputs" / "pc_prd_supplier_shortlist_40.md"),
            "csv": str(ROOT / "outputs" / "pc_prd_supplier_shortlist_40.csv"),
            "json": str(ROOT / "outputs" / "pc_prd_supplier_shortlist_40.json"),
            "run_dir": str(run_dir),
        },
    }
    (run_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


class AppHandler(BaseHTTPRequestHandler):
    def _send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path: Path) -> None:
        if not path.exists() or not path.is_file():
            self.send_error(404)
            return
        content_type = "text/html; charset=utf-8"
        if path.suffix == ".css":
            content_type = "text/css; charset=utf-8"
        elif path.suffix == ".js":
            content_type = "application/javascript; charset=utf-8"
        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        route = urlparse(self.path).path
        if route == "/api/defaults":
            self._send_json({"case": load_json(ROOT / "specs" / "pc_prd_case.json")})
            return
        if route == "/":
            self._send_file(STATIC_DIR / "index.html")
            return
        self._send_file(STATIC_DIR / route.lstrip("/"))

    def do_POST(self) -> None:
        route = urlparse(self.path).path
        if route != "/api/run":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", "0"))
        try:
            form = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            self._send_json(build_run_result(form))
        except Exception as exc:  # pragma: no cover - surfaces failures to the browser.
            self._send_json({"error": str(exc)}, status=500)

    def log_message(self, format: str, *args) -> None:
        print(f"[webapp] {self.address_string()} {format % args}")


def main() -> None:
    host = "127.0.0.1"
    port = 8765
    server = ThreadingHTTPServer((host, port), AppHandler)
    print(f"Sourcing webapp running at http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
