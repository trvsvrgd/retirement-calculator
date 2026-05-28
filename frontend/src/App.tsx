import {
  BookOpenCheck,
  CheckCircle2,
  Gauge,
  LayoutDashboard,
  Play,
  Plus,
  Save,
  Settings,
  Upload,
  Wand2,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import {
  fetchHealth,
  fetchUserStories,
  parseBudgetText,
  runSimulation,
  saveProject,
  uploadSpreadsheet,
} from "./api";
import type {
  AccountSnapshotApi,
  AssetType,
  BudgetCategoryRow,
  BudgetPhaseApi,
  HealthResponse,
  LedgerAccountPreview,
  MacroAssumptionsApi,
  PlannerProjectApi,
  UserStory,
  ViabilityRun,
} from "./types";

type View = "setup" | "dashboard" | "stories" | "settings";

const assetTypes: AssetType[] = ["Taxable", "Pre-Tax", "Roth", "529"];
const inflationCategories = ["baseline", "healthcare", "education", "housing", "lifestyle"];

const defaultBudgetRows: BudgetCategoryRow[] = [
  row("housing", 2800, "housing", "Mortgage, tax, insurance"),
  row("groceries", 950, "baseline", "Baseline household food"),
  row("healthcare", 450, "healthcare", "Premiums and out-of-pocket"),
  row("travel", 400, "lifestyle", "Current discretionary travel"),
];

const defaultSnapshots: AccountSnapshotApi[] = [
  snapshot("Taxable Brokerage", 125000, "Taxable"),
  snapshot("Traditional 401K", 350000, "Pre-Tax"),
  snapshot("Roth IRA", 90000, "Roth"),
  snapshot("Kyla 529", 32000, "529"),
];

const defaultPhases: BudgetPhaseApi[] = [
  phase("Current Life", 45, 52, {}),
  phase("College Window", 53, 60, { education: 28000 }),
  phase("Early Retirement", 61, 75, { travel: 24000, healthcare: 12000 }),
  phase("Late Retirement", 76, 90, { travel: 9000, healthcare: 18000 }),
];

const defaultAssumptions: MacroAssumptionsApi = {
  baseline_cpi: 0.025,
  asset_class_growth_rates: {
    Taxable: 0.045,
    "Pre-Tax": 0.055,
    Roth: 0.055,
    "529": 0.045,
  },
  inflation_coefficients: {
    baseline: 1,
    healthcare: 2.6,
    education: 2,
    housing: 1.2,
    lifestyle: 1,
  },
};

export function App() {
  const [view, setView] = useState<View>("setup");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [stories, setStories] = useState<UserStory[]>([]);
  const [selectedStoryId, setSelectedStoryId] = useState<string>("");
  const [selectedModel, setSelectedModel] = useState("phi4-mini");
  const [rawBudget, setRawBudget] = useState(
    "Mortgage 2800 monthly\nGroceries 950 monthly\nHealthcare 450 monthly\nTravel 400 monthly",
  );
  const [draftRows, setDraftRows] = useState<BudgetCategoryRow[]>([]);
  const [reviewIssues, setReviewIssues] = useState<string[]>([]);
  const [budgetRows, setBudgetRows] = useState<BudgetCategoryRow[]>(defaultBudgetRows);
  const [accountSnapshots, setAccountSnapshots] =
    useState<AccountSnapshotApi[]>(defaultSnapshots);
  const [ledgerPreviews, setLedgerPreviews] = useState<LedgerAccountPreview[]>(
    previewsFromSnapshots(defaultSnapshots),
  );
  const [budgetPhases, setBudgetPhases] = useState<BudgetPhaseApi[]>(defaultPhases);
  const [macroAssumptions, setMacroAssumptions] =
    useState<MacroAssumptionsApi>(defaultAssumptions);
  const [budgetIncome, setBudgetIncome] = useState(0);
  const [startingAge, setStartingAge] = useState(45);
  const [endingAge, setEndingAge] = useState(90);
  const [taxThreshold, setTaxThreshold] = useState(50000);
  const [projectName, setProjectName] = useState("Local retirement scenario");
  const [simulation, setSimulation] = useState<ViabilityRun | null>(null);
  const [statusMessage, setStatusMessage] = useState("");

  useEffect(() => {
    fetchHealth()
      .then((result) => {
        setHealth(result);
        setSelectedModel(result.ollama.selectedModel);
      })
      .catch((error: Error) => setStatusMessage(error.message));
    fetchUserStories()
      .then((result) => {
        setStories(result);
        setSelectedStoryId(result[0]?.id ?? "");
      })
      .catch((error: Error) => setStatusMessage(error.message));
  }, []);

  const project = useMemo<PlannerProjectApi>(
    () => ({
      id: "local-active-project",
      name: projectName,
      budgetRows,
      accountSnapshots,
      budgetPhases,
      macroAssumptions,
      budgetIncome,
      startingAge,
      endingAge,
      baselineTaxBracketThreshold: taxThreshold,
    }),
    [
      accountSnapshots,
      budgetIncome,
      budgetPhases,
      budgetRows,
      endingAge,
      macroAssumptions,
      projectName,
      startingAge,
      taxThreshold,
    ],
  );

  const selectedStory = stories.find((storyItem) => storyItem.id === selectedStoryId);

  async function handleParseBudget() {
    setStatusMessage("Parsing with local Ollama...");
    const draft = await parseBudgetText(rawBudget, selectedModel);
    setDraftRows(draft.rows);
    setReviewIssues(draft.reviewIssues.map((issue) => issue.message));
    setStatusMessage(
      draft.parserAvailable
        ? `Parsed ${draft.rows.length} draft rows with ${draft.model}.`
        : `Parser unavailable: ${draft.reviewIssues[0]?.message ?? "Ollama unavailable"}`,
    );
  }

  async function handleSpreadsheetUpload(file: File | undefined) {
    if (!file) return;
    setStatusMessage("Reading spreadsheet...");
    const result = await uploadSpreadsheet(file);
    setLedgerPreviews(result.accounts);
    setAccountSnapshots(result.accountSnapshots);
    setStatusMessage(`Detected ${result.accounts.length} account columns.`);
  }

  async function handleRunSimulation() {
    setStatusMessage("Running deterministic simulation...");
    const result = await runSimulation(project);
    setSimulation(normalizeSimulation(result));
    setStatusMessage(result.is_viable ? "Scenario is viable." : "Scenario has a funding gap.");
  }

  async function handleSaveProject() {
    await saveProject(project);
    setStatusMessage("Project saved to local JSON storage.");
  }

  return (
    <main className="app-shell">
      <aside className="side-nav">
        <div className="brand-block">
          <Gauge size={22} />
          <div>
            <strong>Retirement Planner</strong>
            <span>Local deterministic simulator</span>
          </div>
        </div>
        <NavButton active={view === "setup"} onClick={() => setView("setup")} icon={<Wand2 />}>
          Setup
        </NavButton>
        <NavButton
          active={view === "dashboard"}
          onClick={() => setView("dashboard")}
          icon={<LayoutDashboard />}
        >
          Dashboard
        </NavButton>
        <NavButton
          active={view === "stories"}
          onClick={() => setView("stories")}
          icon={<BookOpenCheck />}
        >
          User Stories
        </NavButton>
        <NavButton
          active={view === "settings"}
          onClick={() => setView("settings")}
          icon={<Settings />}
        >
          Settings
        </NavButton>
      </aside>

      <section className="workspace">
        <header className="top-bar">
          <div>
            <label htmlFor="project-name">Project</label>
            <input
              id="project-name"
              value={projectName}
              onChange={(event) => setProjectName(event.target.value)}
            />
          </div>
          <div className="status-strip">
            <span className={health?.ollama.available ? "dot ok" : "dot warn"} />
            {health?.ollama.message ?? "Checking local services..."}
          </div>
          <button className="icon-button" type="button" onClick={handleSaveProject}>
            <Save size={17} />
            Save
          </button>
        </header>

        {view === "setup" && (
          <div className="content-grid">
            <section className="main-flow">
              <SetupView
                rawBudget={rawBudget}
                setRawBudget={setRawBudget}
                selectedModel={selectedModel}
                setSelectedModel={setSelectedModel}
                models={health?.ollama.models ?? []}
                draftRows={draftRows}
                setDraftRows={setDraftRows}
                reviewIssues={reviewIssues}
                budgetRows={budgetRows}
                setBudgetRows={setBudgetRows}
                ledgerPreviews={ledgerPreviews}
                setLedgerPreviews={setLedgerPreviews}
                accountSnapshots={accountSnapshots}
                setAccountSnapshots={setAccountSnapshots}
                budgetPhases={budgetPhases}
                setBudgetPhases={setBudgetPhases}
                macroAssumptions={macroAssumptions}
                setMacroAssumptions={setMacroAssumptions}
                budgetIncome={budgetIncome}
                setBudgetIncome={setBudgetIncome}
                startingAge={startingAge}
                setStartingAge={setStartingAge}
                endingAge={endingAge}
                setEndingAge={setEndingAge}
                taxThreshold={taxThreshold}
                setTaxThreshold={setTaxThreshold}
                onParseBudget={handleParseBudget}
                onUploadSpreadsheet={handleSpreadsheetUpload}
              />
            </section>
            <LivePreview
              simulation={simulation}
              statusMessage={statusMessage}
              onRunSimulation={handleRunSimulation}
            />
          </div>
        )}

        {view === "dashboard" && (
          <DashboardView
            budgetRows={budgetRows}
            accountSnapshots={accountSnapshots}
            simulation={simulation}
            onRunSimulation={handleRunSimulation}
          />
        )}

        {view === "stories" && (
          <StoriesView
            stories={stories}
            selectedStory={selectedStory}
            selectedStoryId={selectedStoryId}
            setSelectedStoryId={setSelectedStoryId}
          />
        )}

        {view === "settings" && (
          <SettingsView
            health={health}
            selectedModel={selectedModel}
            setSelectedModel={setSelectedModel}
          />
        )}
      </section>
    </main>
  );
}

function SetupView(props: {
  rawBudget: string;
  setRawBudget: (value: string) => void;
  selectedModel: string;
  setSelectedModel: (value: string) => void;
  models: string[];
  draftRows: BudgetCategoryRow[];
  setDraftRows: (rows: BudgetCategoryRow[]) => void;
  reviewIssues: string[];
  budgetRows: BudgetCategoryRow[];
  setBudgetRows: (rows: BudgetCategoryRow[]) => void;
  ledgerPreviews: LedgerAccountPreview[];
  setLedgerPreviews: (rows: LedgerAccountPreview[]) => void;
  accountSnapshots: AccountSnapshotApi[];
  setAccountSnapshots: (rows: AccountSnapshotApi[]) => void;
  budgetPhases: BudgetPhaseApi[];
  setBudgetPhases: (rows: BudgetPhaseApi[]) => void;
  macroAssumptions: MacroAssumptionsApi;
  setMacroAssumptions: (value: MacroAssumptionsApi) => void;
  budgetIncome: number;
  setBudgetIncome: (value: number) => void;
  startingAge: number;
  setStartingAge: (value: number) => void;
  endingAge: number;
  setEndingAge: (value: number) => void;
  taxThreshold: number;
  setTaxThreshold: (value: number) => void;
  onParseBudget: () => void;
  onUploadSpreadsheet: (file: File | undefined) => void;
}) {
  return (
    <>
      <section className="section-band">
        <div className="section-heading">
          <div>
            <span>Step 1</span>
            <h1>Budget intake</h1>
          </div>
          <button className="icon-button" type="button" onClick={props.onParseBudget}>
            <Wand2 size={17} />
            Parse with local Ollama
          </button>
        </div>
        <div className="two-column">
          <textarea
            value={props.rawBudget}
            onChange={(event) => props.setRawBudget(event.target.value)}
            aria-label="Messy budget notes"
          />
          <div className="control-stack">
            <label htmlFor="model">Parser model</label>
            <select
              id="model"
              value={props.selectedModel}
              onChange={(event) => props.setSelectedModel(event.target.value)}
            >
              {[props.selectedModel, ...props.models]
                .filter((model, index, models) => model && models.indexOf(model) === index)
                .map((model) => (
                  <option key={model} value={model}>
                    {model}
                  </option>
                ))}
            </select>
            <p className="quiet">
              Parser output stays in draft review until you confirm it. Manual entry works
              without Ollama.
            </p>
            {props.reviewIssues.map((issue) => (
              <p className="issue" key={issue}>
                {issue}
              </p>
            ))}
          </div>
        </div>
      </section>

      <BudgetTable
        title="Step 2: Budget review"
        rows={props.draftRows.length ? props.draftRows : props.budgetRows}
        setRows={props.draftRows.length ? props.setDraftRows : props.setBudgetRows}
        actions={
          props.draftRows.length ? (
            <button
              className="icon-button"
              type="button"
              onClick={() => {
                props.setBudgetRows(props.draftRows);
                props.setDraftRows([]);
              }}
            >
              <CheckCircle2 size={17} />
              Confirm draft rows
            </button>
          ) : null
        }
      />

      <section className="section-band">
        <div className="section-heading">
          <div>
            <span>Step 3</span>
            <h2>Ledger verification</h2>
          </div>
          <label className="upload-button">
            <Upload size={17} />
            Upload CSV
            <input
              type="file"
              accept=".csv"
              onChange={(event) => props.onUploadSpreadsheet(event.target.files?.[0])}
            />
          </label>
        </div>
        <LedgerTable
          previews={props.ledgerPreviews}
          setPreviews={props.setLedgerPreviews}
          snapshots={props.accountSnapshots}
          setSnapshots={props.setAccountSnapshots}
        />
      </section>

      <section className="section-band">
        <div className="section-heading">
          <div>
            <span>Step 4</span>
            <h2>Life phases</h2>
          </div>
        </div>
        <PhaseTable phases={props.budgetPhases} setPhases={props.setBudgetPhases} />
      </section>

      <section className="section-band">
        <div className="section-heading">
          <div>
            <span>Step 5</span>
            <h2>Assumptions and income</h2>
          </div>
        </div>
        <AssumptionsEditor
          macroAssumptions={props.macroAssumptions}
          setMacroAssumptions={props.setMacroAssumptions}
          budgetIncome={props.budgetIncome}
          setBudgetIncome={props.setBudgetIncome}
          startingAge={props.startingAge}
          setStartingAge={props.setStartingAge}
          endingAge={props.endingAge}
          setEndingAge={props.setEndingAge}
          taxThreshold={props.taxThreshold}
          setTaxThreshold={props.setTaxThreshold}
        />
      </section>
    </>
  );
}

function BudgetTable(props: {
  title: string;
  rows: BudgetCategoryRow[];
  setRows: (rows: BudgetCategoryRow[]) => void;
  actions?: React.ReactNode;
}) {
  function patchRow(id: string, patch: Partial<BudgetCategoryRow>) {
    props.setRows(props.rows.map((item) => (item.id === id ? { ...item, ...patch } : item)));
  }

  return (
    <section className="section-band">
      <div className="section-heading">
        <div>
          <span>Editable catalog</span>
          <h2>{props.title}</h2>
        </div>
        <div className="button-row">
          {props.actions}
          <button
            className="icon-button"
            type="button"
            onClick={() => props.setRows([...props.rows, row("new category", 0, "baseline", "")])}
          >
            <Plus size={17} />
            Add row
          </button>
        </div>
      </div>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Enabled</th>
              <th>Category</th>
              <th>Monthly</th>
              <th>Annual</th>
              <th>Cadence</th>
              <th>Inflation</th>
              <th>Notes</th>
            </tr>
          </thead>
          <tbody>
            {props.rows.map((item) => (
              <tr key={item.id}>
                <td>
                  <input
                    type="checkbox"
                    checked={item.enabled}
                    onChange={(event) => patchRow(item.id, { enabled: event.target.checked })}
                  />
                </td>
                <td>
                  <input
                    value={item.category}
                    onChange={(event) => patchRow(item.id, { category: event.target.value })}
                  />
                </td>
                <td>
                  <input
                    type="number"
                    value={item.monthlyAmount}
                    onChange={(event) => {
                      const monthly = Number(event.target.value);
                      patchRow(item.id, { monthlyAmount: monthly, annualAmount: monthly * 12 });
                    }}
                  />
                </td>
                <td>
                  <input
                    type="number"
                    value={item.annualAmount}
                    onChange={(event) => patchRow(item.id, { annualAmount: Number(event.target.value) })}
                  />
                </td>
                <td>
                  <input
                    value={item.cadence}
                    onChange={(event) => patchRow(item.id, { cadence: event.target.value })}
                  />
                </td>
                <td>
                  <select
                    value={item.inflationCategory}
                    onChange={(event) => patchRow(item.id, { inflationCategory: event.target.value })}
                  >
                    {inflationCategories.map((category) => (
                      <option key={category}>{category}</option>
                    ))}
                  </select>
                </td>
                <td>
                  <input
                    value={item.notes ?? ""}
                    onChange={(event) => patchRow(item.id, { notes: event.target.value })}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function LedgerTable(props: {
  previews: LedgerAccountPreview[];
  setPreviews: (rows: LedgerAccountPreview[]) => void;
  snapshots: AccountSnapshotApi[];
  setSnapshots: (rows: AccountSnapshotApi[]) => void;
}) {
  function patchPreview(accountName: string, patch: Partial<LedgerAccountPreview>) {
    const nextPreviews = props.previews.map((item) =>
      item.accountName === accountName ? { ...item, ...patch } : item,
    );
    props.setPreviews(nextPreviews);
    props.setSnapshots(
      props.snapshots.map((snapshotItem) =>
        snapshotItem.account_name === accountName
          ? {
              ...snapshotItem,
              asset_type: (patch.assetType ?? snapshotItem.asset_type) as AssetType,
              balance: patch.latestBalance ?? snapshotItem.balance,
            }
          : snapshotItem,
      ),
    );
  }

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Account</th>
            <th>Tax wrapper</th>
            <th>Latest balance</th>
            <th>Snapshots</th>
          </tr>
        </thead>
        <tbody>
          {props.previews.map((item) => (
            <tr key={item.accountName}>
              <td>{item.accountName}</td>
              <td>
                <select
                  value={item.assetType}
                  onChange={(event) =>
                    patchPreview(item.accountName, { assetType: event.target.value as AssetType })
                  }
                >
                  {assetTypes.map((type) => (
                    <option key={type}>{type}</option>
                  ))}
                </select>
              </td>
              <td>
                <input
                  type="number"
                  value={item.latestBalance ?? 0}
                  onChange={(event) =>
                    patchPreview(item.accountName, { latestBalance: Number(event.target.value) })
                  }
                />
              </td>
              <td>{item.snapshotCount}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function PhaseTable(props: {
  phases: BudgetPhaseApi[];
  setPhases: (rows: BudgetPhaseApi[]) => void;
}) {
  function patchPhase(index: number, patch: Partial<BudgetPhaseApi>) {
    props.setPhases(props.phases.map((item, i) => (i === index ? { ...item, ...patch } : item)));
  }

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Phase</th>
            <th>Start age</th>
            <th>End age</th>
            <th>Overrides JSON</th>
          </tr>
        </thead>
        <tbody>
          {props.phases.map((item, index) => (
            <tr key={item.phase_name}>
              <td>
                <input
                  value={item.phase_name}
                  onChange={(event) => patchPhase(index, { phase_name: event.target.value })}
                />
              </td>
              <td>
                <input
                  type="number"
                  value={item.start_age}
                  onChange={(event) => patchPhase(index, { start_age: Number(event.target.value) })}
                />
              </td>
              <td>
                <input
                  type="number"
                  value={item.end_age}
                  onChange={(event) => patchPhase(index, { end_age: Number(event.target.value) })}
                />
              </td>
              <td>
                <input
                  value={JSON.stringify(item.category_expense_overwrites)}
                  onChange={(event) => {
                    try {
                      patchPhase(index, {
                        category_expense_overwrites: JSON.parse(event.target.value) as Record<string, number>,
                      });
                    } catch {
                      return;
                    }
                  }}
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function AssumptionsEditor(props: {
  macroAssumptions: MacroAssumptionsApi;
  setMacroAssumptions: (value: MacroAssumptionsApi) => void;
  budgetIncome: number;
  setBudgetIncome: (value: number) => void;
  startingAge: number;
  setStartingAge: (value: number) => void;
  endingAge: number;
  setEndingAge: (value: number) => void;
  taxThreshold: number;
  setTaxThreshold: (value: number) => void;
}) {
  const assumptions = props.macroAssumptions;
  const patchInflation = (key: string, value: number) => {
    props.setMacroAssumptions({
      ...assumptions,
      inflation_coefficients: { ...assumptions.inflation_coefficients, [key]: value },
    });
  };
  const patchGrowth = (key: string, value: number) => {
    props.setMacroAssumptions({
      ...assumptions,
      asset_class_growth_rates: { ...assumptions.asset_class_growth_rates, [key]: value },
    });
  };

  return (
    <div className="assumption-grid">
      <NumberField label="Starting age" value={props.startingAge} onChange={props.setStartingAge} />
      <NumberField label="Ending age" value={props.endingAge} onChange={props.setEndingAge} />
      <NumberField label="Annual budget income" value={props.budgetIncome} onChange={props.setBudgetIncome} />
      <NumberField label="Pre-Tax bracket threshold" value={props.taxThreshold} onChange={props.setTaxThreshold} />
      <NumberField
        label="Baseline CPI"
        value={assumptions.baseline_cpi}
        step={0.001}
        onChange={(value) => props.setMacroAssumptions({ ...assumptions, baseline_cpi: value })}
      />
      {inflationCategories.map((key) => (
        <NumberField
          key={key}
          label={`${key} coefficient`}
          value={assumptions.inflation_coefficients[key] ?? 1}
          step={0.1}
          onChange={(value) => patchInflation(key, value)}
        />
      ))}
      {assetTypes.map((type) => (
        <NumberField
          key={type}
          label={`${type} growth`}
          value={assumptions.asset_class_growth_rates[type] ?? 0}
          step={0.005}
          onChange={(value) => patchGrowth(type, value)}
        />
      ))}
    </div>
  );
}

function LivePreview(props: {
  simulation: ViabilityRun | null;
  statusMessage: string;
  onRunSimulation: () => void;
}) {
  const success = props.simulation?.success_percent ?? 0;
  return (
    <aside className="live-preview">
      <div className="section-heading">
        <div>
          <span>Live preview</span>
          <h2>Viability</h2>
        </div>
        <button className="icon-button" type="button" onClick={props.onRunSimulation}>
          <Play size={17} />
          Run
        </button>
      </div>
      <div className="meter" aria-label="Success percent">
        <span style={{ width: `${Math.min(100, success)}%` }} />
      </div>
      <strong>{props.simulation ? `${success.toFixed(1)}% funded` : "Run simulation"}</strong>
      <p className="quiet">{props.statusMessage || "Edit inputs, then run the deterministic engine."}</p>
      {props.simulation && (
        <>
          <div className={props.simulation.is_viable ? "verdict good" : "verdict bad"}>
            {props.simulation.is_viable ? "Viable through horizon" : "Funding gap detected"}
          </div>
          <dl className="metric-list">
            <div>
              <dt>Exhaustion age</dt>
              <dd>{props.simulation.exhaustion_age ?? "None"}</dd>
            </div>
            <div>
              <dt>Final balance</dt>
              <dd>{currency(props.simulation.chart_rows.at(-1)?.portfolio_balance ?? 0)}</dd>
            </div>
          </dl>
          {props.simulation.headline_messages.map((message) => (
            <p className="message" key={message}>
              {message}
            </p>
          ))}
          <div className="audit-list">
            {props.simulation.yearly_audit.slice(0, 5).map((year) => (
              <div key={year.age}>
                <span>Age {year.age}</span>
                <strong>{currency(year.unresolved_shortfall)} shortfall</strong>
              </div>
            ))}
          </div>
        </>
      )}
    </aside>
  );
}

function DashboardView(props: {
  budgetRows: BudgetCategoryRow[];
  accountSnapshots: AccountSnapshotApi[];
  simulation: ViabilityRun | null;
  onRunSimulation: () => void;
}) {
  const annualBudget = props.budgetRows.reduce(
    (total, item) => total + (item.enabled ? item.annualAmount : 0),
    0,
  );
  const portfolio = props.accountSnapshots.reduce((total, item) => total + Number(item.balance), 0);
  return (
    <section className="dashboard-grid">
      <SummaryTile label="Annual budget" value={currency(annualBudget)} />
      <SummaryTile label="Portfolio ledger" value={currency(portfolio)} />
      <SummaryTile
        label="Viability"
        value={props.simulation ? `${props.simulation.success_percent.toFixed(1)}%` : "Not run"}
      />
      <button className="wide-action" type="button" onClick={props.onRunSimulation}>
        <Play size={17} />
        Run deterministic simulation
      </button>
      <section className="section-band dashboard-span">
        <h2>Latest audit</h2>
        <div className="audit-list">
          {(props.simulation?.yearly_audit ?? []).slice(0, 8).map((year) => (
            <div key={year.age}>
              <span>Age {year.age}</span>
              <strong>{currency(year.funding_gap)} gap</strong>
            </div>
          ))}
        </div>
      </section>
    </section>
  );
}

function StoriesView(props: {
  stories: UserStory[];
  selectedStory: UserStory | undefined;
  selectedStoryId: string;
  setSelectedStoryId: (id: string) => void;
}) {
  return (
    <div className="stories-layout">
      <section className="story-list">
        <h1>User Stories</h1>
        {props.stories.map((storyItem) => (
          <button
            key={storyItem.id}
            type="button"
            className={storyItem.id === props.selectedStoryId ? "story-row active" : "story-row"}
            onClick={() => props.setSelectedStoryId(storyItem.id)}
          >
            <span className={`status ${storyItem.status}`}>{storyItem.status}</span>
            {storyItem.story}
          </button>
        ))}
      </section>
      <section className="story-detail">
        {props.selectedStory && (
          <>
            <span className={`status ${props.selectedStory.status}`}>{props.selectedStory.status}</span>
            <h2>{props.selectedStory.story}</h2>
            <p>{props.selectedStory.howToUse}</p>
            <dl className="detail-list">
              <div>
                <dt>Navigate</dt>
                <dd>{props.selectedStory.navigationPath}</dd>
              </div>
              <div>
                <dt>Fulfilled by</dt>
                <dd>{props.selectedStory.fulfilledBy.join(", ")}</dd>
              </div>
            </dl>
            <h3>Acceptance criteria</h3>
            <ul>
              {props.selectedStory.acceptanceCriteria.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
            <h3>Known gaps</h3>
            <ul>
              {(props.selectedStory.knownGaps.length
                ? props.selectedStory.knownGaps
                : ["No known gaps recorded."]
              ).map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </>
        )}
      </section>
    </div>
  );
}

function SettingsView(props: {
  health: HealthResponse | null;
  selectedModel: string;
  setSelectedModel: (value: string) => void;
}) {
  return (
    <section className="section-band settings-panel">
      <h1>Local inference settings</h1>
      <p>
        The app uses Ollama at <code>http://localhost:11434</code>. No external LLM API keys are
        required.
      </p>
      <label htmlFor="settings-model">Parser model</label>
      <select
        id="settings-model"
        value={props.selectedModel}
        onChange={(event) => props.setSelectedModel(event.target.value)}
      >
        {[props.selectedModel, ...(props.health?.ollama.models ?? [])]
          .filter((model, index, models) => model && models.indexOf(model) === index)
          .map((model) => (
            <option key={model}>{model}</option>
          ))}
      </select>
      <p className="quiet">{props.health?.ollama.message ?? "Ollama status has not loaded."}</p>
    </section>
  );
}

function NavButton(props: {
  active: boolean;
  onClick: () => void;
  icon: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <button className={props.active ? "nav-button active" : "nav-button"} type="button" onClick={props.onClick}>
      {props.icon}
      {props.children}
    </button>
  );
}

function NumberField(props: {
  label: string;
  value: number;
  step?: number;
  onChange: (value: number) => void;
}) {
  return (
    <label className="number-field">
      {props.label}
      <input
        type="number"
        step={props.step ?? 1}
        value={props.value}
        onChange={(event) => props.onChange(Number(event.target.value))}
      />
    </label>
  );
}

function SummaryTile(props: { label: string; value: string }) {
  return (
    <section className="summary-tile">
      <span>{props.label}</span>
      <strong>{props.value}</strong>
    </section>
  );
}

function row(
  category: string,
  monthlyAmount: number,
  inflationCategory: string,
  notes: string,
): BudgetCategoryRow {
  return {
    id: crypto.randomUUID(),
    category,
    monthlyAmount,
    annualAmount: monthlyAmount * 12,
    cadence: "monthly",
    inflationCategory,
    enabled: true,
    notes,
    confidence: 1,
  };
}

function snapshot(accountName: string, balance: number, assetType: AssetType): AccountSnapshotApi {
  return {
    account_name: accountName,
    balance,
    asset_type: assetType,
    timestamp: "2026-01-01T00:00:00+00:00",
  };
}

function phase(
  phaseName: string,
  startAge: number,
  endAge: number,
  overwrites: Record<string, number>,
): BudgetPhaseApi {
  return {
    phase_name: phaseName,
    start_age: startAge,
    end_age: endAge,
    category_expense_overwrites: overwrites,
    one_time_capital_events: [],
  };
}

function previewsFromSnapshots(snapshots: AccountSnapshotApi[]): LedgerAccountPreview[] {
  return snapshots.map((item, index) => ({
    accountName: item.account_name,
    assetType: item.asset_type,
    columnIndex: index + 1,
    snapshotCount: 1,
    latestBalance: item.balance,
  }));
}

function currency(value: number) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(value);
}

function normalizeSimulation(result: ViabilityRun): ViabilityRun {
  return {
    ...result,
    success_percent: Number(result.success_percent),
    exhaustion_age:
      result.exhaustion_age === undefined || result.exhaustion_age === null
        ? undefined
        : Number(result.exhaustion_age),
    chart_rows: result.chart_rows.map((item) => ({
      ...item,
      total_expenses: Number(item.total_expenses),
      budget_income: Number(item.budget_income),
      portfolio_balance: Number(item.portfolio_balance),
      unresolved_shortfall: Number(item.unresolved_shortfall),
    })),
    yearly_audit: result.yearly_audit.map((item) => ({
      ...item,
      funding_gap: Number(item.funding_gap),
      unresolved_shortfall: Number(item.unresolved_shortfall),
      ending_account_balances: Object.fromEntries(
        Object.entries(item.ending_account_balances).map(([key, value]) => [key, Number(value)]),
      ),
      liquidation_draws: item.liquidation_draws.map((draw) => ({
        ...draw,
        amount: Number(draw.amount),
      })),
    })),
  };
}
