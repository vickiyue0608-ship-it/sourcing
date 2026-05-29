import argparse
import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
import re
import sys
from pathlib import Path
from typing import Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, unquote, urljoin, urlparse
from urllib.request import Request, urlopen

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from models.supplier_intelligence import (  # noqa: E402
    CrawlReport,
    Evidence,
    FitDecision,
    OfficialSiteProfile,
    SourceType,
    SupplierCapabilityProfile,
    SupplierIntelligenceResult,
    SupplierScores,
)
from tools.supplier_requirement_parser import build_pc_supplier_test_brief  # noqa: E402

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/125.0 Safari/537.36"
)

OFFICIAL_HINTS = (
    "about",
    "company",
    "profile",
    "product",
    "quality",
    "cert",
    "lab",
    "研发",
    "质量",
    "产品",
    "关于",
    "公司",
)

PLATFORM_DOMAINS = (
    "1688.com",
    "alibaba.com",
    "hc360.com",
    "made-in-china.com",
    "globalsources.com",
    "gys.cn",
    "industrysourcing.cn",
    "qcc.com",
    "tianyancha.com",
    "aiqicha.baidu.com",
)

EXCLUDED_DOMAINS = (
    ".gov.cn",
    "gov.cn",
    "baike.baidu.com",
    "zhihu.com",
    "chinanews.com",
    "people.com.cn",
    "xinhuanet.com",
    "sohu.com",
    "163.com",
    "qq.com",
)

QUALITY_TERMS = ("RoHS", "RoHS 2.0", "密度", "阻燃", "水分", "测试仪", "分析仪", "实验室")
TECH_TERMS = ("PC", "聚碳酸酯", "ABS", "通用级", "光学级", "阻燃级", "改性")
PERSONNEL_TERMS = ("改性工程师", "工程师", "本科", "研发团队", "研发人员")
DELIVERY_TERMS = ("打样", "样品", "交期", "7天", "七天", "快速交付")
POLYMER_TERMS = ("PC聚合", "聚碳酸酯聚合", "聚合装置", "聚合能力")
REGION_TERMS = ("深圳", "东莞", "广州", "佛山", "惠州", "中山", "珠海", "江门", "广东")


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str = ""


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_title = False
        self.title_parts: list[str] = []
        self.links: list[SearchResult] = []
        self.current_href = ""
        self.current_text: list[str] = []

    def handle_starttag(self, tag: str, attrs):
        attrs_dict = dict(attrs)
        if tag == "title":
            self.in_title = True
        if tag == "a":
            href = attrs_dict.get("href", "")
            if href:
                self.current_href = href
                self.current_text = []

    def handle_endtag(self, tag: str):
        if tag == "title":
            self.in_title = False
        if tag == "a" and self.current_href:
            text = normalize_text(" ".join(self.current_text))
            if text:
                self.links.append(SearchResult(title=text, url=self.current_href))
            self.current_href = ""
            self.current_text = []

    def handle_data(self, data: str):
        if self.in_title:
            self.title_parts.append(data)
        if self.current_href:
            self.current_text.append(data)


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip_depth = 0
        self.title_parts: list[str] = []
        self.in_title = False
        self.text_parts: list[str] = []
        self.links: list[tuple[str, str]] = []
        self.current_href = ""
        self.current_text: list[str] = []

    def handle_starttag(self, tag: str, attrs):
        attrs_dict = dict(attrs)
        if tag in {"script", "style", "noscript", "svg"}:
            self.skip_depth += 1
        if tag == "title":
            self.in_title = True
        if tag == "a":
            href = attrs_dict.get("href", "")
            if href:
                self.current_href = href
                self.current_text = []

    def handle_endtag(self, tag: str):
        if tag in {"script", "style", "noscript", "svg"} and self.skip_depth:
            self.skip_depth -= 1
        if tag == "title":
            self.in_title = False
        if tag == "a" and self.current_href:
            text = normalize_text(" ".join(self.current_text))
            if text:
                self.links.append((text, self.current_href))
            self.current_href = ""
            self.current_text = []

    def handle_data(self, data: str):
        if self.skip_depth:
            return
        if self.in_title:
            self.title_parts.append(data)
        text = normalize_text(data)
        if text:
            self.text_parts.append(text)
        if self.current_href:
            self.current_text.append(data)

    @property
    def title(self) -> str:
        return normalize_text(" ".join(self.title_parts))

    @property
    def text(self) -> str:
        return normalize_text(" ".join(self.text_parts))


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def fetch_url(url: str, timeout: int = 12) -> tuple[str, str]:
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"})
    with urlopen(request, timeout=timeout) as response:
        raw = response.read(2_000_000)
        charset = response.headers.get_content_charset() or "utf-8"
    if charset.lower() == "utf-8":
        head = raw[:2000].decode("ascii", errors="ignore")
        match = re.search(r"charset=[\"']?([\w-]+)", head, re.IGNORECASE)
        if match:
            charset = match.group(1)
    return raw.decode(charset, errors="ignore"), charset


def clean_search_url(url: str) -> str:
    if url.startswith("/url?") or url.startswith("https://www.bing.com/ck/"):
        parsed = urlparse(url)
        params = parse_qs(parsed.query)
        for key in ("q", "u"):
            if params.get(key):
                value = params[key][0]
                return unquote(value[2:] if value.startswith("a1") else value)
    return url


def source_type_for_url(url: str) -> SourceType:
    netloc = urlparse(url).netloc.lower()
    if any(domain in netloc for domain in PLATFORM_DOMAINS):
        if "tianyancha" in netloc:
            return SourceType.TIANYANCHA
        return SourceType.B2B_PLATFORM
    return SourceType.OFFICIAL_SITE


def is_relevant_candidate(title: str, url: str) -> bool:
    parsed = urlparse(url)
    netloc = parsed.netloc.lower()
    if any(domain in netloc for domain in EXCLUDED_DOMAINS):
        return False
    haystack = f"{title} {unquote(parsed.path)} {netloc}".lower()
    material_hit = any(term.lower() in haystack for term in ("pc", "abs", "聚碳酸酯", "工程塑料", "改性塑料", "塑胶", "塑料"))
    supplier_hit = any(term in haystack for term in ("公司", "厂家", "供应商", "新材料", "科技", "实业", "股份", "集团", "制造", "化工"))
    return material_hit and supplier_hit


def has_supplier_evidence(supplier: SupplierCapabilityProfile) -> bool:
    evidence_fields = {e.field for e in supplier.evidence}
    return bool(evidence_fields - {"candidate_source"}) and bool(
        {"materials", "processes", "testing_equipment", "quality_capabilities", "geography", "personnel", "pc_polymerization"}
        & evidence_fields
    )


def generate_queries() -> list[str]:
    return [
        "广东 PC 聚碳酸酯 改性 工程塑料 RoHS 阻燃 光学级 供应商",
        "珠三角 PC ABS 改性塑料 密度测试 阻燃测试 水分分析 供应商",
        "深圳 东莞 广州 聚碳酸酯 PC 改性 工程塑料 研发 实验室",
        "广东 PC 聚合 聚碳酸酯 生产厂家 工程塑料",
    ]


def load_seed_results() -> list[SearchResult]:
    seed_path = PROJECT_ROOT / "data" / "seed_urls" / "pc_supplier_prd.json"
    if not seed_path.exists():
        return []
    data = json.loads(seed_path.read_text(encoding="utf-8"))
    results = []
    for item in data.get("urls", []):
        url = item.get("url", "")
        title = item.get("title", url)
        if url:
            results.append(SearchResult(title=title, url=url, snippet=item.get("note", "")))
    return results


def search_web(query: str, max_results: int) -> list[SearchResult]:
    search_urls = [
        f"https://www.bing.com/search?q={quote(query)}",
        f"https://duckduckgo.com/html/?q={quote(query)}",
    ]
    found: list[SearchResult] = []
    seen: set[str] = set()
    for search_url in search_urls:
        try:
            html, _ = fetch_url(search_url)
        except (HTTPError, URLError, TimeoutError, OSError):
            continue
        parser = LinkParser()
        parser.feed(html)
        for item in parser.links:
            url = clean_search_url(item.url)
            if url.startswith("/"):
                url = urljoin(search_url, url)
            if not url.startswith("http"):
                continue
            netloc = urlparse(url).netloc.lower()
            if not netloc or "bing.com" in netloc or "duckduckgo.com" in netloc:
                continue
            if url in seen:
                continue
            if not is_relevant_candidate(item.title, url):
                continue
            seen.add(url)
            found.append(SearchResult(title=item.title, url=url))
            if len(found) >= max_results:
                return found
    return found


def pick_relevant_links(base_url: str, links: Iterable[tuple[str, str]], limit: int = 3) -> list[str]:
    candidates: list[str] = []
    base_domain = urlparse(base_url).netloc
    for text, href in links:
        joined = urljoin(base_url, href)
        parsed = urlparse(joined)
        if parsed.netloc != base_domain:
            continue
        haystack = f"{text} {parsed.path}".lower()
        if any(hint.lower() in haystack for hint in OFFICIAL_HINTS):
            clean = parsed._replace(fragment="", query="").geturl()
            if clean not in candidates:
                candidates.append(clean)
        if len(candidates) >= limit:
            break
    return candidates


def snippets_for_terms(text: str, terms: Iterable[str], max_items: int = 4) -> list[tuple[str, str]]:
    snippets: list[tuple[str, str]] = []
    for term in terms:
        pattern = re.compile(re.escape(term), re.IGNORECASE)
        match = pattern.search(text)
        if not match:
            continue
        start = max(match.start() - 70, 0)
        end = min(match.end() + 110, len(text))
        snippets.append((term, normalize_text(text[start:end])))
        if len(snippets) >= max_items:
            break
    return snippets


def add_evidence(
    supplier: SupplierCapabilityProfile,
    field: str,
    value: str,
    url: str,
    source_type: SourceType,
    text: str,
    confidence: float,
):
    supplier.evidence.append(
        Evidence(
            field=field,
            value=value,
            source_url=url,
            source_type=source_type,
            evidence_text=text[:500],
            confidence=confidence,
            captured_at=datetime.now(timezone.utc).isoformat(),
        )
    )


def infer_supplier_name(title: str, url: str) -> str:
    cleaned = re.split(r"[-_|—]", title or "")[0].strip()
    if cleaned and len(cleaned) >= 2:
        return cleaned[:80]
    domain = urlparse(url).netloc.replace("www.", "")
    return domain


def update_profile_from_text(supplier: SupplierCapabilityProfile, url: str, title: str, text: str):
    source_type = source_type_for_url(url)
    profile = supplier.official_site_profile
    if source_type == SourceType.OFFICIAL_SITE and not supplier.website:
        supplier.website = f"{urlparse(url).scheme}://{urlparse(url).netloc}"

    if not profile.company_intro and text:
        profile.company_intro = text[:500]
    if url not in profile.source_pages:
        profile.source_pages.append(url)

    buckets = [
        ("materials", TECH_TERMS, profile.materials),
        ("testing_equipment", QUALITY_TERMS, profile.testing_equipment),
        ("quality_capabilities", ("RoHS", "ISO", "UL", "SGS", "检测", "实验室"), profile.quality_capabilities),
        ("processes", ("改性", "挤出", "注塑", "造粒", "聚合"), profile.processes),
        ("delivery_claims", DELIVERY_TERMS, profile.customer_cases),
    ]
    for field, terms, target in buckets:
        for term, snippet in snippets_for_terms(text, terms):
            if term not in target:
                target.append(term)
            add_evidence(supplier, field, term, url, source_type, snippet, 0.75)

    for term, snippet in snippets_for_terms(text, REGION_TERMS, max_items=2):
        if not supplier.province and term == "广东":
            supplier.province = "广东"
        if term != "广东" and not supplier.city:
            supplier.city = term
        add_evidence(supplier, "geography", term, url, source_type, snippet, 0.65)

    for term, snippet in snippets_for_terms(text, PERSONNEL_TERMS, max_items=3):
        add_evidence(supplier, "personnel", term, url, source_type, snippet, 0.55)

    for term, snippet in snippets_for_terms(text, POLYMER_TERMS, max_items=2):
        add_evidence(supplier, "pc_polymerization", term, url, source_type, snippet, 0.55)


def score_supplier(supplier: SupplierCapabilityProfile):
    fields = {e.field for e in supplier.evidence}
    evidence_text = " ".join(f"{e.value} {e.evidence_text}" for e in supplier.evidence)

    supplier.scores.geography_fit = 100 if "geography" in fields else 0
    supplier.scores.technical_fit = 100 if {"materials", "processes"} & fields else 0
    supplier.scores.quality_fit = 100 if "testing_equipment" in fields or "quality_capabilities" in fields else 0
    supplier.scores.personnel_fit = 70 if "personnel" in fields else 0
    supplier.scores.cost_fit = 80 if "pc_polymerization" in fields else 0
    supplier.scores.delivery_fit = 70 if "delivery_claims" in fields else 0
    supplier.scores.evidence_confidence = round(
        sum(e.confidence for e in supplier.evidence) / max(len(supplier.evidence), 1) * 100, 2
    )

    supplier.scores.scale_fit = 0
    if supplier.tianyancha_profile.founded_date:
        supplier.scores.scale_fit += 50

    rohs_hit = "RoHS" in evidence_text or "ROHS" in evidence_text
    density_tester_hit = bool(re.search(r"密度(测试|检测|仪|计)", evidence_text))
    flame_tester_hit = bool(re.search(r"(阻燃|燃烧).{0,8}(测试|检测|仪|设备)", evidence_text))
    moisture_hit = bool(re.search(r"水分.{0,8}(分析|测试|检测|仪)", evidence_text))
    grade_hit = all(term in evidence_text for term in ("PC", "ABS")) and (
        "通用级" in evidence_text or "光学级" in evidence_text or "阻燃级" in evidence_text or "阻燃" in evidence_text
    )
    personnel_hit = "改性工程师" in evidence_text and "本科" in evidence_text
    delivery_hit = bool(re.search(r"(打样|样品).{0,12}(7天|七天|7\s*个工作日)", evidence_text))

    supplier.scores.quality_fit = round(
        sum([rohs_hit, density_tester_hit, flame_tester_hit, moisture_hit]) / 4 * 100,
        2,
    )
    supplier.scores.technical_fit = 100 if grade_hit else (60 if {"materials", "processes"} & fields else 0)
    supplier.scores.personnel_fit = 100 if personnel_hit else (35 if "personnel" in fields else 0)
    supplier.scores.delivery_fit = 100 if delivery_hit else 0

    supplier.missing_fields = []
    required_checks = {
        "geo_prd_2h": supplier.scores.geography_fit > 0,
        "scale_revenue_500m": False,
        "scale_age_gt_5y": bool(supplier.tianyancha_profile.founded_date),
        "quality_rohs_equipment": rohs_hit and density_tester_hit and flame_tester_hit and moisture_hit,
        "technical_pc_abs_grades": grade_hit,
        "personnel_engineer_bachelor": personnel_hit,
        "delivery_sample_lt_7d": delivery_hit,
    }
    supplier.missing_fields = [key for key, passed in required_checks.items() if not passed]

    weights = {
        "scale_fit": 0.2,
        "geography_fit": 0.15,
        "technical_fit": 0.25,
        "quality_fit": 0.15,
        "personnel_fit": 0.08,
        "cost_fit": 0.07,
        "delivery_fit": 0.05,
        "evidence_confidence": 0.05,
    }
    supplier.scores.overall_fit = round(
        sum(getattr(supplier.scores, key) * weight for key, weight in weights.items()), 2
    )
    if not supplier.evidence:
        supplier.decision = FitDecision.UNKNOWN
        supplier.reason_to_include = "未抓取到可用公开证据。"
    elif supplier.missing_fields:
        supplier.decision = FitDecision.POSSIBLE
        supplier.reason_to_include = "抓取到部分公开证据，但仍缺少硬性条件核验证据。"
    else:
        supplier.decision = FitDecision.QUALIFIED
        supplier.reason_to_include = "公开证据覆盖了当前硬性条件；仍建议人工复核关键字段。"


async def run_supplier_intelligence(requirement: str, max_candidates: int = 8) -> SupplierIntelligenceResult:
    brief = build_pc_supplier_test_brief()
    report = CrawlReport(query=requirement)
    suppliers_by_domain: dict[str, SupplierCapabilityProfile] = {}

    for item in load_seed_results():
        if len(suppliers_by_domain) >= max_candidates:
            break
        if not is_relevant_candidate(item.title, item.url):
            continue
        domain = urlparse(item.url).netloc.lower().replace("www.", "")
        supplier = SupplierCapabilityProfile(
            supplier_name=infer_supplier_name(item.title, item.url),
            website=item.url if source_type_for_url(item.url) == SourceType.OFFICIAL_SITE else "",
        )
        suppliers_by_domain[domain] = supplier
        add_evidence(supplier, "candidate_source", item.title, item.url, SourceType.SEARCH_ENGINE, item.snippet or item.title, 0.6)
    if suppliers_by_domain:
        report.platforms_used.append("seed_urls:data/seed_urls/pc_supplier_prd.json")

    for query in generate_queries():
        if len(suppliers_by_domain) >= max_candidates:
            break
        report.platforms_used.append(f"search:{query}")
        for item in search_web(query, max_results=max_candidates):
            domain = urlparse(item.url).netloc.lower().replace("www.", "")
            if not domain or domain in suppliers_by_domain:
                continue
            source_type = source_type_for_url(item.url)
            supplier = SupplierCapabilityProfile(
                supplier_name=infer_supplier_name(item.title, item.url),
                website=item.url if source_type == SourceType.OFFICIAL_SITE else "",
            )
            suppliers_by_domain[domain] = supplier
            add_evidence(supplier, "candidate_source", item.title, item.url, SourceType.SEARCH_ENGINE, item.title, 0.45)
            if len(suppliers_by_domain) >= max_candidates:
                break
        if len(suppliers_by_domain) >= max_candidates:
            break

    for domain, supplier in suppliers_by_domain.items():
        start_url = supplier.website or next((e.source_url for e in supplier.evidence), "")
        if not start_url:
            continue
        urls_to_visit = [start_url]
        visited: set[str] = set()
        while urls_to_visit and len(visited) < 4:
            url = urls_to_visit.pop(0)
            if url in visited:
                continue
            visited.add(url)
            report.pages_visited += 1
            try:
                html, _ = fetch_url(url)
            except HTTPError as exc:
                report.failed_urls.append(f"{url} | HTTP {exc.code}")
                if exc.code in {401, 403, 429}:
                    report.blocked_pages.append(url)
                continue
            except (URLError, TimeoutError, OSError) as exc:
                report.failed_urls.append(f"{url} | {exc}")
                continue

            parser = TextExtractor()
            parser.feed(html)
            title = parser.title
            if supplier.supplier_name == domain and title:
                supplier.supplier_name = infer_supplier_name(title, url)
            update_profile_from_text(supplier, url, title, parser.text)

            if len(visited) == 1 and source_type_for_url(url) == SourceType.OFFICIAL_SITE:
                urls_to_visit.extend(pick_relevant_links(url, parser.links))

    for supplier in suppliers_by_domain.values():
        score_supplier(supplier)
        supplier.risk_notes.append("天眼查/工商字段未自动登录核验时，不可将成立时间、营收、法定主体视为已确认。")

    suppliers = sorted(
        (supplier for supplier in suppliers_by_domain.values() if has_supplier_evidence(supplier)),
        key=lambda item: item.scores.overall_fit,
        reverse=True,
    )
    report.profiles_found = len(suppliers)
    report.profiles_extracted = sum(1 for supplier in suppliers if supplier.evidence)
    if not suppliers:
        report.notes.append("未从公开搜索结果中抽取到候选供应商；请检查网络、搜索引擎反爬或改用已登录浏览器搜索。")
    return SupplierIntelligenceResult(brief=brief, suppliers=suppliers, crawl_report=report)


def result_to_report_dict(result: SupplierIntelligenceResult) -> dict:
    return {
        "mode": "supplier_intelligence",
        "warning": "结果只包含公开页面中实际抓取到的证据；unknown/missing 不代表供应商不具备能力，只代表本次未取得证据。",
        "brief": result.brief.model_dump(mode="json"),
        "suppliers": [supplier.model_dump(mode="json") for supplier in result.suppliers],
        "crawl_report": result.crawl_report.model_dump(mode="json"),
    }


def main():
    parser = argparse.ArgumentParser(description="Run supplier intelligence sourcing without fabricated data.")
    parser.add_argument("requirement", nargs="?", default="塑胶原材料 PC 供应商，珠三角两小时车程，营收大于5亿")
    parser.add_argument("--max-candidates", type=int, default=8)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    result = asyncio.run(run_supplier_intelligence(args.requirement, args.max_candidates))
    payload = result_to_report_dict(result)
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
