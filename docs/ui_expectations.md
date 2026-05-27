# UI Expectations

The retirement calculator setup flow should use progressive disclosure and immediate visual feedback. The goal is to gather deep financial context without making the user feel like they are completing a tax form.

The interface should behave like an interactive setup wizard: every supplied data point should produce visible confirmation, useful defaults, or a lightweight projection update.

## Phase 1: Spreadsheet Ingestion And Verification

The first screen should ingest historical net worth or budget spreadsheets and turn them into a verified account ledger.

Expected workflow:

1. User uploads a `.csv` or `.xlsx` file.
2. The ingestion layer extracts account headers from the sheet.
3. The UI displays detected accounts and asks the user to verify tax wrapper classifications.
4. The UI surfaces spreadsheet notes or anomalies as confirmation prompts instead of letting them silently alter engine behavior.

Example account verification table:

| Column Header | Detected Name | Tax Wrapper Type |
| --- | --- | --- |
| LOL 401K | Traditional 401k | Pre-Tax (401k/IRA) |
| Kelsi Roth | Roth IRA | Roth (Tax-Free) |
| Am Bank Stock | Taxable Brokerage | Post-Tax Brokerage |
| Kyla 529 | 529 Plan | Education Savings |

The current parser already supports the first part of this flow by mapping headers such as `LOL 401K` to `Pre-Tax`. UI previews should use the mock shape in `examples/mock_ui_account_mapping.json`.

Expected intelligence:

- Automated column mapping from spreadsheet headers.
- User-editable tax classification dropdowns.
- Annotation review prompts for rollovers, transfers, one-time deposits, and unexplained notes.
- Confirmation prompts for items like: `42,000 added from Aircare 401k`; the user should decide whether this is a manual rollover event.

## Phase 2: Chronological Life-Phase Builder

The user should define broad life phases with a visual timeline rather than entering monthly values for decades.

Expected workflow:

1. The UI inherits the baseline budget from the uploaded sheet or structured budget input.
2. The user creates age-bounded phases such as `Active Family`, `College Window`, and `Freedom`.
3. The user edits category-level overrides relative to the baseline budget.
4. The engine applies the active `BudgetPhase` for each projected year.

Example phase controls:

| Phase | Ages | Notes |
| --- | --- | --- |
| Active Family | 38-52 | Current household baseline |
| College Window | 52-60 | Tuition active |
| Freedom | 60-85 | Early retirement, higher travel |

Selected phase editing should focus on deltas:

| Category | Current | New Target |
| --- | ---: | ---: |
| Travel Budget | $400/mo | $2,000/mo |
| Daycare/Schools | $1,200/mo | $0/mo |
| Core Healthcare | $300/mo | $800/mo |

Expected intelligence:

- Baseline inheritance so the user edits only meaningful differences.
- Contextual prompts when phase names imply retirement, college, home upgrades, or healthcare changes.
- Gentle prompts such as: `Most families experience higher travel and healthcare costs during early retirement. Review these categories?`

## Phase 3: Strategic Events And Macro Overrides

Large purchases and isolated inflation assumptions should be handled in a focused module rather than hidden in budget rows.

Expected workflow:

1. User adds one-time capital events such as home upgrades, vehicles, or down payments.
2. User records structural monthly budget changes caused by that event.
3. User reviews baseline CPI and category-specific inflation coefficients.
4. The engine compounds expense categories using isolated coefficients rather than blanket CPI.

Example large purchase fields:

| Field | Example |
| --- | --- |
| Event Type | Housing Upgrade (Primary Residence) |
| Target Year | 2029 |
| Estimated Capital Down Payment | $150,000 |
| Estimated Monthly Mortgage/Tax Delta | +$800/mo |

Example macro controls:

| Assumption | Example | Applies To |
| --- | ---: | --- |
| Baseline CPI | 2.5% | Groceries, utilities, lifestyle |
| Education Inflation | 5.0% | 529 and tuition lines |
| Medical Inflation | 6.5% | Healthcare lines |

Expected intelligence:

- Separate immediate capital hit from ongoing monthly expense changes.
- Tooltips that explain why education or healthcare assumptions may differ from baseline CPI.
- Micro-sliders or compact numeric inputs for coefficients, with advanced controls collapsed by default.

## Live Viability Preview

The setup flow should include a sticky sidebar or top banner that updates as the user changes inputs.

Expected preview outputs:

- Lightweight success-rate indicator.
- Projected portfolio exhaustion age.
- Important tradeoff messages.
- Education funding coverage status.
- Warnings when liquidation draws reach Roth accounts or exhaust taxable funds earlier than expected.

Example messages:

- `Adjusting Retirement Travel to $2,000/mo shifted portfolio exhaustion age from 84 to 79.`
- `Your 529 balances fully cover tuition under a 5% education inflation profile.`
- `The current plan starts Roth liquidations at age 68 after Taxable and Pre-Tax capacity are consumed.`

Expected intelligence:

- Run fast background projections after each meaningful input change.
- Keep outputs directional and lightweight during setup.
- Reserve detailed reports for the final planning output.

## Design Principles

- Progressive disclosure: basic setup first, advanced assumptions only when needed.
- Immediate visual reward: every input should confirm, explain, or update the preview.
- User control over inference: machine guesses should be editable and auditable.
- Engine transparency: detected phases, inflation coefficients, and liquidation order should be visible in plain language.
- No administrative wall: users should verify imported financial structure rather than manually recreate it.
