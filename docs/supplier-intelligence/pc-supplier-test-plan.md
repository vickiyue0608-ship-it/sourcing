# PC Supplier Sourcing Test Plan

## Purpose

Use this test case to verify whether the Industrial Supplier Discovery and Due Diligence Agent can turn a concrete sourcing request into a structured, evidence-backed supplier evaluation workflow.

## User Request

Find suppliers for plastic raw material PC.

Requirements:

1. Geography
   - Within two hours' driving distance in the Pearl River Delta.

2. Scale
   - Revenue greater than 500 million RMB.
   - Founded more than 5 years ago.

3. Technical and Quality
   - Must have RoHS 2.0.
   - Must have density tester, flame retardancy tester, moisture analyzer, and related testing equipment.
   - Must have development experience for general-grade, optical-grade, and flame-retardant PC and ABS.

4. Personnel
   - Must have modification engineers.
   - Modification engineers should have bachelor degree or above.

5. Cost
   - Suppliers with PC polymerization capability are preferred.

6. Delivery
   - Sampling lead time must be less than 7 days.

## Expected Parsed Brief

Hard requirements:

- Located within the Pearl River Delta two-hour driving range.
- Founded more than 5 years ago.
- Evidence of revenue greater than 500 million RMB.
- Evidence of RoHS 2.0 or equivalent compliance.
- Evidence of density tester, flame retardancy tester, moisture analyzer.
- Evidence of general-grade, optical-grade, and flame-retardant PC/ABS development experience.
- Evidence of modification engineer capability.
- Evidence that sampling lead time is less than 7 days.

Preferred requirements:

- PC polymerization capability.

Exclusions:

- Pure traders without production or technical evidence.
- Suppliers without official website evidence and without registry verification.

## Source Strategy

1. Official website first:
   - Company intro
   - Product center
   - Quality and testing lab
   - Equipment list
   - Certifications
   - R&D team
   - Delivery or sampling page

2. Tianyancha second:
   - Company legal entity
   - Founded date
   - Registered capital
   - Registered address
   - Business scope
   - Industry
   - Insured employee count
   - Risk notes

3. Fallback platforms:
   - Alibaba
   - 1688
   - HC360
   - Made-in-China
   - Plastic industry directories

## Pass Criteria

The agent passes this test if it can produce:

- A structured sourcing brief.
- Candidate supplier list with discovery source.
- Official website extraction records.
- Tianyancha verification records or needs_manual_verification flags.
- Evidence-backed scores for scale, geography, technical, quality, personnel, cost, delivery, and evidence confidence.
- A clear qualified, possible, not_qualified, or unknown decision for each supplier.

The agent fails this test if it:

- Treats PC as personal computer instead of polycarbonate.
- Treats vague marketing language as strong technical evidence.
- Uses B2B platform data before checking official websites.
- Claims Tianyancha proves manufacturing capability by itself.
- Invents missing revenue, equipment, personnel, or delivery data.

