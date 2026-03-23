from pydantic import BaseModel
from typing import Optional
from enum import Enum


class SupplierStatus(str, Enum):
    SEARCHING = "searching"
    CHATTING = "chatting"
    QUOTED = "quoted"
    TIMEOUT = "timeout"
    ERROR = "error"


class Quote(BaseModel):
    unit_price: Optional[float] = None
    currency: str = "CNY"
    moq: Optional[int] = None
    delivery_days: Optional[int] = None
    payment_terms: Optional[str] = None


class Supplier(BaseModel):
    name: str
    url: Optional[str] = None
    rating: Optional[float] = None
    years_in_business: Optional[int] = None
    company_scale: Optional[str] = None
    location: Optional[str] = None
    main_products: Optional[str] = None
    transaction_volume: Optional[str] = None
    repurchase_rate: Optional[str] = None
    quote: Optional[Quote] = None
    status: SupplierStatus = SupplierStatus.SEARCHING


class CostAnalysis(BaseModel):
    price_comparison: list[dict] = []
    historical_benchmark: str = ""
    market_trend: str = ""
    tco_ranking: list[dict] = []


class Recommendation(BaseModel):
    supplier: str
    reason: str


class ProcurementReport(BaseModel):
    recommendation: Optional[Recommendation] = None
    analysis: Optional[CostAnalysis] = None
    suppliers: list[Supplier] = []


class WSMessage(BaseModel):
    type: str
    step: Optional[str] = None
    status: Optional[str] = None
    message: Optional[str] = None
    index: Optional[int] = None
    supplier: Optional[dict] = None
    image_base64: Optional[str] = None
    session_id: Optional[str] = None
    data: Optional[dict] = None
