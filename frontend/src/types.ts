export type AssetType = "Pre-Tax" | "Roth" | "Taxable" | "529";
export type StoryStatus = "planned" | "implemented" | "partial" | "blocked";

export interface HealthResponse {
  backend: string;
  ollama: {
    available: boolean;
    models: string[];
    selectedModel: string;
    message: string;
  };
}

export interface BudgetCategoryRow {
  id: string;
  category: string;
  monthlyAmount: number;
  annualAmount: number;
  cadence: string;
  inflationCategory: string;
  enabled: boolean;
  notes?: string;
  sourceText?: string;
  confidence?: number;
}

export interface ParserReviewIssue {
  severity: "info" | "warning" | "error";
  message: string;
  sourceText?: string;
}

export interface BudgetParseDraft {
  parserAvailable: boolean;
  model: string;
  rows: BudgetCategoryRow[];
  reviewIssues: ParserReviewIssue[];
}

export interface AccountSnapshotApi {
  account_name: string;
  balance: number;
  asset_type: AssetType;
  timestamp: string;
}

export interface LedgerAccountPreview {
  accountName: string;
  assetType: AssetType;
  columnIndex: number;
  snapshotCount: number;
  latestBalance?: number;
}

export interface BudgetPhaseApi {
  phase_name: string;
  start_age: number;
  end_age: number;
  category_expense_overwrites: Record<string, number>;
  one_time_capital_events: Array<{
    name: string;
    age: number;
    amount: number;
    category?: string;
  }>;
}

export interface MacroAssumptionsApi {
  baseline_cpi: number;
  asset_class_growth_rates: Record<string, number>;
  inflation_coefficients: Record<string, number>;
}

export interface PlannerProjectApi {
  id: string;
  name: string;
  budgetRows: BudgetCategoryRow[];
  accountSnapshots: AccountSnapshotApi[];
  budgetPhases: BudgetPhaseApi[];
  macroAssumptions: MacroAssumptionsApi;
  budgetIncome: number;
  startingAge: number;
  endingAge: number;
  baselineTaxBracketThreshold: number;
}

export interface ViabilityRun {
  is_viable: boolean;
  success_percent: number;
  exhaustion_age?: number;
  headline_messages: string[];
  chart_rows: Array<{
    age: number;
    total_expenses: number;
    budget_income: number;
    portfolio_balance: number;
    unresolved_shortfall: number;
  }>;
  yearly_audit: Array<{
    age: number;
    funding_gap: number;
    unresolved_shortfall: number;
    ending_account_balances: Record<string, number>;
    liquidation_draws: Array<{
      account_name: string;
      asset_type: AssetType;
      amount: number;
    }>;
  }>;
}

export interface UserStory {
  id: string;
  persona: string;
  story: string;
  status: StoryStatus;
  navigationPath: string;
  howToUse: string;
  fulfilledBy: string[];
  acceptanceCriteria: string[];
  knownGaps: string[];
  lastUpdated: string;
}
