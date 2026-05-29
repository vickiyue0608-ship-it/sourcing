from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class SupplierType(str, Enum):
    RAW_MATERIAL_MANUFACTURER = "raw_material_manufacturer"
    COMPOUNDER = "compounder"
    INJECTION_MOLDING_FACTORY = "injection_molding_factory"
    MOLD_FACTORY = "mold_factory"
    DISTRIBUTOR = "distributor"
    TRADER = "trader"
    UNKNOWN = "unknown"


class SourceType(str, Enum):
    OFFICIAL_SITE = "official_site"
    TIANYANCHA = "tianyancha"
    B2B_PLATFORM = "b2b_platform"
    INDUSTRY_DIRECTORY = "industry_directory"
    SEARCH_ENGINE = "search_engine"
    MAP = "map"
    OTHER = "other"


class FitDecision(str, Enum):
    QUALIFIED = "qualified"
    POSSIBLE = "possible"
    NOT_QUALIFIED = "not_qualified"
    UNKNOWN = "unknown"


class Evidence(BaseModel):
    field: str
    value: str
    source_url: str
    source_type: SourceType
    evidence_text: str
    confidence: float = Field(ge=0, le=1)
    captured_at: Optional[str] = None


class RequirementItem(BaseModel):
    id: str
    dimension: str
    description: str
    priority: str = "must_have"
    evidence_required: list[str] = Field(default_factory=list)


class SourcingBrief(BaseModel):
    category: str
    materials: list[str] = Field(default_factory=list)
    processes: list[str] = Field(default_factory=list)
    supplier_types: list[SupplierType] = Field(default_factory=list)
    target_region: str = ""
    must_have: list[RequirementItem] = Field(default_factory=list)
    nice_to_have: list[RequirementItem] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    source_priority: list[SourceType] = Field(
        default_factory=lambda: [
            SourceType.OFFICIAL_SITE,
            SourceType.TIANYANCHA,
            SourceType.B2B_PLATFORM,
            SourceType.INDUSTRY_DIRECTORY,
            SourceType.SEARCH_ENGINE,
        ]
    )
    scoring_weights: dict[str, float] = Field(default_factory=dict)


class RegistryProfile(BaseModel):
    legal_entity_name: str = ""
    credit_code: str = ""
    founded_date: str = ""
    registered_capital: str = ""
    paid_in_capital: str = ""
    legal_representative: str = ""
    company_status: str = ""
    registered_address: str = ""
    business_scope: str = ""
    industry: str = ""
    insured_employee_count: str = ""
    risk_notes: list[str] = Field(default_factory=list)
    source_url: str = ""
    queried_at: str = ""


class OfficialSiteProfile(BaseModel):
    company_intro: str = ""
    main_products: list[str] = Field(default_factory=list)
    materials: list[str] = Field(default_factory=list)
    processes: list[str] = Field(default_factory=list)
    equipment: list[str] = Field(default_factory=list)
    machine_count: str = ""
    injection_machine_tonnage_range: str = ""
    factory_area: str = ""
    employee_count: str = ""
    annual_capacity: str = ""
    certifications: list[str] = Field(default_factory=list)
    testing_equipment: list[str] = Field(default_factory=list)
    quality_capabilities: list[str] = Field(default_factory=list)
    customer_cases: list[str] = Field(default_factory=list)
    export_markets: list[str] = Field(default_factory=list)
    contact_info: dict[str, str] = Field(default_factory=dict)
    source_pages: list[str] = Field(default_factory=list)


class SupplierScores(BaseModel):
    scale_fit: float = Field(default=0, ge=0, le=100)
    geography_fit: float = Field(default=0, ge=0, le=100)
    technical_fit: float = Field(default=0, ge=0, le=100)
    quality_fit: float = Field(default=0, ge=0, le=100)
    personnel_fit: float = Field(default=0, ge=0, le=100)
    cost_fit: float = Field(default=0, ge=0, le=100)
    delivery_fit: float = Field(default=0, ge=0, le=100)
    customer_fit: float = Field(default=0, ge=0, le=100)
    evidence_confidence: float = Field(default=0, ge=0, le=100)
    overall_fit: float = Field(default=0, ge=0, le=100)


class SupplierCapabilityProfile(BaseModel):
    supplier_name: str
    legal_entity_name: str = ""
    aliases: list[str] = Field(default_factory=list)
    supplier_type: SupplierType = SupplierType.UNKNOWN
    country: str = ""
    province: str = ""
    city: str = ""
    address: str = ""
    website: str = ""
    platform_profiles: list[dict[str, str]] = Field(default_factory=list)
    official_site_profile: OfficialSiteProfile = Field(default_factory=OfficialSiteProfile)
    tianyancha_profile: RegistryProfile = Field(default_factory=RegistryProfile)
    evidence: list[Evidence] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    conflicts: list[dict[str, str]] = Field(default_factory=list)
    risk_notes: list[str] = Field(default_factory=list)
    scores: SupplierScores = Field(default_factory=SupplierScores)
    decision: FitDecision = FitDecision.UNKNOWN
    reason_to_include: str = ""


class CrawlReport(BaseModel):
    query: str
    platforms_used: list[str] = Field(default_factory=list)
    pages_visited: int = 0
    profiles_found: int = 0
    profiles_extracted: int = 0
    duplicates_merged: int = 0
    blocked_pages: list[str] = Field(default_factory=list)
    captcha_pages: list[str] = Field(default_factory=list)
    failed_urls: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class SupplierIntelligenceResult(BaseModel):
    brief: SourcingBrief
    suppliers: list[SupplierCapabilityProfile] = Field(default_factory=list)
    crawl_report: CrawlReport
