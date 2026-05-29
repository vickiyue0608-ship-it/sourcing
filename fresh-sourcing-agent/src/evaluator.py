from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any


PRD_CITIES = ("广州", "深圳", "东莞", "佛山", "惠州", "江门", "中山", "珠海", "肇庆")
CURRENT_YEAR = 2026


@dataclass(frozen=True)
class RequirementResult:
    passed: bool
    reason: str


def _text(record: dict[str, Any]) -> str:
    return f"{record.get('name', '')} {record.get('location', '')} {record.get('evidence', '')}".lower()


def _has_any(text: str, terms: tuple[str, ...]) -> bool:
    return any(term.lower() in text for term in terms)


def _founded_gt_5y(text: str) -> RequirementResult:
    years = [int(match) for match in re.findall(r"(?:19|20)\d{2}", text)]
    if years and min(years) <= CURRENT_YEAR - 6:
        return RequirementResult(True, f"public profile references year {min(years)}")
    if _has_any(text, ("成立于", "创立于", "创建于", "多年", "十余年", "20余年", "二十余年")):
        return RequirementResult(True, "public profile contains age/establishment wording")
    return RequirementResult(False, "no public founding date evidence in captured source")


def evaluate_requirements(record: dict[str, Any]) -> dict[str, RequirementResult]:
    text = _text(record)
    region_pass = any(city in record.get("location", "") for city in PRD_CITIES) or "珠三角" in text
    revenue_pass = _has_any(text, ("5亿", "五亿", "50000万", "500m", "营收大于5", "营业收入5"))
    equipment_pass = (
        _has_any(text, ("rohs", "reach", "sgs", "ul", "检测设备", "测试设备", "测试仪器", "实验室"))
        and _has_any(text, ("阻燃", "燃烧", "水分", "密度", "检测", "测试"))
    )
    grade_pass = (
        _has_any(text, ("pc", "聚碳酸酯"))
        and _has_any(text, ("abs", "pc/abs"))
        and _has_any(text, ("通用", "光学", "阻燃", "改性", "合金", "工程塑料"))
    )
    engineer_pass = _has_any(text, ("改性工程师", "研发工程师")) and _has_any(text, ("本科", "学士"))
    polymerization_pass = _has_any(text, ("pc聚合", "聚碳酸酯聚合", "聚合能力", "聚合生产"))
    sampling_pass = _has_any(text, ("打样7天", "7天打样", "七天打样", "样品小于7天", "打样时长小于7天"))

    return {
        "region_prd_2h": RequirementResult(region_pass, "location is in PRD sourcing radius" if region_pass else "location needs driving-radius verification"),
        "revenue_gt_500m": RequirementResult(revenue_pass, "captured source indicates revenue scale" if revenue_pass else "requires Tianyancha/annual-report verification"),
        "founded_gt_5y": _founded_gt_5y(text),
        "quality_equipment": RequirementResult(equipment_pass, "captured source shows quality/certification/testing signals" if equipment_pass else "exact RoHS 2.0/density/flame/moisture equipment not publicly proven"),
        "pc_abs_grade_experience": RequirementResult(grade_pass, "captured source shows PC/ABS plus grade or modification experience" if grade_pass else "PC/ABS grade experience not publicly proven"),
        "modified_engineer_bachelor": RequirementResult(engineer_pass, "captured source names bachelor-level modified-material engineer" if engineer_pass else "requires HR/technical interview verification"),
        "pc_polymerization_preferred": RequirementResult(polymerization_pass, "captured source indicates PC polymerization capability" if polymerization_pass else "not publicly proven; treat only as preference gap"),
        "sampling_lt_7d": RequirementResult(sampling_pass, "captured source states sample lead time below 7 days" if sampling_pass else "requires sales/operations confirmation"),
    }


def score_candidate(record: dict[str, Any], results: dict[str, RequirementResult]) -> int:
    text = _text(record)
    score = 0
    weights = {
        "region_prd_2h": 15,
        "revenue_gt_500m": 8,
        "founded_gt_5y": 10,
        "quality_equipment": 15,
        "pc_abs_grade_experience": 25,
        "modified_engineer_bachelor": 5,
        "pc_polymerization_preferred": 7,
        "sampling_lt_7d": 5,
    }
    for key, weight in weights.items():
        if results[key].passed:
            score += weight
    if record.get("source_type") == "official_site" or _has_any(text, ("官网", "公司简介")):
        score += 5
    if _has_any(text, ("双螺杆", "实验室", "检测设备", "测试设备", "sgs", "ul", "rohs")):
        score += 5
    return min(score, 100)


def classify(results: dict[str, RequirementResult]) -> str:
    hard_keys = (
        "region_prd_2h",
        "revenue_gt_500m",
        "founded_gt_5y",
        "quality_equipment",
        "pc_abs_grade_experience",
        "modified_engineer_bachelor",
        "sampling_lt_7d",
    )
    missing = [key for key in hard_keys if not results[key].passed]
    if not missing:
        return "qualified_by_public_evidence"
    if "revenue_gt_500m" in missing or "founded_gt_5y" in missing:
        return "needs_registry_check"
    if "quality_equipment" in missing or "pc_abs_grade_experience" in missing or "modified_engineer_bachelor" in missing:
        return "needs_technical_check"
    return "candidate"


def evaluate_records(records: list[dict[str, Any]], limit: int = 40) -> list[dict[str, Any]]:
    evaluated: list[dict[str, Any]] = []
    for record in records:
        results = evaluate_requirements(record)
        hard_keys = (
            "region_prd_2h",
            "revenue_gt_500m",
            "founded_gt_5y",
            "quality_equipment",
            "pc_abs_grade_experience",
            "modified_engineer_bachelor",
            "sampling_lt_7d",
        )
        missing = [key for key in hard_keys if not results[key].passed]
        evaluated.append(
            {
                "name": record["name"],
                "location": record["location"],
                "source_type": record["source_type"],
                "url": record["url"],
                "score": score_candidate(record, results),
                "status": classify(results),
                "matched_signals": [key for key, result in results.items() if result.passed],
                "missing_fields": missing,
                "verification_notes": {key: result.reason for key, result in results.items()},
                "evidence": record["evidence"],
            }
        )
    return sorted(evaluated, key=lambda item: (-item["score"], item["name"]))[:limit]


def write_outputs(shortlist: list[dict[str, Any]], source_count: int, output_dir: Path) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "pc_prd_supplier_shortlist_40.json"
    csv_path = output_dir / "pc_prd_supplier_shortlist_40.csv"
    md_path = output_dir / "pc_prd_supplier_shortlist_40.md"

    payload = {
        "case_id": "pc_prd_2026_05_29",
        "supplier_count": len(shortlist),
        "extra_candidates_available": max(source_count - len(shortlist), 0),
        "qualification_policy": "No supplier is treated as fully qualified unless every hard requirement is evidenced from captured public sources. Missing fields are kept explicit for Tianyancha, website, and interview follow-up.",
        "shortlist": shortlist,
    }
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    fields = ("rank", "name", "location", "score", "status", "missing_fields", "source_type", "url", "evidence")
    with csv_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for index, supplier in enumerate(shortlist, start=1):
            writer.writerow(
                {
                    "rank": index,
                    "name": supplier["name"],
                    "location": supplier["location"],
                    "score": supplier["score"],
                    "status": supplier["status"],
                    "missing_fields": "; ".join(supplier["missing_fields"]),
                    "source_type": supplier["source_type"],
                    "url": supplier["url"],
                    "evidence": supplier["evidence"],
                }
            )

    lines = [
        "# PC 珠三角供应商寻源清单",
        "",
        f"- 输出供应商数：{len(shortlist)}",
        f"- 备用候选：{max(source_count - len(shortlist), 0)}",
        "- 结论口径：这是基于公开网页证据跑出的 40 家候选清单，不把未公开证明的规模、人员、打样周期当作已满足。",
        "",
        "| 排名 | 供应商 | 地区 | 分数 | 状态 | 待核验项 | 来源 |",
        "| --- | --- | --- | ---: | --- | --- | --- |",
    ]
    for index, supplier in enumerate(shortlist, start=1):
        missing = ", ".join(supplier["missing_fields"]) if supplier["missing_fields"] else "无"
        lines.append(
            f"| {index} | {supplier['name']} | {supplier['location']} | {supplier['score']} | "
            f"{supplier['status']} | {missing} | [source]({supplier['url']}) |"
        )
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"json": json_path, "csv": csv_path, "markdown": md_path}


def run_case(case_path: Path, seed_path: Path, output_dir: Path, limit: int = 40) -> dict[str, Path]:
    json.loads(case_path.read_text(encoding="utf-8"))
    seed = json.loads(seed_path.read_text(encoding="utf-8"))
    records = seed["records"]
    shortlist = evaluate_records(records, limit=limit)
    return write_outputs(shortlist, len(records), output_dir)
