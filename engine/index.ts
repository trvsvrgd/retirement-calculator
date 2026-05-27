import type { AccountSnapshot, AssetType } from "../schemas/accountSnapshot";
import type { BudgetPhase } from "../schemas/budgetPhase";
import type { MacroAssumptions } from "../schemas/macroAssumptions";

export interface ProjectionInput {
  startingAge: number;
  endingAge: number;
  budgetIncome?: number;
  baselineTaxBracketThreshold?: number;
  baselineBudget?: Record<string, number>;
  accountSnapshots: AccountSnapshot[];
  budgetPhases: BudgetPhase[];
  macroAssumptions: MacroAssumptions;
}

export interface LiquidationDraw {
  accountName: string;
  assetType: AssetType;
  amount: number;
}

export interface LedgerValidationResult {
  isValid: boolean;
  snapshotCount: number;
  accountCount: number;
  messages: string[];
}

export interface ProjectionYear {
  age: number;
  activePhaseName?: string;
  expenses: Record<string, number>;
  budgetIncome: number;
  totalExpenses: number;
  fundingGap: number;
  liquidationDraws: LiquidationDraw[];
  endingAccountBalances: Record<string, number>;
}

export interface ProjectionRun {
  years: number[];
  yearlyExpenses: ProjectionYear[];
}

export type ViabilitySimulationInput = ProjectionInput;

export interface ViabilityChartRow {
  age: number;
  totalExpenses: number;
  budgetIncome: number;
  portfolioBalance: number;
  unresolvedShortfall: number;
}

export interface ViabilityYear {
  age: number;
  activePhaseName?: string;
  beginningAccountBalances: Record<string, number>;
  accountGrowthApplied: Record<string, number>;
  expenses: Record<string, number>;
  budgetIncome: number;
  totalExpenses: number;
  fundingGap: number;
  liquidationDraws: LiquidationDraw[];
  unresolvedShortfall: number;
  endingAccountBalances: Record<string, number>;
}

export interface ViabilitySimulationRun {
  isViable: boolean;
  successPercent: number;
  exhaustionAge?: number;
  headlineMessages: string[];
  chartRows: ViabilityChartRow[];
  ledgerValidation: LedgerValidationResult;
  yearlyAudit: ViabilityYear[];
}

export function runProjection(input: ProjectionInput): ProjectionRun {
  if (input.endingAge < input.startingAge) {
    throw new Error("endingAge must be greater than or equal to startingAge");
  }

  const years = Array.from(
    { length: input.endingAge - input.startingAge + 1 },
    (_, index) => input.startingAge + index,
  );

  let currentExpenses = { ...(input.baselineBudget ?? {}) };
  const accountBalances = initialAccountBalances(input.accountSnapshots);
  const accountTypes = accountAssetTypes(input.accountSnapshots);
  const budgetIncome = input.budgetIncome ?? 0;
  const baselineTaxBracketThreshold = input.baselineTaxBracketThreshold ?? 0;
  const yearlyExpenses = years.map((age, yearIndex) => {
    const activePhase = activeBudgetPhase(age, input.budgetPhases);

    if (yearIndex > 0) {
      currentExpenses = Object.fromEntries(
        Object.entries(currentExpenses).map(([category, amount]) => [
          category,
          compoundExpense(amount, category, input.macroAssumptions),
        ]),
      );
    }

    if (activePhase) {
      currentExpenses = {
        ...currentExpenses,
        ...activePhase.categoryExpenseOverwrites,
      };
    }

    const totalExpenses = Object.values(currentExpenses).reduce(
      (total, amount) => total + amount,
      0,
    );
    const fundingGap = Math.max(0, totalExpenses - budgetIncome);
    const liquidationDraws = liquidateFundingGap(
      fundingGap,
      accountBalances,
      accountTypes,
      baselineTaxBracketThreshold,
    );

    return {
      age,
      activePhaseName: activePhase?.phaseName,
      expenses: currentExpenses,
      budgetIncome,
      totalExpenses,
      fundingGap,
      liquidationDraws,
      endingAccountBalances: { ...accountBalances },
    };
  });

  return { years, yearlyExpenses };
}

export function runViabilitySimulation(
  input: ViabilitySimulationInput,
): ViabilitySimulationRun {
  const budgetIncome = input.budgetIncome ?? 0;
  const ledgerValidation = validateImmutableLedger(
    input.accountSnapshots,
    requiresFundingBalances(input),
  );
  const accountBalances = initialAccountBalances(input.accountSnapshots);
  const accountTypes = accountAssetTypes(input.accountSnapshots);
  const years = Array.from(
    { length: input.endingAge - input.startingAge + 1 },
    (_, index) => input.startingAge + index,
  );
  let currentExpenses = { ...(input.baselineBudget ?? {}) };
  let fundedYears = 0;
  let exhaustionAge: number | undefined;

  const yearlyAudit: ViabilityYear[] = [];
  const chartRows: ViabilityChartRow[] = [];

  years.forEach((age, yearIndex) => {
    const beginningAccountBalances = { ...accountBalances };
    const accountGrowthApplied = applyAccountGrowth(
      accountBalances,
      accountTypes,
      input.macroAssumptions,
    );
    const activePhase = activeBudgetPhase(age, input.budgetPhases);

    if (yearIndex > 0) {
      currentExpenses = Object.fromEntries(
        Object.entries(currentExpenses).map(([category, amount]) => [
          category,
          compoundExpense(amount, category, input.macroAssumptions),
        ]),
      );
    }

    if (activePhase) {
      currentExpenses = {
        ...currentExpenses,
        ...activePhase.categoryExpenseOverwrites,
      };
    }

    const totalExpenses = Object.values(currentExpenses).reduce(
      (total, amount) => total + amount,
      0,
    );
    const fundingGap = Math.max(0, totalExpenses - budgetIncome);
    const liquidationDraws = liquidateFundingGap(
      fundingGap,
      accountBalances,
      accountTypes,
      input.baselineTaxBracketThreshold ?? 0,
    );
    const liquidatedTotal = liquidationDraws.reduce(
      (total, draw) => total + draw.amount,
      0,
    );
    const unresolvedShortfall = fundingGap - liquidatedTotal;

    if (unresolvedShortfall === 0) {
      fundedYears += 1;
    } else if (exhaustionAge === undefined) {
      exhaustionAge = age;
    }

    const endingAccountBalances = { ...accountBalances };
    yearlyAudit.push({
      age,
      activePhaseName: activePhase?.phaseName,
      beginningAccountBalances,
      accountGrowthApplied,
      expenses: currentExpenses,
      budgetIncome,
      totalExpenses,
      fundingGap,
      liquidationDraws,
      unresolvedShortfall,
      endingAccountBalances,
    });
    chartRows.push({
      age,
      totalExpenses,
      budgetIncome,
      portfolioBalance: Object.values(endingAccountBalances).reduce(
        (total, balance) => total + balance,
        0,
      ),
      unresolvedShortfall,
    });
  });

  const isViable = exhaustionAge === undefined;
  const successPercent = years.length === 0 ? 100 : (fundedYears / years.length) * 100;

  return {
    isViable,
    successPercent,
    exhaustionAge,
    headlineMessages: buildViabilityMessages(
      isViable,
      exhaustionAge,
      fundedYears,
      years.length,
      chartRows.at(-1)?.portfolioBalance ?? 0,
    ),
    chartRows,
    ledgerValidation,
    yearlyAudit,
  };
}

export function validateImmutableLedger(
  accountSnapshots: AccountSnapshot[],
  requiresFundingBalances = true,
): LedgerValidationResult {
  const messages: string[] = [];
  const seenSnapshotKeys = new Set<string>();

  if (requiresFundingBalances && accountSnapshots.length === 0) {
    messages.push("historical account snapshot ledger is required");
  }

  accountSnapshots.forEach((snapshot) => {
    const snapshotKey = `${snapshot.accountName}::${snapshot.timestamp}`;
    if (seenSnapshotKeys.has(snapshotKey)) {
      messages.push(
        `duplicate account snapshot for ${snapshot.accountName} at ${snapshot.timestamp}`,
      );
    }
    seenSnapshotKeys.add(snapshotKey);
  });

  const latestBalances = initialAccountBalances(accountSnapshots);
  if (messages.length > 0) {
    throw new Error(messages.join("; "));
  }

  return {
    isValid: true,
    snapshotCount: accountSnapshots.length,
    accountCount: Object.keys(latestBalances).length,
    messages: ["ledger validation passed"],
  };
}

function activeBudgetPhase(age: number, budgetPhases: BudgetPhase[]): BudgetPhase | undefined {
  const matches = budgetPhases.filter(
    (phase) => phase.startAge <= age && age <= phase.endAge,
  );
  if (matches.length > 1) {
    throw new Error(
      `multiple active budget phases for age ${age}: ${matches
        .map((phase) => phase.phaseName)
        .join(", ")}`,
    );
  }
  return matches[0];
}

function compoundExpense(
  amount: number,
  category: string,
  macroAssumptions: MacroAssumptions,
): number {
  const categoryCoefficient = macroAssumptions.inflationCoefficients[category] ?? 1;
  const inflationRate = macroAssumptions.baselineCpi * categoryCoefficient;
  return amount * (1 + inflationRate);
}

function initialAccountBalances(
  accountSnapshots: AccountSnapshot[],
): Record<string, number> {
  const latestByAccount = latestSnapshotsByAccount(accountSnapshots);
  return Object.fromEntries(
    Object.entries(latestByAccount).map(([accountName, snapshot]) => [
      accountName,
      snapshot.balance,
    ]),
  );
}

function accountAssetTypes(
  accountSnapshots: AccountSnapshot[],
): Record<string, AssetType> {
  const latestByAccount = latestSnapshotsByAccount(accountSnapshots);
  return Object.fromEntries(
    Object.entries(latestByAccount).map(([accountName, snapshot]) => [
      accountName,
      snapshot.assetType,
    ]),
  );
}

function latestSnapshotsByAccount(
  accountSnapshots: AccountSnapshot[],
): Record<string, AccountSnapshot> {
  return accountSnapshots.reduce<Record<string, AccountSnapshot>>((latest, snapshot) => {
    const current = latest[snapshot.accountName];
    if (!current || snapshot.timestamp > current.timestamp) {
      latest[snapshot.accountName] = snapshot;
    }
    return latest;
  }, {});
}

function liquidateFundingGap(
  fundingGap: number,
  accountBalances: Record<string, number>,
  accountTypes: Record<string, AssetType>,
  preTaxThreshold: number,
): LiquidationDraw[] {
  const draws: LiquidationDraw[] = [];
  let remainingGap = fundingGap;

  remainingGap = drawFromAssetType(
    remainingGap,
    "Taxable",
    accountBalances,
    accountTypes,
    draws,
  );
  remainingGap = drawFromAssetType(
    remainingGap,
    "Pre-Tax",
    accountBalances,
    accountTypes,
    draws,
    preTaxThreshold,
  );
  drawFromAssetType(
    remainingGap,
    "Roth",
    accountBalances,
    accountTypes,
    draws,
  );

  return draws;
}

function drawFromAssetType(
  remainingGap: number,
  assetType: AssetType,
  accountBalances: Record<string, number>,
  accountTypes: Record<string, AssetType>,
  draws: LiquidationDraw[],
  drawLimit?: number,
): number {
  let remainingLimit = drawLimit;

  for (const [accountName, balance] of Object.entries(accountBalances)) {
    if (remainingGap <= 0) break;
    if (remainingLimit !== undefined && remainingLimit <= 0) break;
    if (accountTypes[accountName] !== assetType || balance <= 0) continue;

    let availableDraw = Math.min(balance, remainingGap);
    if (remainingLimit !== undefined) {
      availableDraw = Math.min(availableDraw, remainingLimit);
    }

    accountBalances[accountName] = balance - availableDraw;
    remainingGap -= availableDraw;
    if (remainingLimit !== undefined) {
      remainingLimit -= availableDraw;
    }

    draws.push({ accountName, assetType, amount: availableDraw });
  }

  return remainingGap;
}

function applyAccountGrowth(
  accountBalances: Record<string, number>,
  accountTypes: Record<string, AssetType>,
  macroAssumptions: MacroAssumptions,
): Record<string, number> {
  const growthApplied: Record<string, number> = {};

  Object.entries(accountBalances).forEach(([accountName, balance]) => {
    const assetType = accountTypes[accountName];
    const growthRate = macroAssumptions.assetClassGrowthRates[assetType] ?? 0;
    const growthAmount = balance * growthRate;
    accountBalances[accountName] = balance + growthAmount;
    growthApplied[accountName] = growthAmount;
  });

  return growthApplied;
}

function requiresFundingBalances(input: ViabilitySimulationInput): boolean {
  const budgetIncome = input.budgetIncome ?? 0;
  const years = Array.from(
    { length: input.endingAge - input.startingAge + 1 },
    (_, index) => input.startingAge + index,
  );
  let currentExpenses = { ...(input.baselineBudget ?? {}) };

  return years.some((age, yearIndex) => {
    const activePhase = activeBudgetPhase(age, input.budgetPhases);
    if (yearIndex > 0) {
      currentExpenses = Object.fromEntries(
        Object.entries(currentExpenses).map(([category, amount]) => [
          category,
          compoundExpense(amount, category, input.macroAssumptions),
        ]),
      );
    }
    if (activePhase) {
      currentExpenses = {
        ...currentExpenses,
        ...activePhase.categoryExpenseOverwrites,
      };
    }
    return Object.values(currentExpenses).reduce(
      (total, amount) => total + amount,
      0,
    ) > budgetIncome;
  });
}

function buildViabilityMessages(
  isViable: boolean,
  exhaustionAge: number | undefined,
  fundedYears: number,
  totalYears: number,
  finalPortfolioBalance: number,
): string[] {
  if (isViable) {
    return [
      `Plan funds all ${totalYears} projected years.`,
      `Ending portfolio balance is ${finalPortfolioBalance}.`,
    ];
  }

  return [
    `Plan first has an unresolved shortfall at age ${exhaustionAge}.`,
    `${fundedYears} of ${totalYears} projected years are fully funded.`,
  ];
}
