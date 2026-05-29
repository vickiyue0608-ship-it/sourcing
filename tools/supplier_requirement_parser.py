from pathlib import Path
import json
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from models.supplier_intelligence import RequirementItem, SourceType, SupplierType, SourcingBrief


def build_pc_supplier_test_brief() -> SourcingBrief:
    return SourcingBrief(
        category="塑胶原材料 PC 供应商",
        materials=["PC", "聚碳酸酯", "ABS"],
        processes=["改性", "聚合", "注塑材料开发"],
        supplier_types=[
            SupplierType.RAW_MATERIAL_MANUFACTURER,
            SupplierType.COMPOUNDER,
            SupplierType.DISTRIBUTOR,
        ],
        target_region="珠三角两小时车程范围",
        must_have=[
            RequirementItem(
                id="geo_prd_2h",
                dimension="geography",
                description="供应商应位于珠三角两小时车程范围内。",
                evidence_required=["注册地址", "经营地址", "官网地址", "地图位置"],
            ),
            RequirementItem(
                id="scale_revenue_500m",
                dimension="scale",
                description="营收大于 5 亿。",
                evidence_required=["官网规模说明", "公开年报", "平台规模信息", "第三方企业信息"],
            ),
            RequirementItem(
                id="scale_age_gt_5y",
                dimension="scale",
                description="成立时间大于 5 年。",
                evidence_required=["天眼查成立日期", "工商登记信息"],
            ),
            RequirementItem(
                id="quality_rohs_equipment",
                dimension="quality_technical",
                description="必须具备 RoHS 2.0、密度测试仪、阻燃仪、水分分析仪等质量和检测能力。",
                evidence_required=["官网质量页", "设备清单", "实验室介绍", "认证页面"],
            ),
            RequirementItem(
                id="technical_pc_abs_grades",
                dimension="quality_technical",
                description="必须有通用级、光学级、阻燃级 PC、ABS 等材料开发经验。",
                evidence_required=["产品页", "材料牌号列表", "TDS", "案例介绍"],
            ),
            RequirementItem(
                id="personnel_engineer_bachelor",
                dimension="personnel",
                description="要求有改性工程师，学历本科以上。",
                evidence_required=["招聘页", "团队介绍", "岗位说明", "研发团队说明"],
            ),
            RequirementItem(
                id="delivery_sample_lt_7d",
                dimension="delivery",
                description="打样时长小于 7 天。",
                evidence_required=["官网交付说明", "平台交期字段", "客服/平台资料"],
            ),
        ],
        nice_to_have=[
            RequirementItem(
                id="cost_pc_polymerization",
                dimension="cost",
                description="有 PC 聚合能力的供应商优先。",
                priority="nice_to_have",
                evidence_required=["官网生产能力", "工艺介绍", "产业链描述", "产品源头说明"],
            )
        ],
        exclusions=["纯贸易商且无法提供官网或生产能力证据", "缺少企业主体核验信息"],
        source_priority=[
            SourceType.OFFICIAL_SITE,
            SourceType.TIANYANCHA,
            SourceType.B2B_PLATFORM,
            SourceType.INDUSTRY_DIRECTORY,
            SourceType.SEARCH_ENGINE,
        ],
        scoring_weights={
            "scale_fit": 0.20,
            "geography_fit": 0.15,
            "technical_fit": 0.25,
            "quality_fit": 0.15,
            "personnel_fit": 0.08,
            "cost_fit": 0.07,
            "delivery_fit": 0.05,
            "evidence_confidence": 0.05,
        },
    )


if __name__ == "__main__":
    print(json.dumps(build_pc_supplier_test_brief().model_dump(), indent=2, ensure_ascii=False))
