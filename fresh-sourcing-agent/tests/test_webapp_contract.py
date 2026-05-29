from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "webapp"))

from server import build_codex_prompt, build_run_result  # noqa: E402


def assert_true(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def test_webapp_run_contract() -> None:
    form = {
        "category": "塑胶原材料 PC",
        "region": "珠三角两个小时车程",
        "scale": "营收大于 5 亿，成立超过 5 年",
        "quality": "RoHS 2.0、密度测试仪、阻燃仪、水分分析仪",
        "customer": "PC、ABS、PC/ABS 开发经验",
        "delivery": "打样小于 7 天",
        "target_count": 40,
        "use_codex": False,
    }
    prompt = build_codex_prompt(form)
    assert_true("不要编造" in prompt, "prompt must forbid fabricated data")
    assert_true("40 家" in prompt, "prompt should carry target count")

    result = build_run_result(form)
    assert_true(result["supplier_count"] == 40, "web run should return 40 suppliers")
    assert_true(result["mode"] == "verified_seed_pool", "default mode should not call live Codex")
    assert_true(result["suppliers"][0]["url"].startswith("http"), "supplier source URL required")
    assert_true(Path(result["outputs"]["run_dir"]).exists(), "run directory should be written")


if __name__ == "__main__":
    test_webapp_run_contract()
    print("webapp_contract_tests: ok")
