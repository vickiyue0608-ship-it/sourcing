# Fresh Supplier Sourcing Agent

Standalone supplier discovery and evidence scoring for industrial sourcing.

This rebuild intentionally does not use the legacy SRM CrewAI/RFQ flow. It takes a concrete sourcing case, evaluates real public-source candidate evidence, and writes a shortlist where unknown fields stay unknown.

## Run

```powershell
python src/run_pc_case.py
```

Outputs:

- `outputs/pc_prd_supplier_shortlist_40.json`
- `outputs/pc_prd_supplier_shortlist_40.csv`
- `outputs/pc_prd_supplier_shortlist_40.md`

## Rule

Supplier names, URLs, and evidence summaries must come from public source records. The evaluator must not invent revenue, founding date, equipment, personnel, polymerization, or delivery evidence.
