# Fresh Supplier Sourcing Agent Design

## Spec Review Conclusion

The previous SRM implementation is quote/RFQ-oriented and carries old CrewAI, Alibaba chat, and cost-analysis assumptions. The rebuilt solution must be a standalone supplier discovery and evidence collection system. It should not depend on the previous SRM workflow, supplier chat flow, or quotation model.

The product outcome for this iteration is not a final qualified vendor award. It is a tested sourcing shortlist for the user's PC plastic raw-material case, with at least 40 real supplier candidates and explicit evidence for why each candidate entered the list.

## User Test Case

Find suppliers for plastic raw material PC.

Requirements:

- Region: within roughly two hours of the Pearl River Delta supply network.
- Scale: revenue above RMB 500M, founded more than five years ago.
- Technical and quality: RoHS 2.0, density tester, flame-retardancy tester, moisture analyzer.
- Material experience: general-grade, optical-grade, and flame-retardant PC and ABS.
- Personnel: modified-plastics engineers with bachelor degree or above.
- Cost preference: PC polymerization capability is preferred.
- Delivery: sampling lead time under seven days.

## Delivery Standard

The first delivery must produce a list of 40 supplier candidates. A supplier can enter the list when there is a public source tying the company to PC, PC/ABS, polycarbonate, modified plastics, optical PC, flame-retardant PC, engineering plastics, or related raw-material capabilities.

The list must not claim that a supplier satisfies a hard requirement unless evidence supports it. Unknown fields remain unknown. Revenue, age, equipment, personnel, polymerization capability, and sample lead time require specific evidence or remain missing.

## Architecture

The new implementation lives under `fresh-sourcing-agent/` and is isolated from the legacy SRM code.

Modules:

- `specs/pc_prd_case.json`: structured version of the user's test case.
- `data/pc_prd_seed_sources.json`: public-source candidate inputs with URLs and evidence snippets.
- `src/evaluator.py`: deterministic evidence-based scoring and missing-field detection.
- `src/run_pc_case.py`: CLI runner that loads the test case, evaluates candidates, and writes JSON, CSV, and Markdown outputs.
- `tests/test_pc_case.py`: verifies the run produces at least 40 candidates and does not mark missing hard requirements as satisfied.

## Evidence Rules

- Search snippets or directory pages can identify candidates, but they cannot prove hard requirements such as revenue or lab equipment unless the snippet says so clearly.
- Official website evidence is preferred.
- B2B platform evidence is acceptable for candidate discovery and product coverage.
- Registry or Tianyancha fields are not fabricated. If not checked in this run, founding date and revenue remain missing.
- Candidate count is separate from qualification. The output may contain 40 candidates while many remain `needs_verification`.

## Output

The runner writes:

- `fresh-sourcing-agent/outputs/pc_prd_supplier_shortlist_40.json`
- `fresh-sourcing-agent/outputs/pc_prd_supplier_shortlist_40.csv`
- `fresh-sourcing-agent/outputs/pc_prd_supplier_shortlist_40.md`

Each row includes:

- Supplier name.
- Location.
- Source URL.
- Source type.
- Evidence summary.
- Matched signals.
- Missing hard requirements.
- Fit status.
- Score.

## Fit Status

- `candidate`: relevant supplier evidence exists, but hard requirements are not fully proven.
- `needs_registry_check`: candidate needs Tianyancha or registry verification for founding date, revenue, and legal entity.
- `needs_technical_check`: candidate needs website, catalog, certification, or sales follow-up for technical/quality details.
- `qualified_by_public_evidence`: all hard requirements are proven by public evidence. This status is expected to be rare in the first run.

## Test And Acceptance

Acceptance criteria:

- The implementation is standalone under `fresh-sourcing-agent/`.
- The PC test run produces at least 40 suppliers.
- Every supplier has a non-empty name, source URL, and evidence summary.
- No supplier is marked fully qualified unless every hard requirement has evidence.
- Outputs are committed on a branch, not pushed to `main`.

## Self-Review Notes

- No placeholder or TBD remains.
- The scope is limited to supplier discovery and evidence output, not RFQ or negotiation.
- The 40-supplier requirement is interpreted as 40 sourced candidates, not 40 fully qualified suppliers.
- The system explicitly separates candidate discovery from hard-requirement qualification to avoid fabricated conclusions.
