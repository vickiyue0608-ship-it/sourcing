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

## Web Workbench

```powershell
python webapp/server.py
```

Open `http://127.0.0.1:8765`.

The web app accepts sourcing requirements, generates the Codex live-search prompt, runs the evidence scorer, and renders the supplier shortlist. By default it uses the verified seed pool. If `调用 Codex live search` is enabled, the backend invokes:

```powershell
codex exec --search --sandbox workspace-write
```

Codex output is written under `runs/` for review and is ignored by Git.
