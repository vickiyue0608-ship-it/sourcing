from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from evaluator import run_case  # noqa: E402


def assert_true(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def test_pc_case_outputs_40_source_backed_suppliers() -> None:
    paths = run_case(
        case_path=ROOT / "specs" / "pc_prd_case.json",
        seed_path=ROOT / "data" / "pc_prd_seed_sources.json",
        output_dir=ROOT / "outputs",
        limit=40,
    )
    payload = json.loads(paths["json"].read_text(encoding="utf-8"))
    shortlist = payload["shortlist"]

    assert_true(payload["supplier_count"] == 40, "expected exactly 40 suppliers")
    assert_true(len(shortlist) == 40, "shortlist length should be 40")
    assert_true(payload["extra_candidates_available"] >= 1, "expected at least one reserve candidate")

    for supplier in shortlist:
        assert_true(supplier["name"], "supplier name cannot be empty")
        assert_true(supplier["url"].startswith("http"), f"{supplier['name']} needs a public source URL")
        assert_true(supplier["evidence"], f"{supplier['name']} needs captured evidence")
        assert_true("TODO" not in supplier["evidence"].upper(), f"{supplier['name']} evidence cannot be placeholder")
        if supplier["status"] == "qualified_by_public_evidence":
            assert_true(not supplier["missing_fields"], f"{supplier['name']} cannot be qualified with missing fields")


if __name__ == "__main__":
    test_pc_case_outputs_40_source_backed_suppliers()
    print("pc_case_tests: ok")
