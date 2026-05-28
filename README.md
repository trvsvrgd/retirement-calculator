# Retirement Calculator

Workspace scaffold for a retirement planning engine built on historical balance sheet snapshots.

## Start the local app

On Windows:

```powershell
.\Start_RetirementCalculator.bat
```

The launcher starts the FastAPI backend at `http://127.0.0.1:8000`, starts the React/Vite frontend at `http://127.0.0.1:5173`, checks local Ollama availability, and opens the browser. Ollama is optional for manual entry and deterministic simulation, but required for local LLM-assisted messy budget parsing.

Current scope:

- Type-safe domain schemas for account snapshots, budget phases, and macro assumptions.
- A staging ingestion layer for structured JSON spreadsheet exports.
- A deterministic viability simulation engine.
- A local FastAPI and React/Vite UI for guided planning.
- UI expectation notes for a progressive setup wizard in `docs/ui_expectations.md`.

Complex tax calculation remains intentionally simplified. Liquidation currently follows the deterministic Taxable -> Pre-Tax threshold -> Roth order.
