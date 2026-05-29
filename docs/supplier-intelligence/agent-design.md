# Industrial Supplier Intelligence Agent Design

## Goal

Build a requirement-driven sourcing agent for industrial supplier discovery and due diligence. The agent focuses on finding qualified suppliers and collecting evidence about their capabilities, not on RFQ or price negotiation.

## Business Flow

1. Parse the buyer's sourcing request into structured requirements.
2. Discover candidate suppliers by category, material, process, region, and capability keywords.
3. Prefer the supplier's official website for company profile, products, equipment, certifications, cases, sample lead time, and R&D capability.
4. Use Tianyancha or equivalent registry sources to verify legal entity, founding date, registration profile, address, and business scope.
5. Use Alibaba, 1688, HC360, Made-in-China, industry directories, and exhibition pages only when official website evidence is missing or incomplete.
6. Merge duplicate company names, brands, domains, and legal entities into one supplier profile.
7. Score each supplier against must-have and nice-to-have requirements.
8. Output a ranked shortlist with evidence links, missing fields, confidence, and follow-up questions.

## System Modules

### Requirement Parser

Input: natural language demand such as "PC raw material supplier in Pearl River Delta, revenue over 500M, sample under 7 days".

Output: `SourcingBrief`, including category, materials, processes, supplier types, region, must-have requirements, nice-to-have requirements, exclusions, source priority, and scoring weights.

### Candidate Discovery

Search query groups should be generated from:

- Material terms: `PC`, `聚碳酸酯`, `ABS`, `PC/ABS`.
- Process terms: `改性`, `聚合`, `塑胶原料`, `工程塑料`, `阻燃`, `光学级`.
- Region terms: `广东`, `深圳`, `东莞`, `广州`, `佛山`, `惠州`, `中山`, `珠海`.
- Capability terms: `RoHS`, `阻燃测试`, `密度测试`, `水分分析`, `实验室`, `研发中心`.

### Official Site Extractor

The official website is the preferred source. It should extract:

- Company introduction.
- Factory and production base locations.
- Product categories and material grades.
- Testing equipment and lab capabilities.
- Certifications and compliance claims.
- R&D team, engineer roles, and hiring signals.
- Sample, delivery, and technical support language.

### Registry Verifier

Use Tianyancha through the user's authenticated session for point-by-point checks. The agent must not bypass CAPTCHA, paywalls, login limits, or private access controls.

Registry fields:

- Legal company name.
- Founded date.
- Registered address.
- Business scope.
- Registration capital.
- Operating status.
- Shareholders or group relationship when relevant.
- Industry classification.

### Platform Fallback Extractor

Use B2B and industry platforms only when official website evidence is missing. Extract only supplier-facing public fields:

- Company profile.
- Main products.
- Factory scale.
- Certifications.
- Platform years.
- Lead time fields.
- Contact and location fields.

### Evidence Store

Every extracted claim must keep:

- Source type.
- URL.
- Page title.
- Extracted text.
- Timestamp.
- Confidence.

### Evaluation Engine

The evaluator marks each requirement as:

- `qualified`: evidence directly satisfies the requirement.
- `possible`: evidence suggests fit but is incomplete.
- `not_qualified`: evidence conflicts with the requirement.
- `unknown`: no usable evidence found.

Suppliers missing hard requirements remain candidates only when the missing field is recoverable by follow-up.

## First Test Case

The first executable test brief is PC raw material supplier sourcing in the Pearl River Delta:

- Geography: within two hours driving distance in the Pearl River Delta.
- Scale: revenue over RMB 500M and founded more than five years ago.
- Quality and technical: RoHS 2.0, density tester, flame retardancy tester, moisture analyzer.
- Material experience: general-grade, optical-grade, flame-retardant PC and ABS.
- Personnel: modification engineers with bachelor's degree or above.
- Cost preference: PC polymerization capability.
- Delivery: sample lead time under seven days.

## Implementation Path

1. Keep this agent separate from the existing RFQ-oriented sourcing flow.
2. Use `models/supplier_intelligence.py` as the canonical schema for sourcing intelligence results.
3. Use `tools/supplier_requirement_parser.py` as the first regression fixture for requirement parsing.
4. Add official-site crawling and extraction as the next module.
5. Add Tianyancha browser-assisted verification after candidate discovery and deduplication.
6. Add anti-bot browser support only for high-friction sites, and keep it behind explicit site-level policies.
7. Add scoring and report export after evidence extraction is stable.

## Current Assets

- Agent instruction: `knowledge/supplier_intelligence_agent.md`
- Pydantic schemas: `models/supplier_intelligence.py`
- PC test parser: `tools/supplier_requirement_parser.py`
- Raw test brief: `data/test_briefs/pc_supplier_pearl_river_delta.json`
- Test plan: `docs/supplier-intelligence/pc-supplier-test-plan.md`
